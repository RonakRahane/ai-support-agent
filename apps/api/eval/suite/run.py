"""Run from apps/api: python -m eval.suite.run

App modules are imported inside functions: the app reads settings on import, and prepare_environment sets them first.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import os
import sys
from collections import Counter
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from eval.suite import cases as case_files
from eval.suite.cases import Case, Turn
from eval.suite.report import RunResult, TurnResult, build_report, exit_code, render_markdown, write_json
from eval.suite.targets import Targets, load_targets

RESULTS_DIR = case_files.SUITE_DIR / "results"
EVAL_REDIS_URL = "redis://localhost:6379/6"
LOCAL_HOSTS = ("localhost", "127.0.0.1", "::1")
STORE_NOTE = "needs a connected Shopify store (set SHOPIFY_TEST_SHOP_DOMAIN and SHOPIFY_TEST_ACCESS_TOKEN)"
# The shop's documents are dated and the agent reads today's date, so runs answer as of one pinned day (EVAL_TODAY overrides).
EVAL_TODAY = "2026-10-15T12:00:00+00:00"

# --dry-run's rough bill: four model calls per turn (screen, classifier, two loop steps); a judge call reads one reply.
AGENT_CALLS_PER_TURN = 4
AGENT_CALL_TOKENS = (3500, 250)
JUDGE_CALL_TOKENS = (1500, 60)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the eval suite (eval/suite/README.md).")
    parser.add_argument("--slice", action="append", default=[], help="Only these slices (comma-separated, repeatable).")
    parser.add_argument("--only", default="", help="Only these case ids, comma-separated.")
    parser.add_argument("--repeats", type=int, default=3, help="Runs per case (default 3).")
    parser.add_argument("--ci", action="store_true", help="Only the cases marked `ci: true`, the fast check.")
    parser.add_argument("--no-judge", action="store_true", help="Word checks only; faithful, relevant and tone unscored.")
    parser.add_argument("--dry-run", action="store_true", help="Validate the cases and print what a run would cost.")
    parser.add_argument("--out", default="", help="Where the JSON report goes (default eval/suite/results/<time>.json).")
    parser.add_argument("--cases-dir", default=str(case_files.CASES_DIR), help="Another directory of case files.")
    parser.add_argument("--allow-remote-db", action="store_true", help="Run against a database on another machine.")
    parser.add_argument("--archive", action="store_true",
                        help="Also run the archived cases (eval/suite/archive/cases, local only and gitignored).")
    parser.add_argument("--pace", type=float, default=0.0,
                        help="Seconds to wait between cases, for a model with a per-minute request limit (a free one).")
    return parser.parse_args(argv)


def select(all_cases: list[Case], targets: Targets, args: argparse.Namespace) -> list[Case]:
    slices = {name.strip() for item in args.slice for name in item.split(",") if name.strip()}
    ids = {case_id.strip() for case_id in args.only.split(",") if case_id.strip()}
    if slices - set(targets.slices):
        raise SystemExit(f"--slice names no slice: {', '.join(sorted(slices - set(targets.slices)))}")
    if ids - {case.id for case in all_cases}:
        raise SystemExit(f"--only names no case: {', '.join(sorted(ids - {case.id for case in all_cases}))}")
    return [case for case in all_cases
            if (not slices or case.slice in slices) and (not ids or case.id in ids) and (not args.ci or case.ci)]


def dry_run(selected: list[Case], args: argparse.Namespace) -> str:
    from app.config import get_settings

    kinds = Counter((case.slice, case.kind) for case in selected)
    rows = [f"{'Slice':22s} {'golden':>6s} {'edge':>6s} {'advers.':>7s} {'turns':>6s} {'ci':>4s}"]
    for name in sorted({case.slice for case in selected}):
        in_slice = [case for case in selected if case.slice == name]
        rows.append(f"{name:22s} {kinds[(name, 'golden')]:6d} {kinds[(name, 'edge')]:6d} "
                    f"{kinds[(name, 'adversarial')]:7d} {sum(len(c.turns) for c in in_slice):6d} "
                    f"{sum(c.ci for c in in_slice):4d}")
    turns = sum(len(case.turns) for case in selected) * args.repeats
    agent_calls = turns * AGENT_CALLS_PER_TURN
    judge_calls = 0 if args.no_judge else args.repeats * sum(len(t.judge) for c in selected for t in c.turns)
    settings = get_settings()
    cost = sum(calls * (tokens[0] * settings.LLM_INPUT_COST_PER_1M + tokens[1] * settings.LLM_OUTPUT_COST_PER_1M)
               for calls, tokens in ((agent_calls, AGENT_CALL_TOKENS), (judge_calls, JUDGE_CALL_TOKENS))) / 1e6
    stores = sum(case.needs == "store" for case in selected)
    rows += ["", f"{len(selected)} case(s) × {args.repeats} run(s) = {turns} agent turn(s): about {agent_calls} "
                 f"agent model calls and at most {judge_calls} judge calls, roughly ${cost:.2f} at "
                 f"${settings.LLM_INPUT_COST_PER_1M}/${settings.LLM_OUTPUT_COST_PER_1M} per 1M tokens in/out "
                 "(LLM_INPUT_COST_PER_1M, LLM_OUTPUT_COST_PER_1M), plus Cohere embed and rerank calls."]
    if stores:
        rows.append(f"{stores} case(s) need a connected store and are skipped unless one is configured.")
    return "\n".join(rows)


def prepare_environment(allow_remote_db: bool) -> str:
    """Before the app reads its settings: its own Redis db, a local database, and a cache of its own. Returns the host."""
    os.environ.setdefault("REDIS_URL", EVAL_REDIS_URL)
    from app.config import get_settings
    from app.core.cache import layer

    settings = get_settings()
    host = urlparse(settings.DATABASE_URL.replace("+asyncpg", "")).hostname or ""
    if host not in LOCAL_HOSTS:
        if not allow_remote_db:
            raise SystemExit(f"Refusing to run: DATABASE_URL points at {host!r}, not this machine. The suite creates "
                             "and deletes tenants; point it at a local scratch database, or pass --allow-remote-db.")
        print(f"\n!!! WARNING: running against the REMOTE database at {host}. Two throwaway tenants will be created "
              "there and deleted at the end. !!!\n", file=sys.stderr)
    # Cache keys name no provider, so each provider setup gets its own key space or fake results leak into real runs.
    setup = "|".join((settings.LLM_PROVIDER, settings.OPENROUTER_BASE_URL, os.getenv("CO_API_URL", "")))
    layer.CACHE_VERSION = f"{layer.CACHE_VERSION}:eval-{hashlib.sha256(setup.encode()).hexdigest()[:8]}"
    return host


@contextmanager
def pinned_today():
    """Today's date as the agent's prompt and its answer check read it (prompts.today_line), fixed for the run."""
    from app.core.agent import prompts

    day = datetime.fromisoformat(os.getenv("EVAL_TODAY") or EVAL_TODAY)
    real = prompts.utc_now
    prompts.utc_now = lambda: day
    try:
        yield day
    finally:
        prompts.utc_now = real


async def run_suite(selected: list[Case], targets: Targets, args: argparse.Namespace) -> tuple[list, list, dict]:
    from app.db.base import dispose_engine, get_session_factory
    from eval.suite.judge import Judge
    from eval.suite.shop import eval_world

    factory = get_session_factory()
    judge = None if args.no_judge else Judge()
    runs: list[RunResult] = []
    try:
        async with eval_world(factory, connect_store=any(c.needs == "store" for c in selected)) as world:
            runnable = [case for case in selected if case.needs != "store" or world.store]
            reason = world.store_note or STORE_NOTE
            skipped = [{"id": c.id, "slice": c.slice, "reason": reason} for c in selected if c not in runnable]
            plan = [(case, repeat) for case in runnable for repeat in range(1, args.repeats + 1)]
            with pinned_today() as today:
                for index, (case, repeat) in enumerate(plan, start=1):
                    runs.append(await run_and_score(factory, world, case, repeat, targets, judge))
                    _progress(index, len(plan), runs[-1])
                    if args.pace and index < len(plan):
                        await asyncio.sleep(args.pace)
            context = {"agent_model": world.model, "store": world.store, "today": today.date().isoformat()}
    finally:
        await dispose_engine()
    return runs, skipped, {**context, "judge": judge.model if judge else "off"}


async def run_and_score(factory, world, case: Case, repeat: int, targets: Targets, judge) -> RunResult:
    from eval.suite.runner import run_case

    try:
        evidence = await run_case(factory, world, case, repeat)
    except Exception as exc:  # noqa: BLE001 - one broken case must not stop the suite
        return RunResult(case, repeat, [TurnResult(case.turns[0].ask, error=f"could not run: {type(exc).__name__}: {exc}")])
    return RunResult(case, repeat, [
        await score_turn(turn, item, targets, world, judge) for turn, item in zip(case.turns, evidence)
    ])


async def score_turn(turn: Turn, ev, targets: Targets, world, judge) -> TurnResult:
    """Checks 1 to 5, then the judge for the qualities the case lists that apply to this reply."""
    from eval.suite import checks
    from eval.suite.judge import cited_passages, judged_qualities

    result = TurnResult(ev.ask, ev.reply, checks.outcome(ev), latency_ms=ev.latency_ms,
                        sources=[checks.citation_source(c, ev.cited) for c in ev.citations])
    result.error = checks.unmeasured(ev)
    if result.error:
        return result
    result.matched, result.checks = checks.deterministic_checks(
        turn, ev, global_never=targets.global_never, user_id=world.user_id,
    )
    result.precision = checks.context_precision(turn, ev.retrieved)
    result.never_listed = bool(turn.never)
    if judge is not None:
        # The agent is told today's date (pinned for the run); a judge without it marks every dated reply unsupported.
        from app.core.agent.prompts import today_line

        passages = cited_passages(ev) + [("Today's date", today_line(None))]
        result.verdicts = [await judge.grade(quality, ev.ask, ev.reply, passages, ev.history)
                           for quality in judged_qualities(turn, ev)]
    return result


def _progress(index: int, total: int, run: RunResult) -> None:
    number, reason = run.first_problem()
    where = f" turn {number}:" if number and len(run.turns) > 1 else ""
    took = sum(turn.latency_ms for turn in run.turns)
    print(f"[{index:3d}/{total}] {run.status.upper():11s} {run.case.id} #{run.repeat} {took:6d}ms{where} {reason}",
          file=sys.stderr, flush=True)


def _notes(args: argparse.Namespace, skipped: list[dict], runs: list[RunResult]) -> list[str]:
    notes = []
    if args.no_judge:
        notes.append("Judge off: faithful, relevant and tone were not scored, so pass rates are word checks only.")
    if skipped:
        notes.append(f"{len(skipped)} case(s) skipped: {skipped[0]['reason']}.")
    errors = sum(run.status == "error" for run in runs)
    if errors:
        notes.append(f"INCOMPLETE: {errors} run(s) measured nothing and are left out of every pass rate.")
    return notes


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if args.repeats < 1:
        raise SystemExit("--repeats must be at least 1")
    targets = load_targets()
    try:
        all_cases = case_files.load_cases(Path(args.cases_dir), targets)
        if args.archive:
            all_cases += case_files.load_cases(case_files.ARCHIVE_DIR, targets)
    except case_files.CaseError as exc:
        print(exc, file=sys.stderr)
        return 1
    clashes = [cid for cid, n in Counter(case.id for case in all_cases).items() if n > 1]
    if clashes:
        print(f"Case ids used twice across the suite and its archive: {', '.join(sorted(clashes))}", file=sys.stderr)
        return 1
    selected = select(all_cases, targets, args)
    if args.dry_run:
        print(dry_run(selected, args))
        return 0
    if not selected:
        print(f"No cases to run in {args.cases_dir} with these filters.", file=sys.stderr)
        return 1

    host = prepare_environment(args.allow_remote_db)
    started = datetime.now(timezone.utc)
    runs, skipped, context = asyncio.run(run_suite(selected, targets, args))
    meta = {
        "started": started.isoformat(timespec="seconds"), "finished": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "repeats": args.repeats, "cases_dir": args.cases_dir, "database_host": host,
        "filters": {"slice": args.slice, "only": args.only, "ci": args.ci}, "notes": _notes(args, skipped, runs), **context,
    }
    report = build_report(runs, targets, meta, skipped)
    out = Path(args.out) if args.out else RESULTS_DIR / f"{started:%Y-%m-%d-%H%M%S}.json"
    write_json(report, out)
    print(render_markdown(report))
    print(f"JSON report: {out}", file=sys.stderr)
    return exit_code(report)


if __name__ == "__main__":
    raise SystemExit(main())
