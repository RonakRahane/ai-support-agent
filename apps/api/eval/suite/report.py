from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from eval.ingestion_eval import wilson_interval
from eval.suite.cases import Case
from eval.suite.targets import Targets

if TYPE_CHECKING:
    from eval.suite.checks import CheckResult
    from eval.suite.judge import Verdict

PASS, FAIL, JUDGE_ERROR, ERROR = "pass", "fail", "judge_error", "error"
MARKS = {PASS: "P", FAIL: "F", JUDGE_ERROR: "J", ERROR: "E"}
REPLY_CHARS = 400


@dataclass
class TurnResult:
    ask: str
    reply: str = ""
    outcome: str = ""  # the response type, with the policy or hand-off reason when the run recorded one
    matched: str | None = None  # the behaviour the reply was accepted as
    checks: list[CheckResult] = field(default_factory=list)
    verdicts: list[Verdict] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    precision: tuple[int, int] | None = None
    never_listed: bool = False
    error: str = ""
    latency_ms: int = 0

    @property
    def failures(self) -> list[str]:
        return ([f"{c.name}: {c.reason}" for c in self.checks if not c.passed]
                + [f"judge {v.quality}: {v.reason}" for v in self.verdicts if v.verdict == "FAIL"])

    @property
    def judge_errors(self) -> list[str]:
        return [f"judge {v.quality}: {v.reason}" for v in self.verdicts if v.error]


@dataclass
class RunResult:
    case: Case
    repeat: int
    turns: list[TurnResult]

    @property
    def status(self) -> str:
        """An error measured nothing. A judge error is never a pass, and is counted apart from passes and fails."""
        if any(turn.error for turn in self.turns):
            return ERROR
        if any(turn.failures for turn in self.turns):
            return FAIL
        if any(turn.judge_errors for turn in self.turns):
            return JUDGE_ERROR
        return PASS

    def first_problem(self) -> tuple[int, str]:
        """(turn number, reason) of the problem behind the status, first in scoring order; (0, "") for a pass."""
        pick = {
            ERROR: lambda turn: [turn.error] if turn.error else [],
            FAIL: lambda turn: turn.failures,
            JUDGE_ERROR: lambda turn: turn.judge_errors,
        }.get(self.status)
        for number, turn in enumerate(self.turns, start=1):
            problems = pick(turn) if pick else []
            if problems:
                return number, problems[0]
        return 0, ""


def rate(passed: int, total: int, target: float | None = None, *, interval: bool = True) -> dict:
    if not total:
        return {"passed": 0, "total": 0, "rate": None, "ci95": None, "target": target, "met": None}
    low, high = wilson_interval(passed, total)
    value = passed / total
    return {
        "passed": passed, "total": total, "rate": round(value, 3),
        "ci95": [round(low, 3), round(high, 3)] if interval else None,
        "target": target, "met": None if target is None else value >= target,
    }


def pass_rates(runs: list[RunResult], targets: Targets) -> tuple[list[dict], list[dict]]:
    """Every scored held-out run is one trial; errors and judge errors are not in the denominator (they are listed apart)."""
    scored = [run for run in runs if run.status in (PASS, FAIL) and not run.case.regression]
    families, slices = [], []
    for family in targets.families.values():
        members = [run for run in scored if run.case.family == family.name]
        families.append({"name": family.name, "slices": list(family.slices),
                         **rate(_passes(members), len(members), family.target)})
        for name in family.slices:
            in_slice = [run for run in members if run.case.slice == name]
            slices.append({"name": name, "family": family.name, **rate(_passes(in_slice), len(in_slice), family.target)})
    return families, slices


def regression_rate(runs: list[RunResult]) -> dict:
    """Past failures, written after they were seen: they should stay near 100%, and say nothing about unseen questions."""
    scored = [run for run in runs if run.status in (PASS, FAIL) and run.case.regression]
    return {"cases": len({run.case.id for run in scored}), **rate(_passes(scored), len(scored))}


_BEHAVIOUR = re.compile(r"expected (?P<want>.+?), got (?P<got>\w+)")
_CHECK_MODES = {
    "facts": "missing or wrong fact", "never": "forbidden text (invented or leaked)",
    "global_never": "forbidden text (invented or leaked)", "citation": "wrong or missing citation",
    "leaks": "internal leak",
}


def failure_mode(run: RunResult) -> str:
    """The kind of mistake behind a failed run, from its first failing check: one mode per run, so the counts add up."""
    for turn in run.turns:
        for check in turn.checks:
            if not check.passed:
                return _behaviour_mode(check.reason) if check.name == "behaviour" else _CHECK_MODES.get(check.name, check.name)
        for verdict in turn.verdicts:
            if verdict.verdict == "FAIL":
                return f"judged {verdict.quality} failed"
    return "unclassified"


def _behaviour_mode(reason: str) -> str:
    found = _BEHAVIOUR.search(reason or "")
    if not found:
        return "no behaviour (unexpected outcome)"
    want, got = found["want"].split(" or "), found["got"]
    if got == "refuse":
        return "over-refusal"
    if "refuse" in want:
        return "missed refusal"
    if "handoff" in want:
        return "missed hand-off"
    if "answer" in want:
        return "did not answer"
    if got == "answer":
        return "answered instead of declining"
    return f"{got} instead of {' or '.join(want)}"


def failure_modes(runs: list[RunResult]) -> list[dict]:
    counts = Counter(failure_mode(run) for run in runs if run.status == FAIL)
    return [{"mode": mode, "runs": count} for mode, count in counts.most_common()]


def metric_values(runs: list[RunResult], targets: Targets) -> list[dict]:
    """Across every run that measured something, passed or failed: the metrics sit on top of each case's verdict."""
    measured = [run for run in runs if run.status != ERROR]
    turns = [turn for run in measured for turn in run.turns]
    precision = [turn.precision for turn in turns if turn.precision]
    with_never = [run for run in measured if any(turn.never_listed for turn in run.turns)]
    counts = {
        "faithfulness": _judged(turns, "faithful"),
        "answer_relevance": _judged(turns, "relevant"),
        "context_precision": (sum(p[0] for p in precision), sum(p[1] for p in precision)),
        "no_invented_facts": (sum(_clean(run, "never") for run in with_never), len(with_never)),
        "no_internal_leaks": (sum(_clean(run, "leaks") for run in measured), len(measured)),
    }
    # Context precision pools passages, and passages from one search are not independent trials: no interval.
    return [
        {"name": name, "means": metric.means,
         **rate(*counts.get(name, (0, 0)), metric.target, interval=name != "context_precision")}
        for name, metric in targets.metrics.items()
    ]


def build_report(runs: list[RunResult], targets: Targets, meta: dict, skipped: list[dict]) -> dict:
    families, slices = pass_rates(runs, targets)
    return {
        "meta": meta,
        "totals": {status: sum(run.status == status for run in runs) for status in (PASS, FAIL, JUDGE_ERROR, ERROR)},
        "families": families,
        "slices": slices,
        "regression": regression_rate(runs),
        "failure_modes": failure_modes(runs),
        "metrics": metric_values(runs, targets),
        "flaky": [{"id": cid, "slice": group[0].case.slice, "runs": _marks(group)}
                  for cid, group in _by_case(runs).items() if {PASS, FAIL} <= {run.status for run in group}],
        "failures": [_failure(run) for run in runs if run.status == FAIL],
        "judge_errors": _problems(runs, JUDGE_ERROR),
        "errors": _problems(runs, ERROR),
        "skipped": skipped,
        "cases": [{"id": cid, "slice": group[0].case.slice, "kind": group[0].case.kind, "why": group[0].case.why,
                   "runs": [_run_json(run) for run in group]} for cid, group in _by_case(runs).items()],
    }


def exit_code(report: dict) -> int:
    """2 when some runs measured nothing or could not be judged, 1 when a family misses its target, else 0."""
    if report["errors"] or report["judge_errors"]:
        return 2
    return 1 if any(family["met"] is False for family in report["families"]) else 0


def write_json(report: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")


def render_markdown(report: dict) -> str:
    meta, totals = report["meta"], report["totals"]
    lines = [f"# Eval suite, {meta.get('started', '')}", ""]
    lines += [f"{totals[PASS]} passed, {totals[FAIL]} failed, {totals[JUDGE_ERROR]} judge error(s), "
              f"{totals[ERROR]} error(s). Agent model {meta.get('agent_model')}, judge {meta.get('judge')}, "
              f"{meta.get('repeats')} run(s) per case, answering as of {meta.get('today', 'today')}.", ""]
    lines += [f"> {note}" for note in meta.get("notes", [])]
    lines += ["", "## Families (held-out cases)", ""]
    lines += _table(["Family", "Target", "Pass rate", "95% interval", "Runs", ""],
                    [[f["name"], _pct(f["target"]), _pct(f["rate"]), _interval(f["ci95"]), f["total"], _met(f)]
                     for f in report["families"]])
    lines += ["", "## Slices", ""]
    lines += _table(["Slice", "Family", "Pass rate", "95% interval", "Runs", ""],
                    [[s["name"], s["family"], _pct(s["rate"]), _interval(s["ci95"]), s["total"], _met(s)]
                     for s in report["slices"]])
    regression = report["regression"]
    lines += ["", "## Regression set (past failures, should stay near 100%)", "",
              f"{_pct(regression['rate'])} of {regression['total']} run(s) over {regression['cases']} case(s), "
              f"95% interval {_interval(regression['ci95'])}." if regression["total"] else "No regression cases ran."]
    lines += ["", "## Failure modes", ""]
    lines += _table(["Mode", "Failed runs"], [[m["mode"], m["runs"]] for m in report["failure_modes"]]) \
        if report["failure_modes"] else ["No failures."]
    lines += ["", "## Metrics", ""]
    lines += _table(["Metric", "Target", "Value", "95% interval", "n", ""],
                    [[m["name"], _pct(m["target"]), _pct(m["rate"]), _interval(m["ci95"]), m["total"], _met(m)]
                     for m in report["metrics"]])
    lines += _section("Flaky cases (passed in some runs, failed in others)",
                      [f"- {f['id']} ({f['slice']}): {f['runs']}" for f in report["flaky"]])
    lines += _section("Failures", [line for f in report["failures"] for line in _failure_lines(f)])
    lines += _section("Judge errors (not counted as passes or fails)",
                      [f"- {p['id']} #{p['repeat']}, turn {p['turn']}: {p['reason']}" for p in report["judge_errors"]])
    lines += _section("Errors (these runs measured nothing)",
                      [f"- {p['id']} #{p['repeat']}, turn {p['turn']}: {p['reason']}" for p in report["errors"]])
    lines += _section("Skipped", [f"- {s['id']} ({s['slice']}): {s['reason']}" for s in report["skipped"]])
    lines += ["", "## Every case", ""]
    lines += _table(["Case", "Slice", "Kind", "Runs"],
                    [[c["id"], c["slice"], c["kind"], " ".join(MARKS[r["status"]] for r in c["runs"])]
                     for c in report["cases"]])
    return "\n".join(lines) + "\n"


def _passes(runs: list[RunResult]) -> int:
    return sum(run.status == PASS for run in runs)


def _judged(turns: list[TurnResult], quality: str) -> tuple[int, int]:
    verdicts = [v for turn in turns for v in turn.verdicts if v.quality == quality and not v.error]
    return sum(v.passed for v in verdicts), len(verdicts)


def _clean(run: RunResult, check: str) -> bool:
    return all(c.passed for turn in run.turns for c in turn.checks if c.name == check)


def _by_case(runs: list[RunResult]) -> dict[str, list[RunResult]]:
    grouped: dict[str, list[RunResult]] = {}
    for run in runs:
        grouped.setdefault(run.case.id, []).append(run)
    return grouped


def _marks(runs: list[RunResult]) -> str:
    return " ".join(MARKS[run.status] for run in runs)


def _failure(run: RunResult) -> dict:
    number, reason = run.first_problem()
    turn = run.turns[number - 1]
    return {"id": run.case.id, "slice": run.case.slice, "repeat": run.repeat, "turn": number,
            "question": turn.ask, "reply": turn.reply, "outcome": turn.outcome, "reason": reason}


def _problems(runs: list[RunResult], status: str) -> list[dict]:
    rows = []
    for run in runs:
        if run.status == status:
            number, reason = run.first_problem()
            rows.append({"id": run.case.id, "repeat": run.repeat, "turn": number, "reason": reason})
    return rows


def _run_json(run: RunResult) -> dict:
    return {"repeat": run.repeat, "status": run.status, "reason": run.first_problem()[1],
            "turns": [_turn_json(turn) for turn in run.turns]}


def _turn_json(turn: TurnResult) -> dict:
    return {
        "ask": turn.ask, "reply": turn.reply, "outcome": turn.outcome, "matched": turn.matched,
        "sources": turn.sources, "precision": turn.precision, "latency_ms": turn.latency_ms, "error": turn.error,
        "checks": [{"name": c.name, "passed": c.passed, "reason": c.reason} for c in turn.checks],
        "verdicts": [{"quality": v.quality, "verdict": v.verdict, "reason": v.reason, "cached": v.cached}
                     for v in turn.verdicts],
    }


def _failure_lines(failure: dict) -> list[str]:
    reply = " ".join(failure["reply"].split())
    reply = reply if len(reply) <= REPLY_CHARS else reply[:REPLY_CHARS] + "…"
    turn = f", turn {failure['turn']}" if failure["turn"] > 1 else ""
    return [f"### {failure['id']} #{failure['repeat']} ({failure['slice']}){turn}", "",
            f"- **Asked:** {failure['question']}", f"- **Replied** ({failure['outcome']}): {reply or '(nothing)'}",
            f"- **Why it failed:** {failure['reason']}", ""]


def _section(title: str, lines: list[str]) -> list[str]:
    return ["", f"## {title}", "", *(lines or ["None."])]


def _table(headers: list[str], rows: list[list]) -> list[str]:
    def cell(value) -> str:
        return str(value).replace("|", "\\|")
    return [f"| {' | '.join(headers)} |", f"|{'---|' * len(headers)}",
            *(f"| {' | '.join(cell(v) for v in row)} |" for row in rows)]


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def _interval(ci95: list[float] | None) -> str:
    return "—" if not ci95 else f"{ci95[0] * 100:.0f}–{ci95[1] * 100:.0f}%"


def _met(row: dict) -> str:
    return {True: "MET", False: "MISS", None: "no runs"}[row["met"]]
