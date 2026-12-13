"""에이전트 구성 — Deep Agents(create_deep_agent) 위에 도구와 승인 게이트를 얹는다."""

from __future__ import annotations

import os
from typing import Any

from deepagents import create_deep_agent
from langgraph.checkpoint.memory import InMemorySaver

from .prompts import CRITIC_PROMPT, SYSTEM_PROMPT
from .store import Workspace
from .tools import GATED_TOOLS, build_tools

DEFAULT_MODEL = "gemini-3-flash-preview"


def make_model(model: str | None = None) -> Any:
    """무료 티어 Gemini 모델을 만든다(유료 결제 경로 없음)."""
    from langchain_google_genai import ChatGoogleGenerativeAI

    name = model or os.environ.get("KEEPER_MODEL", DEFAULT_MODEL)
    return ChatGoogleGenerativeAI(model=name, temperature=0, max_retries=1)


def model_chain(model: str | None = None) -> list[str]:
    """무료 티어는 모델별 일일 요청 한도가 따로 있다.

    한 모델이 소진되면 같은 종류의 다른 모델로 넘어간다(무료 범위 안에서만).
    """
    first = model or os.environ.get("KEEPER_MODEL", DEFAULT_MODEL)
    fallbacks = os.environ.get(
        "KEEPER_MODEL_FALLBACKS", "gemini-3.5-flash-lite,gemini-3.1-flash-lite,gemini-flash-lite-latest"
    )
    chain = [first]
    for item in fallbacks.split(","):
        item = item.strip()
        if item and item not in chain:
            chain.append(item)
    return chain


def build_agent(
    ws: Workspace,
    model: Any | None = None,
    *,
    review: bool = True,
    checkpointer: Any = None,
):
    """작업 공간에 묶인 Deep Agent 를 만든다.

    review=True 면 '근거 검토자' 서브에이전트를 붙인다. 애매한 공고를 두 번 읽게 해
    판단 근거를 굳히는 역할이고, 스스로 외부 행동은 하지 못한다.
    """
    tools = build_tools(ws)
    subagents = []
    if review:
        subagents = [
            {
                "name": "evidence_checker",
                "description": (
                    "공고 원문과 사용자 규칙을 대조해 규칙별 위반/충족과 인용문을 돌려준다. "
                    "자격·참가비·반납·동의·거리 조건이 애매하거나 문장이 여러 곳에 흩어져 있을 때 부른다."
                ),
                "system_prompt": CRITIC_PROMPT,
                "tools": [t for t in tools if t.name in {"read_listing", "read_profile", "read_history"}],
            }
        ]
    return create_deep_agent(
        model=model or make_model(),
        tools=tools,
        system_prompt=SYSTEM_PROMPT,
        subagents=subagents,
        interrupt_on={name: True for name in GATED_TOOLS},
        checkpointer=checkpointer if checkpointer is not None else InMemorySaver(),
    )
