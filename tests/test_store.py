"""저장소(작업 공간) 단위 테스트."""

import json

import pytest

from keeper.models import parse_dt, now_kst
from keeper.store import Workspace, _read_front_matter


def test_profile_has_six_rules(ws):
    profile = ws.profile()
    assert [r["id"] for r in profile.rules] == ["R1", "R2", "R3", "R4", "R5", "R6"]
    assert profile.weekly_capacity == 3
    assert "AI" in profile.interests


def test_listings_load_all(persona_dir, ws):
    listings = ws.listings()
    assert len(listings) == len(list(persona_dir.joinpath("listings").glob("*.md")))
    ids = {item.id for item in listings}
    assert {"L-1031", "L-1036", "L-1042"} <= ids


def test_listing_header_and_body(ws):
    item = ws.listing("L-1031")
    assert item.title.startswith("[전국] 2026 대학생")
    assert item.host == "한국AI교육협회"
    assert item.deadline.year == 2026
    assert "응모 자격" in item.body
    assert item.contact == "entry@ai-edu.example"


def test_missing_listing_returns_none(ws):
    assert ws.listing("L-9999") is None


def test_front_matter_requires_marker():
    header, body = _read_front_matter("no front matter here")
    assert header == {}
    assert body == "no front matter here"


def test_front_matter_parses_lists_and_bools():
    text = "---\nid: X-1\ntags: [a, b]\nopen: true\n---\nbody"
    header, body = _read_front_matter(text)
    assert header == {"id": "X-1", "tags": ["a", "b"], "open": True}
    assert body == "body"


def test_ledger_append_increments_seq(ws):
    first = ws.append_ledger({"event_id": "e1", "listing_id": "L-1031", "action": "skip"})
    second = ws.append_ledger({"event_id": "e2", "listing_id": "L-1031", "action": "defer"})
    assert first["seq"] == 1
    assert second["seq"] == 2
    assert len(ws.ledger()) == 2


def test_ledger_for_filters_listing(ws):
    ws.append_ledger({"event_id": "e1", "listing_id": "L-1031", "action": "skip"})
    ws.append_ledger({"event_id": "e2", "listing_id": "L-1037", "action": "prepare"})
    rows = ws.ledger_for("L-1031")
    assert len(rows) == 1
    assert rows[0]["listing_id"] == "L-1031"


def test_mark_handled_is_idempotent(ws):
    ws.mark_handled("e1", "skip")
    ws.mark_handled("e1", "skip")
    assert ws.handled_ids() == {"e1"}


def test_events_and_handled_filter(ws):
    (ws.root / "inbox" / "e1.json").write_text(
        json.dumps({"id": "e1", "type": "listing_published", "at": "", "payload": {"listing_id": "L-1031"}}),
        encoding="utf-8",
    )
    (ws.root / "inbox" / "e2.json").write_text(
        json.dumps({"id": "e2", "type": "listing_published", "at": "", "payload": {"listing_id": "L-1032"}}),
        encoding="utf-8",
    )
    ws.mark_handled("e1")
    pending = [e.id for e in ws.events() if e.id not in ws.handled_ids()]
    assert pending == ["e2"]


def test_weekly_load_counts_only_prepare(ws):
    ws.append_ledger({"event_id": "e1", "listing_id": "L-1031", "action": "prepare", "ts": now_kst().isoformat()})
    ws.append_ledger({"event_id": "e2", "listing_id": "L-1032", "action": "skip", "ts": now_kst().isoformat()})
    assert len(ws.weekly_load()) == 1


def test_weekly_load_ignores_old_entries(ws):
    ws.append_ledger({"event_id": "e1", "listing_id": "L-1031", "action": "prepare", "ts": "2026-11-01T09:00:00+09:00"})
    assert ws.weekly_load() == []


def test_due_listings_days_left(ws):
    (ws.root / "inbox" / "e1.json").write_text(
        json.dumps({"id": "e1", "type": "listing_published", "at": "", "payload": {"listing_id": "L-1031"}}),
        encoding="utf-8",
    )
    import os

    os.environ["KEEPER_NOW"] = "2026-12-14T09:00:00+09:00"
    due = ws.due_listings()
    assert due[0]["listing_id"] == "L-1031"
    assert 4 < due[0]["days_left"] < 6


def test_write_out_and_read_back(ws):
    rel = ws.write_out("nested/plan.md", "# 계획")
    assert (ws.root / rel).read_text("utf-8") == "# 계획"
    assert ws.read_out("nested/plan.md") == "# 계획"


def test_seed_overlay_profile(tmp_path, persona_dir):
    overlay = tmp_path / "over"
    overlay.mkdir()
    profile = json.loads((persona_dir / "profile.json").read_text("utf-8"))
    profile["weekly_capacity"] = 7
    (overlay / "profile.json").write_text(json.dumps(profile, ensure_ascii=False), encoding="utf-8")
    ws = Workspace.seed(tmp_path / "ws2", persona_dir, {"profile.json": overlay / "profile.json"})
    assert ws.profile().weekly_capacity == 7


def test_update_listing_header(ws):
    ws.update_listing_header("L-1037", {"deadline": "2026-12-22T18:00:00+09:00"})
    item = ws.listing("L-1037")
    assert item.header["deadline"] == "2026-12-22T18:00:00+09:00"
    assert "에세이 공모전" in item.body


def test_parse_dt_handles_naive():
    assert parse_dt("2026-12-14T09:00:00").tzinfo is not None


def test_outbox_write_and_list(ws):
    rel = ws.outbox_write("L-1-test.eml", "To: a@b.c")
    assert ws.outbox_items()[0].name == "L-1-test.eml"
    assert rel.startswith("outbox/")


def test_history_defaults(ws):
    assert ws.history()["notified"] == []


def test_decisions_for(ws):
    ws.append_ledger({"event_id": "e1", "listing_id": "L-1037", "action": "prepare"})
    ws.append_ledger({"event_id": "e2", "listing_id": "L-1037", "action": "sent"})
    assert ws.decisions_for("L-1037") == ["prepare", "sent"]
