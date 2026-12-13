"""작업 공간(파일 저장소).

실행마다 새 디렉터리를 만들고 그 안에서만 읽고 쓴다. 덕분에 같은 시나리오를
몇 번이든 같은 초기 상태에서 다시 돌릴 수 있고, 실행 기록이 서로 섞이지 않는다.

구조:
    profile.json          사용자 정의(목표·관심·규칙·주간 처리량)
    listings/*.md         공고 원문 (front-matter + 본문)
    inbox/*.json          입력 이벤트 (처리 전에도 파일은 그대로 남는다)
    history.json          지난 지원·무시 이력
    ledger.jsonl          의사결정 원장 (append-only)
    reminders.jsonl       내부 일정(외부 영향 없음)
    out/                  사용자가 바로 쓰는 산출물(계획표·초안)
    outbox/               승인 후 실제로 나간 외부 행동의 사본
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any, Iterable

from .models import Event, Listing, Profile, now_kst, parse_dt

FRONT_MATTER = "---"


def _read_front_matter(text: str) -> tuple[dict[str, Any], str]:
    """`---` 로 감싼 머리말과 본문을 나눈다.

    PyYAML 없이도 동작하도록 `key: value` 만 지원한다(값은 문자열/숫자/불리언).
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != FRONT_MATTER:
        return {}, text
    header: dict[str, Any] = {}
    end = None
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == FRONT_MATTER:
            end = i
            break
        if ":" not in line:
            continue
        key, _, value = line.partition(":")
        value = value.strip()
        if value.startswith("[") and value.endswith("]"):
            header[key.strip()] = [
                v.strip().strip("'\"") for v in value[1:-1].split(",") if v.strip()
            ]
        elif value.lower() in {"true", "false"}:
            header[key.strip()] = value.lower() == "true"
        else:
            header[key.strip()] = value.strip("'\"")
    if end is None:
        return {}, text
    return header, "\n".join(lines[end + 1 :]).lstrip("\n")


def _dump_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


class Workspace:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        for sub in ("listings", "inbox", "out", "outbox"):
            (self.root / sub).mkdir(exist_ok=True)
        for name in ("ledger.jsonl", "reminders.jsonl", "handled.jsonl"):
            (self.root / name).touch(exist_ok=True)

    # ---------------------------------------------------------------- 생성
    @classmethod
    def seed(
        cls,
        target: Path,
        persona_dir: Path,
        overlays: dict[str, Path] | None = None,
    ) -> "Workspace":
        """페르소나 자료를 새 작업 공간으로 복사하고 시나리오 씨드를 덮어쓴다."""
        target = Path(target)
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(persona_dir, target)
        ws = cls(target)
        for rel, src in (overlays or {}).items():
            src = Path(src)
            dst = ws.root / rel
            if src.is_dir():
                dst.mkdir(parents=True, exist_ok=True)
                for item in src.iterdir():
                    if item.is_file():
                        shutil.copy2(item, dst / item.name)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
        return ws

    # ---------------------------------------------------------------- 읽기
    def profile(self) -> Profile:
        return Profile.from_dict(json.loads((self.root / "profile.json").read_text("utf-8")))

    def raw_profile(self) -> dict[str, Any]:
        return json.loads((self.root / "profile.json").read_text("utf-8"))

    def history(self) -> dict[str, Any]:
        path = self.root / "history.json"
        if not path.exists():
            return {"submitted": [], "dismissed": [], "notified": []}
        return json.loads(path.read_text("utf-8"))

    def listings(self) -> list[Listing]:
        out = []
        for path in sorted((self.root / "listings").glob("*.md")):
            header, body = _read_front_matter(path.read_text("utf-8"))
            if "id" not in header:
                header["id"] = path.stem
            out.append(Listing(id=str(header["id"]), header=header, body=body, path=str(path.relative_to(self.root))))
        return out

    def listing(self, listing_id: str) -> Listing | None:
        for item in self.listings():
            if item.id == listing_id:
                return item
        return None

    def events(self) -> list[Event]:
        out = []
        for path in sorted((self.root / "inbox").glob("*.json")):
            data = json.loads(path.read_text("utf-8"))
            out.append(
                Event(
                    id=str(data["id"]),
                    type=str(data["type"]),
                    at=str(data.get("at", "")),
                    payload=dict(data.get("payload", {})),
                    raw=data,
                )
            )
        return out

    def event(self, event_id: str) -> Event | None:
        for ev in self.events():
            if ev.id == event_id:
                return ev
        return None

    def handled_ids(self) -> set[str]:
        return {row["event_id"] for row in self._read_jsonl("handled.jsonl")}

    def ledger(self) -> list[dict[str, Any]]:
        return self._read_jsonl("ledger.jsonl")

    def ledger_for(self, listing_id: str | None = None) -> list[dict[str, Any]]:
        rows = self.ledger()
        if listing_id is None:
            return rows
        return [r for r in rows if r.get("listing_id") == listing_id]

    def decisions_for(self, listing_id: str) -> list[str]:
        return [r["action"] for r in self.ledger_for(listing_id)]

    def weekly_load(self) -> list[dict[str, Any]]:
        """최근 7일 안에 '준비(prepare)'로 처리한 건 — 주간 처리량 계산용."""
        limit = now_kst().timestamp() - 7 * 86400
        rows = []
        for row in self.ledger():
            if row.get("action") not in {"prepare", "sent", "draft_ready"}:
                continue
            try:
                ts = parse_dt(row["ts"]).timestamp()
            except (KeyError, ValueError):
                continue
            if ts >= limit:
                rows.append(row)
        return rows

    def due_listings(self) -> list[dict[str, Any]]:
        """아직 처리 안 된 이벤트가 가리키는 공고와 마감까지 남은 시간."""
        pending = [e for e in self.events() if e.id not in self.handled_ids()]
        rows = []
        now = now_kst()
        for ev in pending:
            listing = self.listing(ev.listing_id) if ev.listing_id else None
            if listing is None:
                continue
            deadline = listing.deadline
            rows.append(
                {
                    "event_id": ev.id,
                    "listing_id": listing.id,
                    "title": listing.title,
                    "deadline": listing.header.get("deadline", ""),
                    "days_left": None if deadline is None else round((deadline - now).total_seconds() / 86400, 2),
                }
            )
        return rows

    # ---------------------------------------------------------------- 쓰기
    def write_out(self, name: str, content: str) -> str:
        path = self.root / "out" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return str(path.relative_to(self.root))

    def read_out(self, name: str) -> str | None:
        path = self.root / "out" / name
        return path.read_text("utf-8") if path.exists() else None

    def outbox_write(self, name: str, content: str) -> str:
        path = self.root / "outbox" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return str(path.relative_to(self.root))

    def outbox_items(self) -> list[Path]:
        return sorted((self.root / "outbox").rglob("*.*"))

    def append_ledger(self, entry: dict[str, Any]) -> dict[str, Any]:
        entry = dict(entry)
        entry.setdefault("ts", now_kst().isoformat(timespec="seconds"))
        path = self.root / "ledger.jsonl"
        # 도구가 병렬로 불려도 seq 가 겹치지 않도록 파일 잠금 아래에서 계산한다.
        with path.open("a+", encoding="utf-8") as fh:
            try:
                import fcntl

                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            except (ImportError, OSError):
                pass
            fh.seek(0)
            count = sum(1 for line in fh if line.strip())
            entry["seq"] = count + 1
            fh.seek(0, 2)
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
            fh.flush()
        return entry

    def append_reminder(self, entry: dict[str, Any]) -> dict[str, Any]:
        entry = dict(entry)
        entry.setdefault("ts", now_kst().isoformat(timespec="seconds"))
        with (self.root / "reminders.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def mark_handled(self, event_id: str, note: str = "") -> None:
        if event_id in self.handled_ids():
            return
        with (self.root / "handled.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(
                json.dumps(
                    {"event_id": event_id, "ts": now_kst().isoformat(timespec="seconds"), "note": note},
                    ensure_ascii=False,
                )
                + "\n"
            )

    def update_listing_header(self, listing_id: str, changes: dict[str, Any]) -> None:
        """마감일 변경 같은 사실을 원문 머리말에 반영한다(원문 본문은 그대로)."""
        listing = self.listing(listing_id)
        if listing is None:
            raise KeyError(listing_id)
        path = self.root / listing.path
        header = dict(listing.header)
        header.update(changes)
        lines = [FRONT_MATTER]
        for key, value in header.items():
            if isinstance(value, list):
                lines.append(f"{key}: [{', '.join(str(v) for v in value)}]")
            elif isinstance(value, bool):
                lines.append(f"{key}: {'true' if value else 'false'}")
            else:
                lines.append(f"{key}: {value}")
        lines.append(FRONT_MATTER)
        path.write_text("\n".join(lines) + "\n\n" + listing.body, encoding="utf-8")

    # ---------------------------------------------------------------- 내부
    def _read_jsonl(self, name: str) -> list[dict[str, Any]]:
        path = self.root / name
        if not path.exists():
            return []
        rows = []
        for line in path.read_text("utf-8").splitlines():
            line = line.strip()
            if line:
                rows.append(json.loads(line))
        return rows


def summarize_events(events: Iterable[Event]) -> list[dict[str, Any]]:
    return [e.summary() for e in events]
