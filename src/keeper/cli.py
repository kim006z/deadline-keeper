"""명령줄 인터페이스.

    python -m keeper list
    python -m keeper run scenarios/s1_helpful
    python -m keeper run-all
    python -m keeper verify runs/s1_helpful/<stamp>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .runner import run_scenario

ROOT = Path(__file__).resolve().parents[2]


def cmd_list(_: argparse.Namespace) -> int:
    for path in sorted((ROOT / "scenarios").glob("*/scenario.json")):
        data = json.loads(path.read_text("utf-8"))
        print(f"{data['id']:<16} {data['title']}")
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    scenario_dir = Path(args.scenario)
    if not scenario_dir.is_absolute():
        scenario_dir = ROOT / scenario_dir
    result = run_scenario(
        scenario_dir,
        run_root=ROOT / args.run_root,
        persona_dir=ROOT / "data" / "persona",
        model_name=args.model,
        review=not args.no_review,
    )
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    return 0 if not result.error else 1


def cmd_run_all(args: argparse.Namespace) -> int:
    failures = []
    for path in sorted((ROOT / "scenarios").glob("*/scenario.json")):
        result = run_scenario(
            path.parent,
            run_root=ROOT / args.run_root,
            persona_dir=ROOT / "data" / "persona",
            model_name=args.model,
            review=not args.no_review,
        )
        status = "ok" if not result.error else f"error: {result.error}"
        print(f"[{result.scenario}] {status}")
        if result.error:
            failures.append(result.scenario)
    return 0 if not failures else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="keeper", description="마감지킴이 실행기")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="시나리오 목록").set_defaults(func=cmd_list)

    run = sub.add_parser("run", help="시나리오 하나 실행")
    run.add_argument("scenario")
    run.add_argument("--model", default=None)
    run.add_argument("--run-root", default="runs")
    run.add_argument("--no-review", action="store_true", help="근거 검토자 서브에이전트 없이 실행")
    run.set_defaults(func=cmd_run)

    run_all = sub.add_parser("run-all", help="모든 시나리오 실행")
    run_all.add_argument("--model", default=None)
    run_all.add_argument("--run-root", default="runs")
    run_all.add_argument("--no-review", action="store_true")
    run_all.set_defaults(func=cmd_run_all)

    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
