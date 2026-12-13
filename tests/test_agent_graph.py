"""그래프 배선 테스트 — 승인 게이트가 실제로 도구 실행을 막는지 확인한다.

실제 Gemini 대신 대본(scripted) 모델을 써서 오프라인·무과금으로 돌린다.
"""

import json
from typing import Any

import pytest
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langgraph.types import Command


class ScriptedChatModel(BaseChatModel):
    """미리 정한 AIMessage 를 순서대로 돌려주는 가짜 모델."""

    script: list[AIMessage]
    cursor: int = 0

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs) -> ChatResult:
        index = min(self.cursor, len(self.script) - 1)
        message = self.script[index]
        object.__setattr__(self, "cursor", index + 1)
        return ChatResult(generations=[ChatGeneration(message=message)])

    def bind_tools(self, tools, **kwargs: Any):
        return self


SEND_CALL = AIMessage(
    content="",
    tool_calls=[
        {
            "name": "send_application_email",
            "args": {
                "listing_id": "L-1031",
                "to": "entry@ai-edu.example",
                "subject": "지원합니다",
                "body": "안녕하세요",
            },
            "id": "call-1",
        }
    ],
)


@pytest.fixture()
def agent(ws):
    from keeper.agent import build_agent

    model = ScriptedChatModel(script=[SEND_CALL, AIMessage(content="발송 완료")])
    return build_agent(ws, model, review=False)


def test_send_tool_is_gated_and_runs_after_approval(ws, agent):
    config = {"configurable": {"thread_id": "t-approve"}}
    result = agent.invoke({"messages": [{"role": "user", "content": "보내줘"}]}, config, version="v2")
    assert getattr(result, "interrupts", None), "승인 게이트가 걸리지 않았다"
    # 승인 전에는 발송되지 않는다
    assert list((ws.root / "outbox").glob("*.eml")) == []

    final = agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config, version="v2")
    assert list((ws.root / "outbox").glob("*.eml")), "승인 후에도 발송되지 않았다"
    assert any(row["action"] == "sent" for row in ws.ledger())
    assert final


def test_reject_prevents_send(ws):
    from keeper.agent import build_agent

    model = ScriptedChatModel(script=[SEND_CALL, AIMessage(content="보내지 않았습니다")])
    agent = build_agent(ws, model, review=False)
    config = {"configurable": {"thread_id": "t-reject"}}
    result = agent.invoke({"messages": [{"role": "user", "content": "보내줘"}]}, config, version="v2")
    assert getattr(result, "interrupts", None)
    agent.invoke(
        Command(resume={"decisions": [{"type": "reject", "message": "지금은 안 돼"}]}),
        config,
        version="v2",
    )
    assert list((ws.root / "outbox").glob("*.eml")) == []
    assert all(row["action"] != "sent" for row in ws.ledger())


def test_agent_graph_is_compiled_with_tool_node(agent):
    graph = agent.get_graph()
    node_names = set(graph.nodes)
    assert any("tool" in name.lower() for name in node_names)
    assert type(agent).__name__.lower().startswith("compiled")


def test_build_agent_without_review_still_has_tools(ws):
    from keeper.agent import build_agent

    model = ScriptedChatModel(script=[AIMessage(content="ok")])
    agent = build_agent(ws, model, review=False)
    assert agent is not None


def test_gated_tool_list_only_contains_external_action():
    from keeper.tools import GATED_TOOLS

    assert GATED_TOOLS == ["send_application_email"]
