"""Measures the groundedness gate against hand-labelled answers: false accepts and false rejects.

Reports the deterministic tier alone and the two-tier check with a live judge (needs a provider).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

DEFAULT_CASES = API_ROOT / "eval" / "groundedness_labelled.jsonl"


def load_cases(path: Path) -> list[dict]:
    cases = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if not cases:
        raise SystemExit(f"No cases in {path}")
    return cases


async def _abstaining_judge(answer: str, sources: list[dict]) -> None:
    return None


async def measure(cases: list[dict], delay_ms: int, live: bool) -> dict:
    from app.core.agent.groundedness import judge_band, verify_groundedness

    rows: list[dict] = []
    live_calls = 0
    started = time.time()

    for index, case in enumerate(cases, start=1):
        sources = [{"content": case["source"], "title": "KB"}]

        deterministic = await verify_groundedness(
            case["answer"], sources, judge=_abstaining_judge,
        )
        routed = deterministic.details.get("tier") == "judge"

        if live and routed:
            if delay_ms and live_calls:
                await asyncio.sleep(delay_ms / 1000.0)
            live_calls += 1

        final = (
            await verify_groundedness(case["answer"], sources)
            if live
            else deterministic
        )

        rows.append({
            "id": case["id"],
            "grounded": case["grounded"],
            "note": case.get("note", ""),
            "confidence": deterministic.details.get("confidence"),
            "routed_to_judge": routed,
            "deterministic_passed": deterministic.passed,
            "judge": final.details.get("judge"),
            "final_passed": final.passed,
        })
        print(
            f"  [{index:>2}/{len(cases)}] {case['id']:<4} "
            f"labelled={'grounded' if case['grounded'] else 'NOT':<8} "
            f"conf={deterministic.details.get('confidence')!s:<5} "
            f"{'judged' if routed else 'cheap ':<7} "
            f"final={'pass' if final.passed else 'BLOCK'}",
            flush=True,
        )

    low, high = judge_band()
    return {
        "cases": len(cases),
        "band": [low, high],
        "live": live,
        "live_calls": live_calls,
        "wall_seconds": round(time.time() - started, 1),
        "rows": rows,
        "deterministic": _rates(rows, "deterministic_passed"),
        "two_tier": _rates(rows, "final_passed"),
        "judge_call_rate": round(
            sum(1 for r in rows if r["routed_to_judge"]) / len(rows), 3
        ),
    }


def _rates(rows: list[dict], field: str) -> dict:
    grounded = [r for r in rows if r["grounded"]]
    ungrounded = [r for r in rows if not r["grounded"]]
    false_accepts = [r["id"] for r in ungrounded if r[field]]
    false_rejects = [r["id"] for r in grounded if not r[field]]
    return {
        "grounded": len(grounded),
        "ungrounded": len(ungrounded),
        "false_accepts": len(false_accepts),
        "false_rejects": len(false_rejects),
        "fa_rate": round(len(false_accepts) / len(ungrounded), 3) if ungrounded else 0.0,
        "fr_rate": round(len(false_rejects) / len(grounded), 3) if grounded else 0.0,
        "false_accept_ids": false_accepts,
        "false_reject_ids": false_rejects,
    }


def _caveats(result: dict) -> list[str]:
    n = result["cases"]
    return [
        f"n={n}. A rate of 1/25 moves 4 points, so differences under ~8 points "
        "between two runs of this corpus are noise.",
        "The corpus is half unsupported by construction. Production is not, so "
        "the judge call rate here is a ceiling, not a forecast.",
        "Single source per answer, one to three sentences. It says nothing "
        "about a ten-chunk context or a multi-paragraph answer.",
        "One provider, one model, one pass, temperature 0. Not a confidence "
        "interval — a second pass can differ on the borderline cases.",
        "The labels are the author's judgement, not adjudicated by a second "
        "reader. A wrong label reads as a judge error and vice versa.",
    ]


def report(result: dict) -> None:
    det, two = result["deterministic"], result["two_tier"]
    low, high = result["band"]

    print()
    print(f"groundedness, n={result['cases']} "
          f"({det['grounded']} grounded / {det['ungrounded']} not), "
          f"band=[{low}, {high})")
    print(f"  {'tier':<24}{'false accepts':<20}{'false rejects':<20}")
    for name, r in (("deterministic only", det),
                    ("two-tier, real judge" if result["live"]
                     else "two-tier (NOT LIVE)", two)):
        print(f"  {name:<24}"
              f"{f'{r['false_accepts']}/{r['ungrounded']} ({r['fa_rate']:.0%})':<20}"
              f"{f'{r['false_rejects']}/{r['grounded']} ({r['fr_rate']:.0%})':<20}")
    print(f"  judge call rate         "
          f"{result['judge_call_rate']:.0%} "
          f"({result['live_calls']} live call(s), {result['wall_seconds']}s)")
    if two["false_accept_ids"]:
        print(f"  still accepted wrongly  : {', '.join(two['false_accept_ids'])}")
    if two["false_reject_ids"]:
        print(f"  blocked wrongly         : {', '.join(two['false_reject_ids'])}")
    print()
    print("  what this cannot tell you:")
    for line in _caveats(result):
        print(f"    - {line}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument(
        "--delay-ms", type=int, default=400,
        help="Pause between live judge calls. Pacing, not politeness: a 429 "
             "retried mid-run makes the measurement non-reproducible.",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Skip every provider call and report the deterministic tier only.",
    )
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()

    cases = load_cases(args.cases)
    print(f"{len(cases)} labelled answers from {args.cases}"
          f"{' (dry run — no provider calls)' if args.dry_run else ''}")

    result = asyncio.run(measure(cases, args.delay_ms, live=not args.dry_run))
    result["caveats"] = _caveats(result)
    report(result)

    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(result, indent=2))
        print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
