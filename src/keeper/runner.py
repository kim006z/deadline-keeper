"""시나리오 실행기.

이벤트를 하나씩 에이전트에 넘기고, 승인 게이트가 걸리면 시나리오가 정한 결정으로
이어서 진행한다. 실행 결과는 runs/<scenario>/<timestamp>/ 에 남긴다:

    ledger.jsonl      이번 실행에서 추가된 원장
    out/              산출물(계획표·체크리스트·초안)
    outbox/           승인 후 '발송'된 사본
    result.json       이벤트별 결정·승인·산출물·trace 요약
    transcript.md     사람이 읽는 실행 기록
"""

from __future__ import annotations

import json
import os
import shutil
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler
from langgraph.types import Command

from .agent import DEFAULT_MODEL, build_agent, make_model, model_chain
from .models import now_kst
from .store import Workspace
from .tools import CURRENT_EVENT
from .trace import trace_url

APPROVAL_FALLBACK = {"type": "reject", "message": "승인 없음(자동 응답 대기)"}


class TraceCollector(BaseCallbackHandler):
    """루트 run id(=LangSmith trace id)를 모은다."""

    def __init__(self) -> None:
        self.root_run_id: str | None = None

    def on_chain_start(self, serialized, inputs, *, run_id, parent_run_id=None, **kwargs):  # noqa: D401
        if parent_run_id is None and self.root_run_id is None:
            self.root_run_id = str(run_id)


@dataclass
class ScenarioResult:
    scenario: str
    started_at: str
    workspace: str
    events: list[dict[str, Any]] = field(default_factory=list)
    artifacts: list[str] = field(default_factory=list)
    outbox: list[str] = field(default_factory=list)
    trace_id: str | None = None
    trace_url: str | None = None
    model: str = DEFAULT_MODEL
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "started_at": self.started_at,
            "model": self.model,
            "workspace": self.workspace,
            "trace_id": self.trace_id,
            "trace_url": self.trace_url,
            "events": self.events,
            "artifacts": self.artifacts,
            "outbox": self.outbox,
            "error": self.error,
        }


def _load_scenario(scenario_dir: Path) -> dict[str, Any]:
    data = json.loads((scenario_dir / "scenario.json").read_text("utf-8"))
    data["_dir"] = str(scenario_dir)
    return data


def _graph_value(result: Any) -> Any:
    """version=\"v2\" 에서는 GraphOutput(value=state, interrupts=[...]) 이 돌아온다."""
    return getattr(result, "value", result)


def _interrupt_value(result: Any) -> Any | None:
    interrupts = getattr(result, "interrupts", None)
    if interrupts:
        return interrupts
    value = _graph_value(result)
    if isinstance(value, dict):
        return value.get("__interrupt__")
    return None


def _approval_requests(interrupts: Any) -> list[dict[str, Any]]:
    """LangGraph interrupt 목록에서 승인 요청(도구 호출)을 꺼낸다."""
    requests: list[dict[str, Any]] = []
    if not interrupts:
        return requests
    items = interrupts if isinstance(interrupts, (list, tuple)) else [interrupts]
    for item in items:
        if isinstance(item, dict):
            value = item.get("value", item)
        else:
            value = getattr(item, "value", item)
        if isinstance(value, dict):
            if "action_requests" in value:
                for req in value["action_requests"]:
                    requests.append(
                        {
                            "tool": req.get("name") or req.get("action_name") or req.get("tool"),
                            "args": req.get("args") or req.get("arguments") or {},
                        }
                    )
            elif "name" in value:
                requests.append({"tool": value.get("name"), "args": value.get("args", {})})
        elif isinstance(value, (list, tuple)):
            requests.extend(_approval_requests(value))
    return requests


def _last_ai_text(result: Any) -> str:
    value = _graph_value(result)
    if isinstance(value, dict):
        messages = value.get("messages", [])
    else:
        messages = getattr(value, "messages", [])
    for msg in reversed(messages or []):
        role = getattr(msg, "type", None) or (msg.get("role") if isinstance(msg, dict) else None)
        if role in {"ai", "assistant"}:
            content = getattr(msg, "content", None) or (msg.get("content") if isinstance(msg, dict) else "")
            text = _content_text(content)
            if text.strip():
                return text.strip()
    return ""


def _content_text(content: Any) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, (list, tuple)):
        parts = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and block.get("type") == "text":
                parts.append(str(block.get("text", "")))
            elif hasattr(block, "text"):
                parts.append(str(block.text))
        return "\n".join(parts)
    return str(content or "")


def run_scenario(
    scenario_dir: Path | str,
    *,
    run_root: Path | str = Path("runs"),
    workspace_root: Path | str | None = None,
    persona_dir: Path | str = Path("data/persona"),
    model_name: str | None = None,
    review: bool = True,
    keep_workspace: bool = False,
    agent_factory=None,
) -> ScenarioResult:
    """시나리오 하나를 실행하고 결과를 runs/ 아래에 기록한다."""
    scenario_dir = Path(scenario_dir)
    scenario = _load_scenario(scenario_dir)
    # 시나리오는 '오늘'을 고정해 두어 몇 번을 돌려도 같은 판단이 나오는지 확인한다.
    os.environ.setdefault("KEEPER_NOW", scenario.get("now", "2026-12-14T09:00:00+09:00"))
    if scenario.get("now"):
        os.environ["KEEPER_NOW"] = scenario["now"]
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = Path(run_root) / scenario["id"] / stamp
    run_dir.mkdir(parents=True, exist_ok=True)
    ws_dir = Path(workspace_root) if workspace_root else run_dir / "workspace"

    overlays: dict[str, Path] = {}
    seed_dir = scenario_dir / "seed"
    if seed_dir.exists():
        for item in seed_dir.iterdir():
            overlays[item.name] = item

    ws = Workspace.seed(ws_dir, Path(persona_dir), overlays)
    for ev in scenario["events"]:
        (ws.root / "inbox" / f"{ev['id']}.json").write_text(
            json.dumps(ev, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    models = model_chain(model_name)
    model_idx = 0
    agent = (agent_factory or build_agent)(ws, make_model(models[0]), review=review)

    result = ScenarioResult(
        scenario=scenario["id"],
        started_at=now_kst().isoformat(timespec="seconds"),
        workspace=str(ws.root),
        model=models[0],
    )

    approvals = list(scenario.get("approvals", []))
    ledger_before = len(ws.ledger())

    for ev in scenario["events"]:
        thread_id = f"{scenario['id']}-{ev['id']}-{uuid.uuid4().hex[:6]}"
        CURRENT_EVENT.set(ev["id"])
        config = {
            "configurable": {"thread_id": thread_id},
            "callbacks": [collector := TraceCollector()],
            "metadata": {"scenario": scenario["id"], "event_id": ev["id"], "app": "magam-keeper"},
            "run_name": f"{scenario['id']}/{ev['id']}",
        }
        prompt = (
            f"받은편지함에 새 이벤트 {ev['id']} 가 도착했다. "
            "list_inbox 로 확인하고, 필요한 원문을 읽어 판단한 뒤 처리해라. "
            "이벤트마다 record_decision 을 남기는 것을 잊지 마라."
        )
        event_record: dict[str, Any] = {
            "event_id": ev["id"],
            "type": ev["type"],
            "approvals": [],
            "model": models[model_idx],
        }
        ledger_snapshot = (ws.root / "ledger.jsonl").read_text("utf-8")
        handled_snapshot = (ws.root / "handled.jsonl").read_text("utf-8")
        for attempt in range(6):
            try:
                out = agent.invoke({"messages": [{"role": "user", "content": prompt}]}, config, version="v2")
                guard = 0
                while True:
                    interrupts = _interrupt_value(out)
                    if not interrupts:
                        break
                    guard += 1
                    if guard > 6:
                        event_record["error"] = "승인 요청이 6회를 넘어 중단"
                        break
                    requests = _approval_requests(interrupts)
                    decisions = []
                    for req in requests:
                        decision = approvals.pop(0) if approvals else dict(APPROVAL_FALLBACK)
                        decisions.append(decision)
                        event_record["approvals"].append(
                            {"tool": req.get("tool"), "args": _short_args(req.get("args")), "decision": decision}
                        )
                    out = agent.invoke(Command(resume={"decisions": decisions}), config, version="v2")
                event_record["final_message"] = _last_ai_text(out)
                event_record["trace_id"] = collector.root_run_id
                event_record["attempts"] = attempt + 1
                if collector.root_run_id and not result.trace_id:
                    result.trace_id = collector.root_run_id
                event_record.pop("error", None)
                break
            except Exception as exc:  # 실행 실패도 기록으로 남긴다
                text = str(exc)
                lowered = text.lower()
                # 하루 한도(per day)는 기다려도 오늘 안에는 안 풀리므로 모델을 바꾸고,
                # 분당 한도(RPM)는 잠시 기다리면 풀린다.
                daily_quota = ("per day" in lowered or "perday" in lowered) and "429" in text
                rate_limited = ("429" in text or "RESOURCE_EXHAUSTED" in text) and not daily_quota
                transient = daily_quota or rate_limited or any(tag in text for tag in ("503", "UNAVAILABLE", "Deadline"))
                event_record["error"] = f"{type(exc).__name__}: {text[:400]}"
                result.error = event_record["error"]
                # 다시 시도할 때는 이번 이벤트가 남긴 원장·처리 표시를 되돌려 중복을 막는다.
                (ws.root / "ledger.jsonl").write_text(ledger_snapshot, encoding="utf-8")
                (ws.root / "handled.jsonl").write_text(handled_snapshot, encoding="utf-8")
                if daily_quota and model_idx + 1 < len(models):
                    model_idx += 1
                    event_record["model"] = models[model_idx]
                    event_record.setdefault("model_switches", []).append(models[model_idx])
                    agent = (agent_factory or build_agent)(ws, make_model(models[model_idx]), review=review)
                    continue
                if not transient or attempt >= 4:
                    break
                time.sleep(30 if rate_limited else (8 if attempt == 0 else 25))
                event_record["retried"] = True
        result.events.append(event_record)

    new_entries = ws.ledger()[ledger_before:]
    result.error = None
    for ev in result.events:
        if ev.get("error"):
            result.error = ev["error"]
    out_root = ws.root / "out"
    result.artifacts = sorted(str(p.relative_to(ws.root)) for p in out_root.rglob("*.*"))
    result.outbox = [str(p.relative_to(ws.root)) for p in ws.outbox_items()]
    for ev in result.events:
        if not ev.get("final_message"):
            rows = [r for r in new_entries if r.get("event_id") == ev["event_id"]]
            ev["final_message"] = (
                " / ".join(f"[{r['listing_id']}] {r['action']} — {r['reason']}" for r in rows) or "개입 없음"
            )
        ev["trace_url"] = trace_url(ev.get("trace_id") or "")
    result.trace_url = trace_url(result.trace_id or "")

    if ws.root.is_relative_to(run_dir) and not keep_workspace:
        pass  # 작업 공간을 run 안에 그대로 둔다(재현 검증용)

    (run_dir / "result.json").write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
    _write_transcript(run_dir, scenario, result, new_entries)

    if not ws.root.is_relative_to(run_dir):
        shutil.copytree(ws.root, run_dir / "workspace", dirs_exist_ok=True)
    return result


def _short_args(args: Any) -> dict[str, Any]:
    if not isinstance(args, dict):
        return {"value": str(args)[:200]}
    out = {}
    for key, value in args.items():
        text = value if isinstance(value, (int, float, bool)) else str(value)
        out[key] = text if len(str(text)) <= 160 else str(text)[:160] + "…"
    return out


def _write_transcript(run_dir: Path, scenario: dict[str, Any], result: ScenarioResult, entries: list[dict[str, Any]]) -> None:
    lines = [
        f"# 실행 기록 — {scenario['id']} · {scenario.get('title', '')}",
        "",
        f"- 시작: {result.started_at}",
        f"- 모델: {result.model}",
        f"- 목적: {scenario.get('description', '')}",
        "",
        "## 이벤트별 결과",
    ]
    by_event: dict[str, list[dict[str, Any]]] = {}
    for row in entries:
        by_event.setdefault(row.get("event_id") or "-", []).append(row)
    for ev in result.events:
        lines.append(f"### {ev['event_id']} ({ev['type']})")
        for row in by_event.get(ev["event_id"], []):
            rules = ", ".join(row.get("rule_refs") or []) or "-"
            lines.append(f"- **{row['action']}** · {row.get('reason','')} (근거: {rules})")
            if row.get("evidence"):
                lines.append(f"  - 인용: {row['evidence']}")
            if row.get("artifact"):
                lines.append(f"  - 산출물: `{row['artifact']}`")
        for approval in ev.get("approvals", []):
            lines.append(f"- 승인 요청: `{approval['tool']}` → **{approval['decision']['type']}** ({approval['decision'].get('message','')})")
        if ev.get("final_message"):
            lines.append("")
            lines.append("> " + ev["final_message"].replace("\n", "\n> "))
        if ev.get("trace_id"):
            lines.append(f"- trace: `{ev['trace_id']}`")
        if ev.get("error"):
            lines.append(f"- 오류: {ev['error']}")
        lines.append("")
    (run_dir / "transcript.md").write_text("\n".join(lines), encoding="utf-8")
