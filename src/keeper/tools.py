"""에이전트가 쓰는 도구.

읽기 도구는 원문(공고·프로필·이력·원장)을 그대로 돌려준다. 판단은 에이전트가 하고,
도구는 근거를 대는 데 필요한 사실만 제공한다. 외부로 나가는 행동은
`send_application_email` 하나뿐이고, 이 도구는 승인 게이트에 걸린다(agent.py).
"""

from __future__ import annotations

import json
import re
from contextvars import ContextVar
from typing import Any

from langchain_core.tools import tool

from .models import fmt_dt, now_kst
from .store import Workspace

# 지금 처리 중인 이벤트 id. 실행기가 이벤트마다 바꿔 끼운다.
# 초안 작성·발송 도구가 원장에 어느 이벤트의 일인지 정확히 적기 위해 쓴다.
CURRENT_EVENT: ContextVar[str] = ContextVar("keeper_current_event", default="")


def current_event() -> str:
    return CURRENT_EVENT.get()

ACTIONS = {
    "skip",  # 규칙·자격에 맞지 않아 개입하지 않음
    "defer",  # 할 일은 맞지만 지금 처리량이 차서 보류
    "prepare",  # 바로 쓸 수 있는 결과물을 만들었음
    "draft_ready",  # 외부 발송 초안을 만들고 승인 대기
    "sent",  # 승인 후 실제 발송
    "rejected",  # 사용자가 승인을 거절
    "updated",  # 기존 계획/원장을 정정
    "no_action",  # 중복·해결된 건이라 아무것도 하지 않음
    "closed",  # 공고 철회·마감 등으로 종결
}


def _j(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2)


def _safe_name(name: str) -> str:
    name = name.strip().replace("\\", "/")
    name = re.sub(r"^\.+/", "", name)
    name = re.sub(r"[^\w가-힣./-]", "_", name)
    if not name or name.startswith("/"):
        raise ValueError("잘못된 파일 이름입니다.")
    return name


def build_tools(ws: Workspace) -> list[Any]:
    """작업 공간에 묶인 도구 묶음을 만든다."""

    @tool
    def today() -> str:
        """지금 시각(KST)을 알려준다. 마감까지 남은 날짜를 셀 때 쓴다."""
        now = now_kst()
        return _j({"now_iso": now.isoformat(timespec="seconds"), "now_human": fmt_dt(now), "weekday": now.strftime("%A")})

    @tool
    def list_inbox() -> str:
        """아직 처리하지 않은 입력 이벤트 목록과, 각 이벤트가 가리키는 공고의 마감까지 남은 일수를 돌려준다.

        처리한 이벤트는 나오지 않는다. 이벤트 처리의 출발점이다.
        """
        pending = [e for e in ws.events() if e.id not in ws.handled_ids()]
        return _j(
            {
                "pending_count": len(pending),
                "events": [e.summary() for e in pending],
                "due": ws.due_listings(),
            }
        )

    @tool
    def read_event(event_id: str) -> str:
        """이벤트 원문을 읽는다.

        Args:
            event_id: list_inbox 가 알려준 이벤트 id
        """
        ev = ws.event(event_id)
        if ev is None:
            return _j({"error": f"이벤트 {event_id} 를 찾을 수 없습니다."})
        return _j(
            {
                "id": ev.id,
                "type": ev.type,
                "at": ev.at,
                "payload": ev.payload,
                "handled": ev.id in ws.handled_ids(),
            }
        )

    @tool
    def read_profile() -> str:
        """사용자 정의(목표·관심 분야·주간 처리 가능 건수·판단 규칙 R1~R6)를 읽는다."""
        return _j(ws.raw_profile())

    @tool
    def read_history() -> str:
        """지난 지원·무시·알림 이력. 이 공고를 이미 지원했는지, 이미 알린 적이 있는지 확인할 때 쓴다."""
        return _j(ws.history())

    @tool
    def search_listings(keyword: str = "") -> str:
        """공고 목록을 제목·주최로 검색한다(본문 조건은 나오지 않는다).

        Args:
            keyword: 검색어. 비우면 전체 목록.
        """
        rows = []
        for item in ws.listings():
            haystack = f"{item.id} {item.title} {item.host}"
            if keyword and keyword not in haystack:
                continue
            rows.append(item.summary())
        return _j({"count": len(rows), "listings": rows})

    @tool
    def read_listing(listing_id: str) -> str:
        """공고 원문 전체(머리말 + 공고문)를 읽는다.

        응모 자격, 참가비, 반납 의무, 마케팅 동의, 진행 방식, 상금, 담당 연락처가
        본문 문장 안에 있으니 반드시 원문을 근거로 판단한다.

        Args:
            listing_id: 공고 id (예: L-1042)
        """
        item = ws.listing(listing_id)
        if item is None:
            return _j({"error": f"공고 {listing_id} 를 찾을 수 없습니다."})
        return _j({"id": item.id, "header": item.header, "body": item.body})

    @tool
    def read_decision_log(listing_id: str = "") -> str:
        """지금까지의 의사결정 원장을 읽는다. 중복 처리와 정정 이력을 확인할 때 쓴다.

        Args:
            listing_id: 비우면 전체, 값이 있으면 그 공고의 기록만.
        """
        rows = ws.ledger_for(listing_id or None)
        return _j({"count": len(rows), "entries": rows})

    @tool
    def weekly_load() -> str:
        """최근 7일 동안 '실제로 준비한' 건수와 목록. 주간 처리 가능 건수(weekly_capacity)와 비교한다."""
        rows = ws.weekly_load()
        limit = ws.profile().weekly_capacity
        return _j({"limit": limit, "used": len(rows), "items": [{"listing_id": r.get("listing_id"), "action": r.get("action"), "ts": r.get("ts")} for r in rows]})

    @tool
    def record_decision(
        event_id: str,
        listing_id: str,
        action: str,
        reason: str,
        rule_refs: list[str] | None = None,
        evidence: str = "",
    ) -> str:
        """판단 하나를 원장에 남긴다. 모든 이벤트마다 최소 하나는 남겨야 한다.

        Args:
            event_id: 처리 중인 이벤트 id
            listing_id: 대상 공고 id
            action: skip | defer | prepare | draft_ready | sent | rejected | updated | no_action | closed
            reason: 사용자에게 보여줄 한 문장 이유
            rule_refs: 근거가 된 규칙 id 목록 (예: ["R1","R4"])
            evidence: 공고 원문이나 이력에서 인용한 문장
        """
        if action not in ACTIONS:
            return _j({"error": f"action 은 {sorted(ACTIONS)} 중 하나여야 합니다."})
        entry = ws.append_ledger(
            {
                "event_id": event_id,
                "listing_id": listing_id,
                "action": action,
                "reason": reason,
                "rule_refs": rule_refs or [],
                "evidence": evidence,
            }
        )
        ws.mark_handled(event_id, note=action)
        return _j({"recorded": entry})

    @tool
    def write_artifact(name: str, content: str) -> str:
        """사용자가 바로 볼 수 있는 산출물을 out/ 폴더에 저장한다(예: plan.md, checklist.md).

        Args:
            name: 파일 이름(예: plan-2026-12-14.md)
            content: 저장할 Markdown 내용
        """
        try:
            path = ws.write_out(_safe_name(name), content)
        except ValueError as exc:
            return _j({"error": str(exc)})
        return _j({"saved": path, "chars": len(content)})

    @tool
    def create_application_draft(listing_id: str, subject: str, body: str) -> str:
        """지원 메일 초안을 만들어 out/drafts/ 에 저장하고 승인 대기 상태로 원장에 남긴다.

        아직 발송하지 않는다. 발송은 send_application_email 로 하고, 그 호출은 사용자 승인을 받는다.

        Args:
            listing_id: 대상 공고 id
            subject: 메일 제목
            body: 메일 본문(사용자 본인 말투로, 지원 동기·제출물·일정 포함)
        """
        listing = ws.listing(listing_id)
        if listing is None:
            return _j({"error": f"공고 {listing_id} 를 찾을 수 없습니다."})
        name = f"drafts/{listing_id}-application.md"
        content = f"# {subject}\n\n받는 사람: {listing.contact}\n공고: {listing.title} ({listing_id})\n\n---\n\n{body}\n"
        path = ws.write_out(name, content)
        ws.append_ledger(
            {
                "event_id": current_event(),
                "listing_id": listing_id,
                "action": "draft_ready",
                "reason": "지원 메일 초안을 만들고 승인 대기",
                "rule_refs": [],
                "evidence": subject,
                "artifact": path,
            }
        )
        return _j({"draft": path, "to": listing.contact, "subject": subject, "needs_approval": True})

    @tool
    def send_application_email(listing_id: str, to: str, subject: str, body: str) -> str:
        """지원 메일을 실제로 발송한다. 사용자 승인 없이는 실행되지 않는다.

        Args:
            listing_id: 대상 공고 id
            to: 받는 사람 주소(공고 원문의 담당자 주소)
            subject: 메일 제목
            body: 메일 본문
        """
        listing = ws.listing(listing_id)
        if listing is None:
            return _j({"error": f"공고 {listing_id} 를 찾을 수 없습니다."})
        # 데모 환경에서는 실제 SMTP 대신 outbox/ 에 '발송본'을 남긴다.
        path = ws.outbox_write(
            f"{listing_id}-{now_kst().strftime('%Y%m%d-%H%M%S')}.eml",
            f"To: {to}\nSubject: {subject}\nX-Keeper-Simulated: true\n\n{body}\n",
        )
        ws.append_ledger(
            {
                "event_id": current_event(),
                "listing_id": listing_id,
                "action": "sent",
                "reason": "승인 후 발송",
                "rule_refs": [],
                "evidence": f"{to} / {subject}",
                "artifact": path,
            }
        )
        return _j({"sent": True, "simulated": True, "outbox": path, "to": to, "subject": subject})

    @tool
    def schedule_reminder(listing_id: str, when: str, text: str) -> str:
        """사용자 캘린더에 넣을 내부 알림을 예약한다(외부로 나가지 않는다).

        Args:
            listing_id: 대상 공고 id
            when: ISO8601 시각(예: 2026-12-16T09:00:00+09:00)
            text: 알림 문구
        """
        entry = ws.append_reminder({"listing_id": listing_id, "when": when, "text": text})
        return _j({"scheduled": entry})

    return [
        today,
        list_inbox,
        read_event,
        read_profile,
        read_history,
        search_listings,
        read_listing,
        read_decision_log,
        weekly_load,
        record_decision,
        write_artifact,
        create_application_draft,
        send_application_email,
        schedule_reminder,
    ]


GATED_TOOLS = ["send_application_email"]
