"""LangSmith trace 링크 만들기.

실행 기록(result.json·설명서)에 trace 링크를 남기기 위해 프로젝트/조직 id 를 한 번만
조회해 캐시한다. 키는 환경변수(LANGSMITH_API_KEY)로만 읽고 파일에 쓰지 않는다.
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

CACHE = Path(__file__).resolve().parents[2] / ".langsmith_project.json"
BASE = "https://smith.langchain.com"


def _get(url: str) -> list | dict:
    key = os.environ.get("LANGSMITH_API_KEY") or os.environ.get("LANGCHAIN_API_KEY")
    if not key:
        raise RuntimeError("LANGSMITH_API_KEY 가 없습니다.")
    req = urllib.request.Request(url, headers={"x-api-key": key})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def project_info(project: str | None = None) -> dict:
    project = project or os.environ.get("LANGSMITH_PROJECT", "langchain-personal-agent")
    if CACHE.exists():
        cached = json.loads(CACHE.read_text("utf-8"))
        if cached.get("name") == project:
            return cached
    rows = _get(f"https://api.smith.langchain.com/api/v1/sessions?name={project}")
    if not rows:
        raise RuntimeError(f"LangSmith 프로젝트 {project} 를 찾지 못했습니다.")
    row = rows[0]
    info = {"name": project, "project_id": row["id"], "org_id": row["tenant_id"]}
    CACHE.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
    return info


def trace_url(trace_id: str, project: str | None = None) -> str | None:
    if not trace_id:
        return None
    try:
        info = project_info(project)
    except Exception:
        return None
    return f"{BASE}/o/{info['org_id']}/projects/p/{info['project_id']}/r/{trace_id}"


def project_url(project: str | None = None) -> str | None:
    try:
        info = project_info(project)
    except Exception:
        return None
    return f"{BASE}/o/{info['org_id']}/projects/p/{info['project_id']}"
