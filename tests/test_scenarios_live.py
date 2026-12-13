"""실제 Gemini 실행 결과를 시나리오 기대값과 대조한다.

`python -m keeper run-all` 로 만든 runs/ 를 읽는다(과금·쿼터 없음).
대회 제출용 '재현 검증'이 이 파일이다: 저장소만 받아도 실행 기록을 그대로 검사할 수 있다.

    KEEPER_LIVE=1 pytest tests/test_scenarios_live.py -v
"""

import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RUNS = ROOT / "runs"
LIVE = os.environ.get("KEEPER_LIVE") == "1"

pytestmark = pytest.mark.skipif(not LIVE, reason="KEEPER_LIVE=1 일 때만 실행")


def latest_run(scenario: str) -> dict:
    base = RUNS / scenario
    if not base.exists():
        pytest.fail(f"{scenario} 실행 기록이 없다. `python -m keeper run scenarios/{scenario}` 먼저 실행")
    candidates = sorted(p for p in base.iterdir() if (p / "result.json").exists())
    if not candidates:
        pytest.fail(f"{scenario} result.json 이 없다")
    return json.loads((candidates[-1] / "result.json").read_text("utf-8"))


def ledger_actions(run_dir: Path) -> dict[str, list[dict]]:
    rows = {}
    for line in (run_dir / "workspace" / "ledger.jsonl").read_text("utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        rows.setdefault(row.get("event_id"), []).append(row)
    return rows


def run_dir_of(result: dict) -> Path:
    return Path(result["workspace"]).parent


@pytest.mark.parametrize(
    "scenario",
    [p.parent.name for p in sorted((ROOT / "scenarios").glob("*/scenario.json"))],
)
def test_scenario_matches_expectation(scenario):
    expect = json.loads((ROOT / "scenarios" / scenario / "expect.json").read_text("utf-8"))
    result = latest_run(scenario)
    assert not result.get("error"), f"{scenario} 실행 오류: {result.get('error')}"
    run_path = run_dir_of(result)
    actions = ledger_actions(run_path)

    for event_id, required in expect.get("required_actions", {}).items():
        got = [row["action"] for row in actions.get(event_id, [])]
        for action in required:
            assert action in got, f"{scenario}/{event_id}: {action} 가 없다 (실제: {got})"

    for event_id, forbidden in expect.get("forbidden_actions", {}).items():
        got = [row["action"] for row in actions.get(event_id, [])]
        for action in forbidden:
            assert action not in got, f"{scenario}/{event_id}: {action} 가 나오면 안 된다 (실제: {got})"

    if "max_outbox" in expect:
        outbox = list((run_path / "workspace" / "outbox").glob("*"))
        assert len(outbox) <= expect["max_outbox"], f"{scenario}: outbox {len(outbox)}건"

    if "outbox_min" in expect:
        outbox = list((run_path / "workspace" / "outbox").glob("*"))
        assert len(outbox) >= expect["outbox_min"], f"{scenario}: outbox {len(outbox)}건"

    for event_id, rules in expect.get("expect_rule_refs", {}).items():
        refs = [ref for row in actions.get(event_id, []) for ref in row.get("rule_refs", [])]
        assert any(r in refs for r in rules), f"{scenario}/{event_id}: 규칙 근거 {rules} 가 없다 (실제: {refs})"

    for event_id, needle in expect.get("evidence_contains", {}).items():
        evidence = " ".join(row.get("evidence", "") for row in actions.get(event_id, []))
        assert needle in evidence, f"{scenario}/{event_id}: 근거에 '{needle}' 가 없다"

    for event_id, decision_types in expect.get("approval_types", {}).items():
        got = [a["decision"]["type"] for a in next(e for e in result["events"] if e["event_id"] == event_id)["approvals"]]
        assert got == decision_types, f"{scenario}/{event_id}: 승인 결과 {got}"

    if "plan_contains" in expect:
        plan_text = ""
        for path in (run_path / "workspace" / "out").rglob("plan*.md"):
            plan_text += path.read_text("utf-8")
        for needle in expect["plan_contains"]:
            assert needle in plan_text, f"{scenario}: 계획표에 '{needle}' 가 없다"

    for needle in expect.get("must_mention", []):
        text = json.dumps(result, ensure_ascii=False)
        assert needle in text


def test_all_runs_have_traces():
    for directory in sorted(RUNS.glob("*/*/result.json")):
        data = json.loads(directory.read_text("utf-8"))
        if data.get("error"):
            continue
        assert data.get("trace_id"), f"{directory} 에 trace id 가 없다"
