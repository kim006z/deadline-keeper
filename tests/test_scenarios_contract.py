"""시나리오 파일 자체의 계약 검사 — 데이터가 어긋나면 실행 전에 잡는다."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = sorted((ROOT / "scenarios").glob("*/scenario.json"))
ACTIONS = {"skip", "defer", "prepare", "draft_ready", "sent", "rejected", "updated", "no_action", "closed"}


def load(path: Path) -> dict:
    return json.loads(path.read_text("utf-8"))


def listing_ids() -> set[str]:
    ids = set()
    for path in (ROOT / "data" / "persona" / "listings").glob("*.md"):
        for line in path.read_text("utf-8").splitlines():
            if line.startswith("id:"):
                ids.add(line.split(":", 1)[1].strip())
                break
    return ids


def test_at_least_seven_scenarios():
    assert len(SCENARIOS) >= 7


@pytest.mark.parametrize("path", SCENARIOS, ids=lambda p: p.parent.name)
def test_scenario_shape(path):
    data = load(path)
    assert data["id"] == path.parent.name
    assert data["events"], "이벤트가 없다"
    assert data.get("now"), "기준 시각(now)이 없다"
    ids = [e["id"] for e in data["events"]]
    assert len(ids) == len(set(ids)), "이벤트 id 중복"
    (path.parent / "expect.json").exists()


@pytest.mark.parametrize("path", SCENARIOS, ids=lambda p: p.parent.name)
def test_event_payloads_reference_existing_listings(path):
    data = load(path)
    known = listing_ids()
    for event in data["events"]:
        listing_id = event["payload"].get("listing_id")
        if listing_id:
            assert listing_id in known, f"{listing_id} 공고가 없다"


@pytest.mark.parametrize("path", SCENARIOS, ids=lambda p: p.parent.name)
def test_expected_actions_are_known(path):
    expect = load(path.parent / "expect.json")
    for mapping in ("required_actions", "forbidden_actions"):
        for event_id, actions in expect.get(mapping, {}).items():
            assert set(actions) <= ACTIONS, f"{event_id} 에 알 수 없는 action"
    covered = set(expect.get("required_actions", {}))
    events = {e["id"] for e in load(path)["events"]}
    assert covered <= events


def test_cover_required_judgement_cases():
    """심사에서 요구하는 정상/침묵·보류/중복·정정/승인·거절이 모두 있어야 한다."""
    names = {p.parent.name for p in SCENARIOS}
    assert {"s1_helpful", "s2_silent", "s3_duplicate", "s4_rejected", "s5_deferred"} <= names


def test_s6_relaxes_r1_in_seeded_profile():
    profile = load(ROOT / "scenarios" / "s6_personalized" / "seed" / "profile.json")
    r1 = next(r for r in profile["rules"] if r["id"] == "R1")
    assert "1만원 이하" in r1["text"]


def test_s5_seed_fills_weekly_capacity():
    rows = [
        json.loads(line)
        for line in (ROOT / "scenarios" / "s5_deferred" / "seed" / "ledger.jsonl").read_text("utf-8").splitlines()
        if line.strip()
    ]
    assert len([r for r in rows if r["action"] == "prepare"]) == 3
