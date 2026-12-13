"""도구 단위 테스트 — 도구가 원문만 읽고, 외부 행동은 outbox 로만 나가는지 확인한다."""

import json
import os

import pytest


def test_today_uses_fixed_clock(tools):
    os.environ["KEEPER_NOW"] = "2026-12-14T09:00:00+09:00"
    data = json.loads(tools["today"].invoke({}))
    assert data["now_iso"].startswith("2026-12-14T09:00")


def test_list_inbox_reports_pending(ws, tools):
    (ws.root / "inbox" / "e1.json").write_text(
        json.dumps({"id": "e1", "type": "listing_published", "at": "", "payload": {"listing_id": "L-1031"}}),
        encoding="utf-8",
    )
    data = json.loads(tools["list_inbox"].invoke({}))
    assert data["pending_count"] == 1
    assert data["events"][0]["id"] == "e1"


def test_read_event_unknown(tools):
    data = json.loads(tools["read_event"].invoke({"event_id": "nope"}))
    assert "error" in data


def test_read_profile_mentions_rules(tools):
    data = json.loads(tools["read_profile"].invoke({}))
    assert data["rules"][0]["id"] == "R1"
    assert "무료" in data["rules"][0]["text"]


def test_search_listings_by_keyword(tools):
    data = json.loads(tools["search_listings"].invoke({"keyword": "해커톤"}))
    assert data["count"] >= 1
    assert all("해커톤" in row["title"] for row in data["listings"])


def test_search_listings_all(tools):
    data = json.loads(tools["search_listings"].invoke({}))
    assert data["count"] == 12


def test_read_listing_returns_body(tools):
    data = json.loads(tools["read_listing"].invoke({"listing_id": "L-1032"}))
    assert "참가비: 20,000원" in data["body"]
    assert data["header"]["host"] == "스튜디오모먼트"


def test_read_listing_unknown(tools):
    assert "error" in json.loads(tools["read_listing"].invoke({"listing_id": "L-0000"}))


def test_record_decision_writes_ledger_and_marks_handled(ws, tools):
    result = json.loads(
        tools["record_decision"].invoke(
            {
                "event_id": "e1",
                "listing_id": "L-1032",
                "action": "skip",
                "reason": "참가비가 있어 제외",
                "rule_refs": ["R1"],
                "evidence": "참가비: 20,000원",
            }
        )
    )
    assert result["recorded"]["action"] == "skip"
    assert ws.handled_ids() == {"e1"}
    assert ws.ledger()[0]["rule_refs"] == ["R1"]


def test_record_decision_rejects_unknown_action(tools):
    data = json.loads(
        tools["record_decision"].invoke(
            {"event_id": "e1", "listing_id": "L-1031", "action": "maybe", "reason": "x"}
        )
    )
    assert "error" in data


def test_read_decision_log_filters(tools, ws):
    ws.append_ledger({"event_id": "e1", "listing_id": "L-1031", "action": "prepare"})
    ws.append_ledger({"event_id": "e2", "listing_id": "L-1032", "action": "skip"})
    data = json.loads(tools["read_decision_log"].invoke({"listing_id": "L-1032"}))
    assert data["count"] == 1
    assert data["entries"][0]["action"] == "skip"


def test_weekly_load_reports_limit(tools, ws):
    ws.append_ledger({"event_id": "e1", "listing_id": "L-1031", "action": "prepare"})
    data = json.loads(tools["weekly_load"].invoke({}))
    assert data["limit"] == 3
    assert data["used"] == 1


def test_write_artifact_blocks_traversal(tools):
    data = json.loads(tools["write_artifact"].invoke({"name": "../escape.md", "content": "x"}))
    assert data.get("saved", "out/escape.md") .startswith("out/")


def test_write_artifact_saves(ws, tools):
    data = json.loads(tools["write_artifact"].invoke({"name": "plan-2026-12-14.md", "content": "# 계획"}))
    assert data["saved"] == "out/plan-2026-12-14.md"
    assert (ws.root / "out" / "plan-2026-12-14.md").read_text("utf-8") == "# 계획"


def test_create_application_draft(ws, tools):
    data = json.loads(
        tools["create_application_draft"].invoke(
            {"listing_id": "L-1031", "subject": "AI 아이디어 공모전 지원", "body": "안녕하세요, 하린입니다."}
        )
    )
    assert data["needs_approval"] is True
    assert data["to"] == "entry@ai-edu.example"
    content = (ws.root / data["draft"]).read_text("utf-8")
    assert "L-1031" in content and "하린" in content
    assert ws.ledger()[-1]["action"] == "draft_ready"


def test_create_draft_for_unknown_listing(tools):
    data = json.loads(tools["create_application_draft"].invoke({"listing_id": "L-0", "subject": "s", "body": "b"}))
    assert "error" in data


def test_send_email_writes_outbox_only(ws, tools):
    data = json.loads(
        tools["send_application_email"].invoke(
            {"listing_id": "L-1031", "to": "entry@ai-edu.example", "subject": "지원", "body": "본문"}
        )
    )
    assert data["sent"] and data["simulated"]
    outbox = list((ws.root / "outbox").glob("*.eml"))
    assert len(outbox) == 1
    assert "X-Keeper-Simulated: true" in outbox[0].read_text("utf-8")
    assert ws.ledger()[-1]["action"] == "sent"


def test_schedule_reminder_appends(ws, tools):
    data = json.loads(
        tools["schedule_reminder"].invoke(
            {"listing_id": "L-1031", "when": "2026-12-17T09:00:00+09:00", "text": "마감 2일 전"}
        )
    )
    assert data["scheduled"]["listing_id"] == "L-1031"
    assert (ws.root / "reminders.jsonl").read_text("utf-8").strip()


def test_tool_set_has_read_and_write_tools(rooted_tools):
    names = {t.name for t in rooted_tools}
    assert {"read_listing", "read_profile", "read_history", "record_decision", "send_application_email"} <= names
