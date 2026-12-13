"""시연 영상(3분 이내) 구성.

실제 실행 기록(runs/)과 브라우저 화면 캡처(LangSmith trace, GitHub)로 슬라이드를 만들고
ffmpeg 으로 이어 붙인다. 자막은 각 슬라이드에 직접 그린다(외부 자막 파일 없음).

    python3 docs/build_video.py
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "video"
OUT.mkdir(parents=True, exist_ok=True)
W, H = 1920, 1080
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
MONO = "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf"

BG_TOP = (9, 14, 28)
BG_BOTTOM = (18, 25, 43)
ACCENT = (122, 209, 255)
ACCENT2 = (255, 190, 120)
TEXT = (238, 243, 250)
MUTED = (150, 165, 190)


def font(size: int, mono: bool = False) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(MONO if mono else SANS, size)


def background() -> Image.Image:
    img = Image.new("RGB", (W, H), BG_TOP)
    draw = ImageDraw.Draw(img)
    for y in range(H):
        t = y / H
        color = tuple(int(BG_TOP[i] + (BG_BOTTOM[i] - BG_TOP[i]) * t) for i in range(3))
        draw.line([(0, y), (W, y)], fill=color)
    return img


def wrap(draw: ImageDraw.ImageDraw, text: str, f, max_width: int) -> list[str]:
    lines: list[str] = []
    for raw in text.split("\n"):
        current = ""
        for word in raw.split(" "):
            candidate = f"{current} {word}".strip()
            if draw.textlength(candidate, font=f) <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        lines.append(current)
    return lines


def rounded(draw: ImageDraw.ImageDraw, box, radius: int, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def terminal_panel(lines: list[tuple[str, str]], title: str = "python -m keeper run", width: int = 1180,
                   height: int = 620, px: int = 22) -> Image.Image:
    """실제 실행 로그를 터미널 창처럼 그린다. lines 는 (색상태그, 문자열)."""
    img = Image.new("RGB", (width, height), (13, 18, 30))
    d = ImageDraw.Draw(img)
    rounded(d, (0, 0, width - 1, height - 1), 18, (13, 18, 30), (48, 60, 84), 2)
    rounded(d, (0, 0, width - 1, 52), 18, (22, 29, 46))
    for i, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse((24 + i * 26, 19, 38 + i * 26, 33), fill=color)
    d.text((110, 14), title, font=font(20, mono=True), fill=(150, 165, 190))
    f = font(px, mono=True)
    colors = {
        "dim": (120, 135, 160),
        "text": (220, 230, 245),
        "key": (122, 209, 255),
        "ok": (134, 239, 172),
        "warn": (255, 190, 120),
        "bad": (255, 140, 140),
        "rule": (200, 170, 255),
    }
    y = 74
    for tag, text in lines:
        if y + px > height - 16:
            d.text((36, y), "…", font=f, fill=colors["dim"])
            break
        d.text((36, y), text, font=f, fill=colors.get(tag, colors["text"]))
        y += int(px * 1.42)
    return img


def paste_fit(canvas: Image.Image, panel: Image.Image, box, fill_width: bool = False) -> None:
    """패널을 상자에 맞춘다. fill_width 면 너비를 꽉 채우고 넘치는 아래쪽은 잘라낸다."""
    x0, y0, x1, y1 = box
    max_w, max_h = x1 - x0, y1 - y0
    if fill_width:
        scale = max_w / panel.width
    else:
        scale = min(max_w / panel.width, max_h / panel.height)
    panel = panel.resize((int(panel.width * scale), int(panel.height * scale)), Image.LANCZOS)
    if panel.height > max_h:
        panel = panel.crop((0, 0, panel.width, max_h))
    canvas.paste(panel, (x0 + (max_w - panel.width) // 2, y0))


def slide(
    name: str,
    title: str,
    caption: list[str] | None = None,
    panel: Image.Image | None = None,
    fill_width: bool = False,
    bullets: list[str] | None = None,
    kicker: str = "마감지킴이 · 실행 기록",
    big: bool = False,
    footer: str | None = None,
) -> Path:
    img = background()
    d = ImageDraw.Draw(img)
    d.text((120, 86), kicker, font=font(26), fill=ACCENT)
    y = 140
    for line in wrap(d, title, font(58 if not big else 78), 1600):
        d.text((120, y), line, font=font(58 if not big else 78), fill=TEXT, stroke_width=1, stroke_fill=TEXT)
        y += 78 if not big else 100
    y += 10
    for line in caption or []:
        for wrapped in wrap(d, line, font(30), 1600):
            d.text((120, y), wrapped, font=font(30), fill=MUTED)
            y += 44
    if bullets:
        y += 8
        f = font(32)
        for bullet in bullets:
            for i, wrapped in enumerate(wrap(d, bullet, f, 1560)):
                prefix = "• " if i == 0 else "  "
                d.text((130, y), prefix + wrapped, font=f, fill=TEXT)
                y += 46
            y += 6
    if panel is not None:
        paste_fit(img, panel, (110, max(y + 24, 330), 1810, 1020), fill_width=fill_width)
    if footer:
        d.text((120, 1030), footer, font=font(24), fill=MUTED)
    path = OUT / f"{name}.png"
    img.save(path)
    return path


def ledger_lines(paths: list[Path], actions: set[str] | None = None, limit: int = 7) -> list[tuple[str, str]]:
    rows: list[str] = []
    for path in paths:
        for line in path.read_text("utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if actions and row["action"] not in actions:
                continue
            rules = ",".join(row.get("rule_refs") or []) or "-"
            rows.append(
                f'{row["action"]:<10} {row["listing_id"]:<8} '
                f'{("[" + rules + "]") if rules != "-" else "":<12} {row["reason"][:44]}'
            )
    return [("dim", "action     listing  rules        reason")] + [
        (("ok" if r.startswith(("prepare", "sent")) else "bad" if r.startswith(("skip", "rejected")) else "warn"), r)
        for r in rows[-limit:]
    ]


def find_run(scenario: str) -> Path:
    base = ROOT / "runs" / scenario
    return sorted(base.iterdir())[-1]


def shot(name: str) -> Image.Image:
    return Image.open(ROOT / "docs" / "shots" / name).convert("RGB")


def main() -> None:
    shots_src = Path("/workspace/browser")
    dst = ROOT / "docs" / "shots"
    dst.mkdir(parents=True, exist_ok=True)
    for src, new in [
        ("trace-s1-langsmith-2026-12-14-020110.png", "trace-s1.png"),
        ("trace-s4-rejected-2026-12-14-020139.png", "trace-s4.png"),
        ("github-repo-deadline-keeper-2026-12-14-020149.png", "github.png"),
        ("aifactory-registered-20261214-2026-12-14-013203.png", "aifactory.png"),
    ]:
        if (shots_src / src).exists():
            Image.open(shots_src / src).save(dst / new)

    s1 = find_run("s1_helpful")
    s2 = find_run("s2_silent")
    s3 = find_run("s3_duplicate")
    s4 = find_run("s4_rejected")
    s5 = find_run("s5_deferred")
    s6 = find_run("s6_personalized")
    s7 = find_run("s7_eligibility")

    slides: list[tuple[Path, int]] = []

    slides.append((
        slide(
            "00_intro",
            "마감지킴이 (Deadline Keeper)",
            [
                "내 규칙으로 거르는 기회 비서 — 공모전·해커톤 공고를 지켜보다가",
                "내가 실제로 움직여야 할 때만 말을 걸고, 바로 보낼 초안까지 만들어 둡니다.",
            ],
            big=True,
            kicker="2026 LangChain Personal Agent Hackathon · 김정현",
            footer="Deep Agents · LangGraph · langchain-google-genai (무료 티어 Gemini)",
        ),
        9,
    ))

    slides.append((
        slide(
            "01_problem",
            "매번 다시 판단하는 일이 문제다",
            ["공고 12건을 열어 참가비·반납·동의·거리·자격을 확인하고, 9건을 버린다.", "알림 앱은 이 판단을 해 주지 않는다."],
            bullets=[
                "규칙에 맞지 않는 알림에 지치고, 진짜 마감 임박한 건은 놓친다.",
                "규칙은 사람마다 다르다 — 무료만, 반납형 제외, 마케팅 동의 필수 제외, 이동 30분 이내, 주 3건.",
                "그래서 '거르는 판단'과 '다음 단계 준비'를 함께 맡는 에이전트를 만들었다.",
            ],
        ),
        13,
    ))

    flow = terminal_panel(
        [
            ("key", "이벤트      listing_published / deadline_changed / listing_withdrawn"),
            ("key", "            profile_rule_changed / result_announced"),
            ("text", "   ↓"),
            ("key", "판단        Deep Agents (읽기 도구로 원문 확인 → 규칙 R1~R6 대조)"),
            ("text", "   ↓"),
            ("key", "결과        통과: 계획표·체크리스트·지원 초안 / 미통과: 기록만 남기고 침묵"),
            ("text", "   ↓"),
            ("key", "승인        send_application_email 은 LangGraph interrupt 로 멈춤"),
            ("text", "   ↓"),
            ("key", "기록        ledger.jsonl (근거 인용·규칙 id) + LangSmith trace"),
        ],
        title="처리 흐름",
        height=430,
    )
    slides.append((slide("02_flow", "다섯 단계로 처리한다", ["모든 판단은 근거 문장과 규칙 id로 남는다."], panel=flow), 12))

    plan_text = (s1 / "workspace" / "out" / "plan-2026-12-14.md").read_text("utf-8").strip().split("\n")
    checklist = (s1 / "workspace" / "out" / "checklist-L-1031.md").read_text("utf-8").strip().split("\n")
    panel = terminal_panel(
        [("dim", "### runs/s1_helpful/.../workspace/out")] +
        [("text", line[:96]) for line in plan_text[:4]] +
        [("text", "")] +
        [("text", line[:96]) for line in checklist[:4]] +
        [("text", "")] +
        [("ok", "→ 사용자는 PDF로 출력해 바로 제출한다")],
        title="계획표 · 체크리스트 (실제 산출물)",
        height=430,
    )
    slides.append((
        slide(
            "03_helpful",
            "① 정상 작동 — 마감 D-5 공고를 준비한다",
            ["입력: L-1031 대학생 AI 공모전 (무료·온라인·AI) / 판단: 준비 → 초안 → 승인 → 발송"],
            panel=panel,
        ),
        14,
    ))

    slides.append((
        slide(
            "04_approve",
            "② 승인 장면 — 발송은 승인 뒤에만",
            ["초안을 만들고 send_application_email 을 호출하면 그래프가 멈춘다.", "승인하면 outbox 에 발송본이 생기고, 거절하면 아무것도 나가지 않는다."],
            panel=terminal_panel(ledger_lines([s1 / "workspace" / "ledger.jsonl"], limit=3) + [
                ("text", ""),
                ("dim", "outbox/"),
                ("ok", "L-1031-20261214-090000.eml   X-Keeper-Simulated: true"),
            ], title="ledger.jsonl + outbox (실제 실행)", height=420),
        ),
        15,
    ))

    silent_rows = []
    for path in [s2 / "workspace" / "ledger.jsonl", s7 / "workspace" / "ledger.jsonl"]:
        for line in path.read_text("utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            rules = ",".join(row.get("rule_refs") or []) or "자격"
            silent_rows.append(("bad", f'{row["listing_id"]:<8} {rules:<6} {row["reason"][:52]}'))
    slides.append((
        slide(
            "05_silent",
            "③ 침묵 — 규칙에 걸리면 말하지 않는다",
            ["유료(2만원) · 반납형 대여 · 마케팅 동의 필수 · 부산 2박3일 · 대학원생 대상", "알림 0건, outbox 0건. 원장에만 근거가 남는다."],
            panel=terminal_panel([("dim", "listing  rule   reason")] + silent_rows[:6], title="s2_silent · s7_eligibility", height=420),
        ),
        14,
    ))

    slides.append((
        slide(
            "06_rejected",
            "④ 승인 거절 — 거절도 기록이고 결과다",
            ["사용자가 '이번 주는 무리야'로 거절 → rejected 로 기록, 발송 0건."],
            panel=terminal_panel(
                ledger_lines([s4 / "workspace" / "ledger.jsonl"], limit=3) +
                [("text", ""), ("dim", "approval:"), ("warn", "send_application_email → reject (이번 주는 무리야. 다음에 하자.)"),
                 ("bad", "outbox: 0 files")],
                title="s4_rejected", height=430),
        ),
        14,
    ))

    dup = terminal_panel(
        ledger_lines([s3 / "workspace" / "ledger.jsonl"], limit=3) +
        [("text", ""),
         ("dim", "out/plan-2026-12-14.md"),
         ("text", "| L-1037 | 전국 대학생 에세이 공모전 | 마감 2026-12-22 18:00 | 8일 |"),
         ("ok", "→ 마감 연장을 반영하고, 같은 공고로 다시 알리지 않았다")],
        title="s3_duplicate", height=430,
    )
    slides.append((
        slide(
            "07_duplicate",
            "⑤ 중복·정정 — 한 번 처리한 일은 다시 꺼내지 않는다",
            ["재공고는 no_action, 마감 연장은 updated(계획표 갱신), 철회는 closed."],
            panel=dup,
        ),
        14,
    ))

    slides.append((
        slide(
            "08_personal",
            "⑥ 개인화 — 규칙이 바뀌면 판단도 바뀐다",
            ["사용자가 R1을 '참가비 1만원 이하 허용'으로 변경.", "어제 skip 했던 광고 카피 공모전(1만원)을 다시 판단해 준비·발송까지."],
            panel=terminal_panel(
                ledger_lines([s6 / "workspace" / "ledger.jsonl"], limit=4),
                title="s6_personalized", height=430),
        ),
        15,
    ))

    slides.append((
        slide(
            "09_langsmith",
            "⑦ 추적 — LangSmith trace로 전부 따라갈 수 있다",
            ["입력 → 도구 호출(read_listing·read_profile·record_decision) → 승인 → 발송.", "s1 이벤트 하나에 77개 하위 실행이 남았다."],
            panel=shot("trace-s1.png"),
            fill_width=True,
        ),
        15,
    ))

    slides.append((
        slide(
            "10_repro",
            "⑧ 재현 — 저장소만 받으면 그대로 돌아간다",
            ["고정 커밋: github.com/kim006z/deadline-keeper (91ab21e)", "pytest 45개 통과 · KEEPER_LIVE=1 로 실행 기록 검증"],
            panel=shot("github.png"),
            fill_width=True,
        ),
        14,
    ))

    slides.append((
        slide(
            "11_close",
            "규칙은 사용자의 것이고, 실행은 승인 뒤에",
            [
                "거르는 판단은 에이전트가, 결정은 사용자가.",
                "판단 근거·도구 호출·승인·거절이 모두 원장과 trace에 남습니다.",
            ],
            bullets=[
                "저장소  github.com/kim006z/deadline-keeper",
                "실행 기록  runs/*/result.json · transcript.md",
                "추적  LangSmith 프로젝트 langchain-personal-agent",
            ],
            footer="2026 LangChain Personal Agent Hackathon · 김정현 (Junghyun Kim)",
        ),
        11,
    ))

    concat = OUT / "concat.txt"
    with concat.open("w", encoding="utf-8") as fh:
        for path, seconds in slides:
            fh.write(f"file '{path}'\n")
            fh.write(f"duration {seconds}\n")
        fh.write(f"file '{slides[-1][0]}'\n")

    out = ROOT / "docs" / "마감지킴이-시연영상.mp4"
    subprocess.run(
        [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat),
            "-vf", "scale=1920:1080,fps=30,format=yuv420p",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", str(out),
        ],
        check=True,
    )
    print("video:", out, out.stat().st_size // 1024, "KB")
    total = sum(s for _, s in slides)
    print("length:", total, "seconds")


if __name__ == "__main__":
    main()
