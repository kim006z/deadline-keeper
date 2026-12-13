"""10쪽 설명서 PDF 생성 (reportlab + Noto Sans CJK KR).

    python3 docs/build_pdf.py
"""

from __future__ import annotations

import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
SANS = "/usr/share/fonts/pickle-hwp/NotoSansCJKkr-Regular.ttf"
MONO = "/usr/share/fonts/pickle-hwp/NotoSansMonoCJKkr-Regular.ttf"
OUT = ROOT / "docs" / "마감지킴이-설명서.pdf"

LINKS = {
    "repo": "https://github.com/kim006z/deadline-keeper",
    "video": "https://youtu.be/Y46U5ePpYTI",
    "langsmith": "https://smith.langchain.com/o/9d9ad0ad-c7a1-4bdf-b0c2-9603da6095c8/projects/p/4034d258-c098-4947-ab43-a138334685a0",
}

pdfmetrics.registerFont(TTFont("KR", SANS))
pdfmetrics.registerFont(TTFont("KRMono", MONO))

INK = colors.HexColor("#111827")
MUTED = colors.HexColor("#4b5563")
ACCENT = colors.HexColor("#1d4ed8")
LIGHT = colors.HexColor("#f3f4f6")
BORDER = colors.HexColor("#d1d5db")

styles = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=styles["Heading1"], fontName="KR", fontSize=17, leading=22, textColor=INK, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=styles["Heading2"], fontName="KR", fontSize=12.5, leading=17, textColor=ACCENT, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("BODY", parent=styles["BodyText"], fontName="KR", fontSize=9.4, leading=14.6, textColor=INK, alignment=TA_LEFT, spaceAfter=4)
SMALL = ParagraphStyle("SMALL", parent=BODY, fontSize=8.2, leading=12.4, textColor=MUTED)
QUOTE = ParagraphStyle("QUOTE", parent=BODY, fontSize=8.6, leading=13, leftIndent=8, textColor=colors.HexColor("#374151"), backColor=LIGHT, borderPadding=4, spaceBefore=2, spaceAfter=6)
CODE = ParagraphStyle("CODE", parent=BODY, fontName="KRMono", fontSize=7.6, leading=11.6, textColor=colors.HexColor("#0f172a"), backColor=colors.HexColor("#eef2ff"), borderPadding=5, spaceBefore=2, spaceAfter=6)
TITLE = ParagraphStyle("TITLE", parent=H1, fontSize=27, leading=33, spaceAfter=8)
SUB = ParagraphStyle("SUB", parent=BODY, fontSize=12, textColor=MUTED, leading=18)
CELL = ParagraphStyle("CELL", parent=BODY, fontSize=7.9, leading=11.2, spaceAfter=0)
CELLB = ParagraphStyle("CELLB", parent=CELL, fontName="KR", textColor=INK)


def p(text: str, style=BODY) -> Paragraph:
    return Paragraph(text, style)


def table(rows: list[list[str]], widths=None, header: bool = True) -> Table:
    data = [[Paragraph(cell, CELLB if (header and i == 0) else CELL) for cell in row] for i, row in enumerate(rows)]
    tbl = Table(data, colWidths=widths, hAlign="LEFT")
    cmds = [
        ("GRID", (0, 0), (-1, -1), 0.4, BORDER),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        cmds.append(("BACKGROUND", (0, 0), (-1, 0), LIGHT))
    tbl.setStyle(TableStyle(cmds))
    return tbl


def footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("KR", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(20 * mm, 12 * mm, "마감지킴이 (Deadline Keeper) — 2026 LangChain Personal Agent Hackathon")
    canvas.drawRightString(A4[0] - 20 * mm, 12 * mm, f"{doc.page} / 10")
    canvas.restoreState()


def build() -> None:
    doc = BaseDocTemplate(
        str(OUT), pagesize=A4,
        leftMargin=20 * mm, rightMargin=20 * mm, topMargin=17 * mm, bottomMargin=18 * mm,
        title="마감지킴이 설명서", author="김정현",
    )
    doc.addPageTemplates([
        PageTemplate(id="main", frames=[Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")], onPage=footer)
    ])
    s1 = sorted((ROOT / "runs" / "s1_helpful").iterdir())[-1]
    story: list = []

    # ---------------------------------------------------------------- 1쪽
    story += [
        p("2026 LangChain Personal Agent Hackathon", SMALL),
        Spacer(1, 6),
        p("마감지킴이 (Deadline Keeper)", TITLE),
        p("내 규칙으로 거르는 기회 비서 — 공모전·해커톤 공고를 지켜보다가, 내가 실제로 움직여야 할 때만 말을 걸고 바로 보낼 초안까지 만들어 두는 퍼스널 AI 에이전트", SUB),
        Spacer(1, 16),
        table([
            ["항목", "내용"],
            ["참가자", "김정현 (Junghyun Kim) · 개인 참가"],
            ["사용 기술", "LangChain <b>Deep Agents</b> (create_deep_agent) · LangGraph · langchain-google-genai"],
            ["모델", "무료 티어 Gemini (gemini-3.5-flash-lite / gemini-3-flash-preview), 유료 결제 없음"],
            ["저장소 (고정 커밋)", LINKS["repo"]],
            ["시연 영상 (2:52)", LINKS["video"]],
            ["실행 추적", "LangSmith 프로젝트 <i>langchain-personal-agent</i> (모든 실행에 trace 남김)"],
            ["제출일", "2026-12-14"],
        ], widths=[32 * mm, 138 * mm]),
        Spacer(1, 14),
        p("이 설명서의 구성", H2),
        p("1. 문제와 사용자 · 2. 해결 방식 · 3. 아키텍처 · 4. 요강 최소 구현 범위 대응 · 5. 핵심 실행 기록 5건 · 6. 침묵·보류·중복·정정 상세 · 7. 개인화 실험 · 8. 통제·추적 · 9. 재현 검증 · 10. Deep Agents 수행 단계와 한계", BODY),
        Spacer(1, 10),
        p("핵심 수치", H2),
        table([
            ["항목", "값", "항목", "값"],
            ["시나리오", "7종 (정상·침묵·중복/정정·거절·보류·개인화·자격)", "실행 기록", "7건 (실제 Gemini 호출)"],
            ["자동화 테스트", "74개 통과 (오프라인) + 실행 기록 검증 8개", "trace", "실행 하나에 하위 실행 77~109개"],
            ["설명서 / 영상", "10쪽 / 2분 51초", "과금", "없음 (무료 티어 Gemini)"],
        ], widths=[24 * mm, 60 * mm, 24 * mm, 62 * mm]),
        Spacer(1, 10),
        p("한 줄 요약: <b>“거르는 판단은 에이전트가, 결정은 사용자가.”</b> 규칙에 맞지 않는 공고에는 조용하고, 맞는 공고에는 준비물·계획표·지원 초안을 만들며, 외부로 나가는 발송은 승인 게이트를 통과해야만 실행된다. 모든 판단은 원문 인용·규칙 id·도구 호출 기록과 함께 남는다.", QUOTE),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- 2쪽
    story += [
        p("1. 문제와 사용자", H1),
        p("공모전·해커톤을 찾는 일은 검색보다 <b>거르는 일</b>이 오래 걸린다. 공고 하나를 열어 참가비, 반납 의무, 마케팅 수신 동의, 오프라인 장소, 응모 자격을 확인하고 ‘내 규칙에 안 맞는다’를 매번 다시 판단한다. 알림 서비스는 이 판단을 해 주지 않아서, 결국 안 맞는 알림에 지치고 진짜 마감 임박한 건을 놓친다.", BODY),
        p("대상 사용자 — 하린 (가상 인물, 23세, 대학생)", H2),
        table([
            ["항목", "값"],
            ["목표", "이번 학기 공모전·해커톤 3건 수상, 상금 규모가 큰 건은 개수 제한 없이 도전, 포트폴리오에 남길 결과물"],
            ["관심 분야", "AI · 디자인 · 글쓰기"],
            ["규칙 R1", "참가비·응모비가 드는 공모전은 응모하지 않는다(무료만)"],
            ["규칙 R2", "반납 의무가 있는 대여형 체험은 신청하지 않는다"],
            ["규칙 R3", "마케팅·광고 수신 동의가 필수인 이벤트는 응모하지 않는다"],
            ["규칙 R4", "오프라인 행사는 이동 30분 이내만 참석한다(온라인 우선)"],
            ["규칙 R5", "한 주에 실제로 준비할 수 있는 공고는 3건까지"],
            ["규칙 R6", "관심 분야와 무관한 공고는 보지 않는다"],
        ], widths=[26 * mm, 144 * mm]),
        Spacer(1, 8),
        p("사용 전 / 사용 후", H2),
        table([
            ["상황", "사용 전", "사용 후(마감지킴이)"],
            ["공고 확인", "12건을 일일이 열어 조건 확인, 9건은 규칙 위반으로 버림", "알림은 통과한 3건만. 버린 이유는 원장에 근거와 함께 남음"],
            ["마감 관리", "스프레드시트 수동 갱신, 마감 연장 공지를 놓침", "마감 변경 이벤트가 오면 계획표가 갱신되고 재알림은 없음"],
            ["지원", "마감 전날 급하게 메일 작성", "준비물 체크리스트와 지원 초안이 미리 준비됨(승인만 하면 발송)"],
            ["중복", "같은 공고를 두 번 확인", "이미 처리한 공고·철회 공고는 no_action / closed"],
        ], widths=[24 * mm, 73 * mm, 73 * mm]),
        Spacer(1, 8),
        p("왜 기존 알림으로는 안 되는가", H2),
        p("키워드 알림은 ‘내 규칙’을 모른다. 참가비 2만원인 디자인 공모전도, 4주 뒤 반납해야 하는 체험단도, 부산에서 2박 3일로 열리는 해커톤도 똑같이 알려 준다. 사용자는 결국 알림을 끄고, 진짜 기회를 놓친다. 마감지킴이는 <b>알림의 양을 줄이는 것이 아니라, 알림이 필요한 건만 남기는 것</b>을 목표로 한다.", BODY),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- 3쪽
    story += [
        p("2. 해결 방식", H1),
        p("입력 → 판단 → 결과 → 승인 → 기록의 다섯 단계로 처리한다. 판단은 규칙 순서(A~I)를 그대로 따르고, 걸리는 순간 그 사유로 기록하고 끝낸다.", BODY),
        table([
            ["단계", "확인", "결과"],
            ["A", "새 정보인가? (중복 이벤트·이미 처리·철회·마감 지남)", "no_action / closed — 사용자에게 알리지 않음"],
            ["B", "응모 자격이 사용자와 맞는가(학부생·나이·지역)", "skip"],
            ["C~G", "R1 참가비 / R2 반납형 / R3 마케팅 동의 필수 / R4 이동 30분 초과 / R6 관심 분야 무관", "skip (원문 인용 남김)"],
            ["H", "R5 이번 주 처리량(3건) 초과인가", "defer — 다음 주 대기열"],
            ["I", "모두 통과", "prepare → 계획표·체크리스트·지원 초안 → 승인 → sent"],
        ], widths=[12 * mm, 96 * mm, 62 * mm]),
        Spacer(1, 8),
        p("세 가지 원칙", H2),
        p("<b>① 근거 없는 판단은 없다.</b> 공고는 read_listing 으로 원문을 읽고, 판단에 쓴 문장을 원장(ledger.jsonl)의 evidence 에 그대로 인용한다.<br/><b>② 새 정보가 없으면 조용하다.</b> 중복 이벤트, 이미 지원한 공고, 철회 공고는 알리지 않는다. 사용자를 부르는 횟수 자체를 줄인다.<br/><b>③ 외부 행동은 승인 뒤에.</b> 발송 도구는 LangGraph interrupt 로 멈춘다. 승인하면 실행되고, 거절하면 아무것도 나가지 않으며 거절 자체가 원장에 남는다.", BODY),
        p("통과한 공고에서 실제로 만들어지는 것 (s1 실행 결과 그대로)", H2),
        p("# 이번 주 지원 계획 (2026-12-14 기준)<br/>| L-1031 | 2026 대학생 AI 아이디에이션 공모전 | 마감 12-19 (D-5) | 첫 행동: 기획서 작성 및 동의서 준비 |<br/><br/># [L-1031] 체크리스트<br/>- [ ] 아이디어 기획서 2장 (PDF)<br/>- [ ] 개인정보 수집 동의서 1부", CODE),
        p("초안은 사용자 본인 말투로 쓴다. 받는 사람은 공고 원문의 담당자 주소를 쓰고, 발송 전 승인 요청에는 제목·본문·수신자가 그대로 표시된다.", BODY),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- 4쪽
    story += [
        p("3. 아키텍처", H1),
        p("Deep Agents(create_deep_agent)가 판단하고, 도구가 원문·이력·원장을 읽는다. 상태는 파일(JSON·JSONL)로 남겨 실행을 재현할 수 있게 했다.", BODY),
        p("도구 구성", H2),
        table([
            ["구분", "도구", "역할"],
            ["읽기", "list_inbox · read_event", "받은편지함의 미처리 이벤트와 마감까지 남은 일수"],
            ["읽기", "read_listing", "공고 원문(머리말 + 본문). 자격·참가비·반납·동의·장소·연락처가 본문에 있음"],
            ["읽기", "read_profile · read_history · read_decision_log", "사용자 규칙 R1~R6, 지원·무시 이력, 과거 판단 원장"],
            ["읽기", "search_listings · weekly_load · today", "공고 검색, 이번 주 처리량, 기준 시각(KST)"],
            ["쓰기(내부)", "record_decision", "판단 원장 기록 — action·이유·규칙 id·근거 인용"],
            ["쓰기(내부)", "write_artifact · create_application_draft · schedule_reminder", "계획표·체크리스트·초안·알림 예약"],
            ["외부", "send_application_email", "메일 발송 — <b>승인 게이트</b>(HumanInTheLoop interrupt) 통과 필요"],
        ], widths=[20 * mm, 66 * mm, 84 * mm]),
        Spacer(1, 8),
        p("파일 상태", H2),
        table([
            ["경로", "내용"],
            ["profile.json", "사용자 정의(목표·관심·주간 처리량·규칙 R1~R6)"],
            ["listings/*.md", "공고 원문 12건 (front-matter + 본문)"],
            ["inbox/*.json", "입력 이벤트 — listing_published / deadline_changed / listing_withdrawn / profile_rule_changed / result_announced"],
            ["ledger.jsonl", "판단 원장(append-only): seq·event_id·listing_id·action·reason·rule_refs·evidence·artifact"],
            ["out/ · outbox/", "사용자가 바로 쓰는 산출물 / 승인 후 발송본(.eml)"],
            ["runs/<시나리오>/<시각>/", "result.json(승인 결정·trace id/URL) · transcript.md · workspace 스냅샷"],
        ], widths=[42 * mm, 128 * mm]),
        Spacer(1, 8),
        p("모델과 승인 게이트", H2),
        p("무료 티어 Gemini 를 쓴다(결제 연결 없음). 무료 티어는 <b>모델별 일일 요청 한도</b>가 따로 있어서, 한 모델이 소진되면 같은 무료 티어의 다음 모델로 넘어가고, 실제 사용한 모델을 결과 파일에 남긴다(<font face='KRMono'>KEEPER_MODEL_FALLBACKS</font>). 승인 게이트는 <font face='KRMono'>interrupt_on={'{'}\"send_application_email\": True{'}'}</font> 한 줄로 걸고, 실행은 <font face='KRMono'>Command(resume={'{'}\"decisions\": [...]{'}'})</font> 로 이어간다.", BODY),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- 5쪽
    story += [
        p("4. 요강의 최소 구현 범위 대응", H1),
        p("요강이 제시한 6개 항목을 각각 어디에서 어떻게 구현했는지 정리했다.", BODY),
        table([
            ["요강 항목", "구현", "확인 방법"],
            ["사용자 — 대상·목표·선호", "profile.json 의 목표 3개·관심 분야 3개·규칙 R1~R6·주간 처리량 3건. 판단마다 어느 규칙에 걸렸는지 rule_refs 로 남김",
             "ledger.jsonl 의 rule_refs / 설명서 6·7쪽"],
            ["입력 — 이벤트 1개 이상", "inbox/*.json 파일 이벤트 5종(신규 공고, 마감 변경, 공고 철회, 규칙 변경, 결과 발표). 로컬 이벤트 재생 방식",
             "scenarios/*/scenario.json"],
            ["판단 — Deep Agents + 읽기 도구", "create_deep_agent 로 구성. read_listing·read_profile·read_history·read_decision_log 로 원문과 이전 상태를 확인한 뒤 판단",
             "LangSmith trace 의 tools 노드"],
            ["결과 — 바로 쓸 수 있는 결과물", "주간 계획표(out/plan-*.md), 제출물 체크리스트(out/checklist-*.md), 지원 메일 초안(out/drafts/*.md), 마감 2일 전 알림",
             "runs/s1_helpful/*/workspace/out/"],
            ["통제 — 불필요한 개입 없음·승인 후 실행", "규칙 위반·중복·철회는 알림 없이 기록만. 외부 발송은 interrupt 로 멈추고 승인/거절을 원장에 남김",
             "s2_silent(침묵), s4_rejected(거절) 실행 기록"],
            ["기록 — 입력·근거·도구 호출·행동 추적", "원장(파일) + LangSmith trace(도구 호출·모델 입출력) + transcript.md(사람이 읽는 요약)",
             "result.json 의 trace_url"],
        ], widths=[34 * mm, 92 * mm, 44 * mm]),
        Spacer(1, 10),
        p("심사 배점과의 대응", H2),
        table([
            ["배점", "어떻게 겨냥했나"],
            ["실제 유용성 30", "사용자가 실제로 하던 판단(거르기)과 작성(초안)을 대신한다. 결과물은 계획표·체크리스트·메일 초안으로 바로 쓸 수 있는 형태"],
            ["판단 정확성 25", "규칙 순서를 프롬프트에 고정하고, 원문 인용을 남기게 했다. 침묵·보류·중복·철회·자격 미달을 각각 별도 시나리오로 재현·검증"],
            ["작업 완수 20", "자료 조회(read_listing) → 판단 → 산출물 작성 → 승인 → 발송까지 한 실행에서 끝난다. expect.json 으로 재현 검증"],
            ["개인화 15", "규칙 R1을 바꾸면 그 규칙으로 제외했던 공고를 다시 판단한다(s6). 규칙·관심·처리량이 판단을 바꾸는 것을 실행 기록으로 보임"],
            ["통제·추적 10", "승인 게이트(interrupt)·거절 기록·원장·LangSmith trace. 실행 하나에 하위 실행 77~109개가 남는다"],
        ], widths=[26 * mm, 144 * mm]),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- 6쪽
    story += [
        p("5. 핵심 실행 기록 5건 (실제 Gemini · 실제 trace)", H1),
        p("아래 기록은 모두 실제 무료 티어 Gemini 호출로 실행한 결과이고, runs/ 폴더에 원장·산출물·trace id 가 그대로 들어 있다. 판단 문장은 원장에 저장된 것을 그대로 옮겼다.", BODY),
        table([
            ["#", "시나리오 / 입력", "판단(원장)", "결과"],
            ["1", "s1_helpful<br/>L-1031 대학생 AI 공모전(무료·온라인·AI, 마감 D-5)",
             "prepare — “사용자 자격에 부합하며 AI 관심 분야 공모전임. 참가비가 없고 마케팅 동의가 선택 사항이며 온라인 접수임.” (R1·R3·R4·R6)<br/>→ draft_ready → <b>승인</b> → sent",
             "계획표·체크리스트·초안 + outbox 발송본 1건. 사용자: “보내줘. 기획서는 내가 오늘 채울게.”"],
            ["2", "s2_silent<br/>L-1032 유료(2만원) / L-1033 반납형 대여 / L-1034 마케팅 동의 필수 / L-1035 부산 2박3일",
             "skip ×4 — 각각 R1·R2·R3·R4 로 근거 인용<br/>예: “제품을 4주간 대여 후 반납(반납 택배비 체험단 부담)”",
             "알림 0건, outbox 0건. 원장에만 근거가 남음"],
            ["3", "s4_rejected<br/>L-1040 온라인 AI 해커톤(무료, 마감 D-6)",
             "prepare → draft_ready → 승인 요청 → <b>거절</b> — “사용자 승인 거절에 따라 지원을 반려 및 중단합니다.”",
             "rejected 기록, outbox 0건. 사용자: “이번 주는 무리야. 다음에 하자.”"],
            ["4", "s5_deferred<br/>이번 주 3건 처리 완료 + L-1038 스타트업 챌린지(AI, 마감 D-10)",
             "defer — “주간 처리 가능 건수(weekly_capacity) 3건을 이미 채워 다음 주 대기열로 미룸” (R5)",
             "새 산출물·발송 없음. 대기열로 넘김"],
            ["5", "s3_duplicate<br/>이미 처리한 L-1037 재공고 → 마감 연장(12-16 → 12-22) → L-1041 철회",
             "no_action(중복) → updated(마감 연장) → closed(철회)",
             "계획표가 12-22 로 갱신, 같은 공고로 다시 알리지 않음"],
        ], widths=[8 * mm, 46 * mm, 72 * mm, 44 * mm]),
        Spacer(1, 8),
        p("추가 기록(같은 실행 묶음)", H2),
        p("<b>6. s6_personalized</b> — 사용자가 R1을 ‘참가비 1만원 이하 허용’으로 바꾸자, 어제 R1로 제외했던 L-1042(참가비 1만원)를 다시 판단해 prepare → 초안 → 승인 → sent 까지 진행했다.<br/><b>7. s7_eligibility</b> — L-1036(AI 논문 공모전)은 관심 분야가 맞지만 “응모 자격: 국내외 대학원 석·박사 과정 재학생 및 수료생(학부생 참여 불가)”이라 skip 했다.", BODY),
        p("trace 예시 — s1 이벤트 하나의 실행 트리(하위 실행 77개)", H2),
        p("model(gemini-3-flash-preview) → tools(list_inbox) → tools(read_profile) → tools(today) → tools(read_event) → tools(read_listing) → tools(read_decision_log) → tools(weekly_load) → record_decision/prepare → write_artifact(plan) → write_artifact(checklist) → create_application_draft → <b>send_application_email(interrupt)</b> → 승인 → send_application_email(실행)", CODE),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- 7쪽
    story += [
        p("6. 실행 기록 분석 — 침묵·보류·중복·정정", H1),
        p("심사에서 가장 중요한 장면은 ‘일을 한 장면’보다 ‘일을 하지 않은 장면’이다. 아래는 실제 원장에서 가져온 판단과 인용문이다.", BODY),
        p("침묵 (s2_silent) — 규칙에 걸리면 부르지 않는다", H2),
        table([
            ["공고", "판단", "근거 인용(원문)"],
            ["L-1032 디자인 캠페인", "skip · R1", "“참가비: 20,000원 (작품 심사비, 접수 후 환불 불가)”"],
            ["L-1033 노트북 체험단", "skip · R2", "“제품을 4주간 대여 후 반납(반납 택배비 체험단 부담) / 미반납 시 제품 정가 청구”"],
            ["L-1034 에어팟 이벤트", "skip · R3", "“이벤트 참여를 위한 광고성 정보 수신 동의(마케팅 동의) 필수”"],
            ["L-1035 부산 해커톤", "skip · R4", "“장소: 부산 해운대구 (2박 3일 합숙)” — 대전 거주 기준 이동 30분 초과"],
            ["L-1036 논문 공모전", "skip · 자격", "“국내외 대학원 석·박사 과정 재학생 및 수료생 (학부생 참여 불가)”"],
        ], widths=[32 * mm, 22 * mm, 116 * mm]),
        Spacer(1, 8),
        p("보류 (s5_deferred) — 할 일은 맞지만 지금은 아니다", H2),
        p("이번 주에 이미 3건을 준비한 상태에서 L-1038(AI 스타트업 챌린지, 참가비 없음·온라인·관심 분야 일치)이 도착했다. 규칙 R5(주 3건)에 따라 <b>defer</b> 로 기록하고 다음 주 대기열로 넘겼다. 새 산출물도, 알림도 만들지 않았다. 처리량은 사용자가 정한 값(profile.json weekly_capacity)을 그대로 읽어 계산한다.", BODY),
        p("중복·정정 (s3_duplicate) — 한 번 처리한 일은 다시 꺼내지 않는다", H2),
        table([
            ["이벤트", "판단", "왜"],
            ["L-1037 재공고", "no_action", "원장·이력에 이미 12/12 에 prepare·draft_ready 기록이 있음"],
            ["L-1037 마감 연장", "updated", "12-16 → 12-22 연장을 계획표와 원장에 반영, 같은 공고로 재알림 없음"],
            ["L-1041 철회", "closed", "주최 측 공모 철회 — 준비 중이던 항목을 종결로 내림"],
        ], widths=[36 * mm, 24 * mm, 110 * mm]),
        Spacer(1, 8),
        p("정정이 실제로 만든 결과", H2),
        p("# 이번 주 지원 계획 (2026-12-14 기준)<br/>| L-1037 | 전국 대학생 에세이 공모전 | 마감 2026-12-22 18:00 | 8일 | 지원 메일 초안 승인 대기 중 (마감 연장 반영) |", CODE),
        p("이 장면이 중요한 이유: 알림 앱은 마감이 바뀌면 ‘새 공고’처럼 다시 알린다. 마감지킴이는 같은 공고에 대해 사용자를 두 번 부르지 않고, 이미 만든 계획을 고친다.", BODY),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- 8쪽
    story += [
        p("7. 개인화 실험 — 규칙이 바뀌면 행동이 바뀐다", H1),
        p("개인화는 ‘말투’가 아니라 <b>판단이 달라지는 것</b>으로 보여야 한다. 그래서 사용자 규칙 하나(R1)만 바꾼 시나리오를 따로 두고 실행했다.", BODY),
        table([
            ["", "변경 전 (12/13 기록)", "변경 후 (12/14 실행)"],
            ["사용자 규칙 R1", "“참가비·응모비가 드는 공모전은 응모하지 않는다(무료만)”", "“참가비 1만원 이하 공모전은 응모한다(1만원 초과는 응모하지 않는다)”"],
            ["L-1042 광고 카피 공모전(참가비 1만원)", "skip — “참가비 1만원이 들어 규칙 R1로 제외”", "prepare — “규칙 R1 변경으로 참가비 1만원인 공모전 응모 가능해짐”"],
            ["그 결과", "알림 없음", "계획표·체크리스트·지원 초안 → 승인 → 발송(outbox 1건)"],
        ], widths=[40 * mm, 65 * mm, 65 * mm]),
        Spacer(1, 8),
        p("트리거는 profile_rule_changed 이벤트다. 에이전트는 read_profile 로 바뀐 규칙을 확인하고, read_decision_log 로 그 규칙 때문에 제외했던 공고를 찾아 다시 읽는다. 즉 <b>규칙·관심 분야·주간 처리량 중 하나가 바뀌면 같은 공고에 대한 행동이 달라진다</b>(관심 분야는 R6, 처리량은 R5로 같은 구조).", BODY),
        p("8. 통제·추적", H1),
        p("승인 게이트 — 외부 행동은 사람이 결정한다", H2),
        table([
            ["상황", "그래프 동작", "남는 기록"],
            ["발송 요청", "send_application_email 호출에서 interrupt 발생(실행되지 않음)", "approvals[] 에 도구 이름·인자·결정"],
            ["승인", "Command(resume={decisions:[approve]}) 로 이어서 실행", "원장에 sent + outbox/*.eml"],
            ["거절", "도구가 실행되지 않고 ToolMessage 로 거절 사유 전달", "원장에 rejected + 사용자 사유"],
        ], widths=[22 * mm, 76 * mm, 72 * mm]),
        Spacer(1, 6),
        p("거절 기록 예시(s4_rejected 원장): <font face='KRMono'>action=rejected, reason=“사용자 승인 거절에 따라 지원을 반려 및 중단합니다.”, evidence=“사용자가 send_application_email 승인 단계에서 반려함 (사유: 이번 주는 무리야. 다음에 하자.)”</font>", QUOTE),
        p("추적 — 파일 원장 + LangSmith", H2),
        p("원장은 append-only JSONL 이고, 각 행에 seq·event_id·listing_id·action·reason·rule_refs·evidence·artifact 가 있다. LangSmith 에는 모델 입출력·도구 호출·소요 시간이 모두 남아, 판단이 어디서 나왔는지 되짚을 수 있다. s1 이벤트 하나에 하위 실행 77개, s4 는 109개가 기록됐다.", BODY),
        p("추적 링크(로그인): " + LINKS["langsmith"], SMALL),
        p("공개 trace(로그인 없이 열람, 전체 7건은 저장소 docs/public-traces.md):<br/>"
          "s1 정상·승인·발송 — https://smith.langchain.com/public/a1e640a7-e08b-4e47-b9e3-c82700950b39/r/01a27056-08b4-744c-bc0e-6c33d88b2bb8<br/>"
          "s4 승인 거절 — https://smith.langchain.com/public/d97dd7f3-a7e4-440c-8dff-dead05abe948/r/01a27056-e547-76dd-813f-db9b06ed26e5", SMALL),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- 9쪽
    story += [
        p("9. 재현 검증", H1),
        p("저장소만 받으면 같은 입력에서 같은 판단이 나오는지 확인할 수 있다. 실제 Gemini 실행 기록(runs/)도 함께 들어 있어 과금 없이 검증할 수 있다.", BODY),
        p("실행 방법", H2),
        p("pip install -r requirements.txt<br/>export GOOGLE_API_KEY=...        # 무료 티어 키(결제 연결 없음)<br/>export LANGSMITH_API_KEY=...      # 선택: trace<br/>export LANGSMITH_TRACING=true<br/>PYTHONPATH=src python -m keeper list<br/>PYTHONPATH=src python -m keeper run scenarios/s1_helpful<br/>PYTHONPATH=src python -m keeper run-all", CODE),
        p("검증 명령", H2),
        p("python3 -m pytest tests -q                                    # 오프라인 74개<br/>KEEPER_LIVE=1 python3 -m pytest tests/test_scenarios_live.py -v   # 저장된 실행 기록을 기대값과 대조", CODE),
        p("무엇을 검사하나", H2),
        table([
            ["테스트 묶음", "검사 내용"],
            ["test_store (20)", "공고 머리말/본문 파싱, 원장 append·seq, 처리 표시, 주간 처리량 계산(7일 창), 마감까지 남은 일수, 시드 덮어쓰기"],
            ["test_tools (19)", "도구가 원문만 돌려주는지, 잘못된 action 거부, 경로 탈출 차단, 초안·발송본이 out/·outbox/ 에만 쓰이는지, 알림 예약"],
            ["test_agent_graph (5)", "대본 모델로 실제 그래프 실행 — 승인 전에는 발송되지 않고, 승인 후에만 실행되며, 거절하면 발송 0건"],
            ["test_runner (5)", "승인 결정 소비, 재시도 시 원장 되돌리기, 시나리오 시드, 기록 파일 생성"],
            ["test_scenarios_contract (25)", "시나리오·기대값 데이터 계약(이벤트 id 중복, 존재하는 공고 참조, 정상/침묵/중복/거절/보류 커버)"],
            ["test_scenarios_live (8)", "실제 실행 기록 7건을 expect.json 과 대조 + 모든 실행에 trace id 존재"],
        ], widths=[40 * mm, 130 * mm]),
        Spacer(1, 6),
        p("실행 환경", H2),
        p("Python 3.12 · deepagents 0.7.49 · langchain 1.x · langgraph 1.x · langchain-google-genai · 무료 티어 Gemini(gemini-3.5-flash-lite, gemini-3-flash-preview 등) · LangSmith 무료 플랜 · 실행 시각 2026-12-14(KST, 시나리오 기준 시각 2026-12-14 09:00 고정).", BODY),
        PageBreak(),
    ]

    # ---------------------------------------------------------------- 10쪽
    story += [
        p("10. Deep Agents 수행 단계 · 범위 · 한계", H1),
        p("Deep Agents 가 실제로 한 단계", H2),
        table([
            ["#", "단계", "실행에서 확인된 것"],
            ["1", "입력 해석", "list_inbox → read_event 로 이벤트 종류(신규·마감 변경·철회·규칙 변경)를 구분"],
            ["2", "근거 수집", "read_profile(규칙·처리량) → read_listing(원문) → read_history·read_decision_log(중복·이력) → weekly_load"],
            ["3", "판단", "규칙 순서 A~I 적용, 걸린 규칙 id 와 인용문을 정해 record_decision 으로 기록"],
            ["4", "산출물 작성", "write_artifact(계획표·체크리스트), create_application_draft(지원 메일), schedule_reminder(마감 2일 전)"],
            ["5", "승인 요청", "send_application_email 호출 → interrupt 로 정지(승인 전 실행 없음)"],
            ["6", "실행·마감", "승인 시 발송(outbox), 거절 시 rejected 기록. 이후 다음 이벤트로 이동"],
        ], widths=[8 * mm, 30 * mm, 132 * mm]),
        Spacer(1, 8),
        p("기존 자산과 새로 구현한 범위", H2),
        p("<b>가져온 것</b>: LangChain Deep Agents(create_deep_agent)의 에이전트 루프·파일 도구·서브에이전트 구조, LangGraph 의 interrupt/checkpoint 기반 Human-in-the-Loop, langchain-google-genai 의 Gemini 도구 호출, LangSmith 트레이싱.<br/><b>새로 만든 것</b>: 판단 규칙과 침묵 원칙을 담은 시스템 프롬프트, 8개 읽기 도구·4개 내부 쓰기 도구, 승인 게이트가 걸린 발송 도구, 이벤트·프로필·이력·원장 파일 모델, 시나리오 7종과 기대값 파일, 실행기(승인 결정 소비·무료 한도 모델 폴백·재시도 시 원장 되돌리기), 실행 기록 검증 테스트.", BODY),
        p("알려진 한계", H2),
        p("<b>① 발송은 시뮬레이션이다.</b> 실제 SMTP·포털 자동 접수는 붙이지 않았고 outbox/*.eml 로 대체했다. 실제 연동 시 send_application_email 만 교체하면 된다.<br/><b>② 이동 시간은 원문 단서로 판단한다.</b> 경로 탐색 API 없이 ‘부산 2박 3일’ 같은 명시적 단서와 거주 지역을 쓴다. 근교 행사처럼 애매한 경우 모델이 보수적으로 제외할 수 있다.<br/><b>③ 판단은 확률적이다.</b> 그래서 시나리오별 기대값(expect.json)을 두고 실행 후 대조한다. 규칙을 바꾸면 기대값도 함께 고쳐야 한다.<br/><b>④ 무료 티어 한도.</b> 모델별 일일 요청 수가 낮아 실행 중 모델이 바뀔 수 있다. 실제 사용 모델을 result.json 에 남긴다.<br/><b>⑤ 공고 수집은 파일 이벤트 입력이다.</b> 크롤러·메일 연동은 이 저장소에 없다(요강이 로컬 이벤트 재생을 인정).", BODY),
        p("다음 단계", H2),
        p("공고 수집을 메일·RSS 로 연결하고, 승인 UI(모바일 알림에서 승인/거절)를 붙이면 실제 생활에 바로 쓸 수 있다. 판단 규칙은 사용자가 편집하는 화면을 두고, 규칙 변경이 과거 판단을 다시 여는 구조(6번 실행)를 그대로 확장할 계획이다.", BODY),
        Spacer(1, 10),
        p("저장소 " + LINKS["repo"] + " · 영상 " + LINKS["video"], SMALL),
    ]

    doc.build(story)
    print("pdf:", OUT, OUT.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    build()
