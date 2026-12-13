"""자료 구조 정의.

이 파일의 모든 객체는 파일(JSON/Markdown)에서 읽어 만들어진다.
에이전트는 이 구조를 직접 다루지 않고 tools.py의 도구를 통해서만 접근한다.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from typing import Any

KST = timezone(timedelta(hours=9))


def now_kst() -> datetime:
    """현재 시각(KST). 테스트에서는 KEEPER_NOW 환경변수로 고정한다."""
    import os

    fixed = os.environ.get("KEEPER_NOW")
    if fixed:
        return datetime.fromisoformat(fixed).astimezone(KST)
    return datetime.now(KST)


def parse_dt(value: str) -> datetime:
    """ISO8601 문자열을 KST aware datetime으로."""
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=KST)
    return dt.astimezone(KST)


def fmt_dt(dt: datetime) -> str:
    return dt.astimezone(KST).strftime("%Y-%m-%d %H:%M KST")


@dataclass
class Profile:
    """사용자 정의 — 대상, 목표, 선호(대회 요강의 '사용자' 항목)."""

    name: str
    age: int
    affiliation: str
    region: str
    goals: list[str]
    interests: list[str]
    weekly_capacity: int
    rules: list[dict[str, Any]]
    notification_channel: str = "email"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Profile":
        return cls(
            name=data["name"],
            age=data["age"],
            affiliation=data["affiliation"],
            region=data["region"],
            goals=list(data.get("goals", [])),
            interests=list(data.get("interests", [])),
            weekly_capacity=int(data.get("weekly_capacity", 3)),
            rules=list(data.get("rules", [])),
            notification_channel=data.get("notification_channel", "email"),
        )

    def rule(self, rule_id: str) -> dict[str, Any] | None:
        for r in self.rules:
            if r["id"] == rule_id:
                return r
        return None

    def rule_index(self) -> dict[str, str]:
        return {r["id"]: r["text"] for r in self.rules}


@dataclass
class Listing:
    """공고 원문. header는 front-matter, body는 사람이 읽는 공고문."""

    id: str
    header: dict[str, Any]
    body: str
    path: str

    @property
    def title(self) -> str:
        return str(self.header.get("title", ""))

    @property
    def host(self) -> str:
        return str(self.header.get("host", ""))

    @property
    def deadline(self) -> datetime | None:
        raw = self.header.get("deadline")
        return parse_dt(raw) if raw else None

    @property
    def contact(self) -> str:
        return str(self.header.get("contact", ""))

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "host": self.host,
            "deadline": self.header.get("deadline", ""),
            "status": self.header.get("status", "open"),
            "path": self.path,
        }


@dataclass
class Event:
    """입력 이벤트 — 파일 도착, 일정 변경, 결과 발표 등."""

    id: str
    type: str
    at: str
    payload: dict[str, Any]
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def listing_id(self) -> str | None:
        return self.payload.get("listing_id")

    def summary(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "at": self.at,
            "listing_id": self.listing_id,
            "summary": self.payload.get("summary", ""),
        }
