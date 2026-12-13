"""실행기 테스트 — 승인 대기·재시도·기록 남기기 동작을 가짜 에이전트로 확인한다."""

import json
from pathlib import Path

from langchain_core.messages import AIMessage


class FakeAgent:
    """승인 게이트 흐름을 흉내내는 가짜 그래프."""

    def __init__(self, ws):
        self.ws = ws
        self.calls = 0

    def invoke(self, payload, config, version="v2"):
        self.calls += 1
        if isinstance(payload, dict) and "messages" in payload:
            return {
                "__interrupt__": [
                    {"value": {"action_requests": [{"name": "send_application_email", "args": {"listing_id": "L-1031"}}]}}
                ]
            }
        return {"messages": [AIMessage(content="승인 처리했습니다.")]}


class QuietAgent:
    def invoke(self, payload, config, version="v2"):
        return {"messages": [AIMessage(content="개입 없음")]}


class FailingAgent:
    def __init__(self):
        self.attempts = 0

    def invoke(self, payload, config, version="v2"):
        self.attempts += 1
        raise RuntimeError("503 UNAVAILABLE")


def make_scenario(tmp_path: Path, approvals=None, events=None) -> Path:
    d = tmp_path / "sc"
    d.mkdir()
    (d / "scenario.json").write_text(
        json.dumps(
            {
                "id": "sc_test",
                "title": "테스트",
                "description": "테스트 시나리오",
                "now": "2026-12-14T09:00:00+09:00",
                "events": events
                or [
                    {
                        "id": "e1",
                        "type": "listing_published",
                        "at": "2026-12-14T08:00:00+09:00",
                        "payload": {"listing_id": "L-1031"},
                    }
                ],
                "approvals": approvals or [],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return d


def test_runner_consumes_approval_and_writes_outputs(tmp_path, persona_dir):
    from keeper.runner import run_scenario

    scenario = make_scenario(tmp_path, approvals=[{"type": "approve", "message": "ok"}])
    result = run_scenario(
        scenario,
        run_root=tmp_path / "runs",
        persona_dir=persona_dir,
        agent_factory=lambda ws, model, review=True: FakeAgent(ws),
    )
    assert result.events[0]["approvals"][0]["decision"]["type"] == "approve"
    assert result.events[0]["final_message"]
    run_dir = tmp_path / "runs" / result.scenario
    assert (next(run_dir.iterdir()) / "result.json").exists()
    assert (next(run_dir.iterdir()) / "transcript.md").exists()


def test_runner_without_approval_rejects(tmp_path, persona_dir):
    from keeper.runner import run_scenario

    scenario = make_scenario(tmp_path)
    result = run_scenario(
        scenario,
        run_root=tmp_path / "runs",
        persona_dir=persona_dir,
        agent_factory=lambda ws, model, review=True: FakeAgent(ws),
    )
    assert result.events[0]["approvals"][0]["decision"]["type"] == "reject"


def test_runner_quiet_agent_has_no_interrupts(tmp_path, persona_dir):
    from keeper.runner import run_scenario

    scenario = make_scenario(tmp_path)
    result = run_scenario(
        scenario,
        run_root=tmp_path / "runs",
        persona_dir=persona_dir,
        agent_factory=lambda ws, model, review=True: QuietAgent(),
    )
    assert result.events[0]["approvals"] == []
    assert result.events[0]["final_message"] == "개입 없음"


def test_runner_retries_transient_failures(tmp_path, persona_dir, monkeypatch):
    from keeper import runner as runner_mod

    monkeypatch.setattr(runner_mod.time, "sleep", lambda *_: None)
    scenario = make_scenario(tmp_path)
    failing = FailingAgent()
    result = runner_mod.run_scenario(
        scenario,
        run_root=tmp_path / "runs",
        persona_dir=persona_dir,
        agent_factory=lambda ws, model, review=True: failing,
    )
    assert failing.attempts >= 3
    assert result.error and "503" in result.error


def test_runner_seeds_scenario_overlay(tmp_path, persona_dir):
    from keeper.runner import run_scenario

    d = make_scenario(tmp_path)
    (d / "seed").mkdir()
    (d / "seed" / "history.json").write_text(json.dumps({"notified": ["L-1031"]}), encoding="utf-8")
    result = run_scenario(
        d,
        run_root=tmp_path / "runs",
        persona_dir=persona_dir,
        agent_factory=lambda ws, model, review=True: QuietAgent(),
    )
    ws_path = Path(result.workspace)
    assert json.loads((ws_path / "history.json").read_text("utf-8"))["notified"] == ["L-1031"]
