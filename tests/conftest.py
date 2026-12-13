import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from keeper.store import Workspace  # noqa: E402


@pytest.fixture()
def persona_dir() -> Path:
    return ROOT / "data" / "persona"


@pytest.fixture()
def ws(tmp_path, persona_dir) -> Workspace:
    return Workspace.seed(tmp_path / "ws", persona_dir)


@pytest.fixture()
def tools(ws):
    from keeper.tools import build_tools

    return {t.name: t for t in build_tools(ws)}


@pytest.fixture()
def rooted_tools(ws):
    from keeper.tools import build_tools

    return build_tools(ws)


def write_scenario(tmp_path: Path, data: dict) -> Path:
    d = tmp_path / "scenario"
    d.mkdir()
    (d / "scenario.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return d
