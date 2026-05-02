from __future__ import annotations

from collections import Counter
from typing import Any

from app.core.improvement.replay import (
    ANSWERED,
    CLARIFIED,
    ERROR,
    HANDED_OFF,
    OTHER,
    TARGET,
    Case,
    Staged,
)
from app.core.improvement.suggestions import KIND_ANSWER, excerpt

_OUTCOME_WORDS = {
    HANDED_OFF: "handed off",
    CLARIFIED: "asked the customer to clarify",
    OTHER: "neither answered nor handed off",
    ERROR: "could not be replayed",
}


def outcome_of(state: dict) -> tuple[str, str | None]:
    response = state.get("response_type") or ""
    if response == "answer":
        if state.get("citations"):
            return ANSWERED, None
        return OTHER, "It answered without citing a source."
    if response in ("escalate", "budget_exceeded"):
        return HANDED_OFF, None
    if response == "clarify":
        return CLARIFIED, None
    if response == "quota_exceeded":
        return ERROR, "The account ran out of credits, or the agent reached its daily limit, during the test."
    if response == "blocked":
        return OTHER, "A guardrail refused the question."
    return OTHER, None


def cites(citations: list | None, staged: Staged | None) -> bool:
    if staged is None or not staged.chunk_id:
        return False
    for citation in citations or []:
        if not isinstance(citation, dict):
            continue
        if str(citation.get("chunk_id") or "") == staged.chunk_id:
            return True
        if staged.pair_id and str(citation.get("qa_pair_id") or "") == staged.pair_id:
            return True
    return False


def found(tool_calls: list | None, staged: Staged | None) -> bool:
    if staged is None or not staged.chunk_id:
        return False
    for call in tool_calls or []:
        result = call.get("result") if isinstance(call, dict) else None
        chunks = result.get("chunks") if isinstance(result, dict) else None
        for chunk in chunks or []:
            if isinstance(chunk, dict) and str(chunk.get("chunk_id") or "") == staged.chunk_id:
                return True
    return False


def case_result(case: Case, state: dict, *, kind: str, staged: Staged | None, run_id: str | None,
                credits: int) -> dict:
    after, note = outcome_of(state)
    result: dict[str, Any] = {
        "question": case.question,
        "before": "failed" if case.role == TARGET else ANSWERED,
        "after": after,
        "run_id": run_id,
        "charged": credits > 0,
        "credits": credits,
    }
    if case.role == TARGET:
        result["verified"] = after == ANSWERED and state.get("verification_passed") is True
        result["cites_candidate"] = kind == KIND_ANSWER and cites(state.get("citations"), staged)
        result["answer_excerpt"] = excerpt(state.get("answer"))
        if kind == KIND_ANSWER:
            result["candidate_found"] = found(state.get("tool_calls"), staged)
        else:
            included = {str(entry) for entry in state.get("memory_ids_included") or []}
            result["candidate_in_prompt"] = bool(staged and staged.memory_id in included)
    if note:
        result["note"] = note
    return result


def error_result(case: Case, message: str) -> dict:
    result: dict[str, Any] = {
        "question": case.question,
        "before": "failed" if case.role == TARGET else ANSWERED,
        "after": ERROR,
        "run_id": None,
        "charged": False,
        "error": message,
    }
    if case.role == TARGET:
        result.update({"verified": False, "cites_candidate": False, "answer_excerpt": ""})
    return result


def target_fixed(kind: str, result: dict) -> bool:
    if result.get("after") != ANSWERED or result.get("verified") is not True:
        return False
    if kind == KIND_ANSWER:
        return result.get("cites_candidate") is True
    return result.get("candidate_in_prompt") is True


def _plural(count: int, one: str, many: str) -> str:
    return one if count == 1 else many


def judge(kind: str, targets: list[dict], guards: list[dict]) -> tuple[bool, str]:
    uses = "with this answer" if kind == KIND_ANSWER else "with this rule"
    if not targets:
        return False, "There was no past question from this group to replay."

    compared = [g for g in guards if not g.get("unrelated")]
    left_out = len(guards) - len(compared)
    lost = [g for g in compared if g.get("before") == ANSWERED and g.get("after") != ANSWERED]
    worse = [g for g in lost if g.get("after") != ERROR and not g.get("control_error")]
    if worse:
        first = worse[0]
        return False, (
            f"{len(worse)} of {len(compared)} other {_plural(len(compared), 'question', 'questions')} "
            f"the agent answered before {_plural(len(worse), 'is', 'are')} no longer answered with this fix — "
            f"“{first['question']}” was {_OUTCOME_WORDS.get(first.get('after'), first.get('after'))}."
        )
    if lost:
        return False, (
            f"{len(lost)} of {len(compared)} other {_plural(len(compared), 'answer', 'answers')} could "
            "not be re-checked, so the test cannot say they are unchanged. Run it again."
        )

    fixed = [t for t in targets if target_fixed(kind, t)]
    if not fixed:
        if all(t.get("after") == ERROR for t in targets):
            return False, "None of the past questions could be replayed. Run the test again."
        tally: Counter = Counter()
        for target in targets:
            if target.get("after") == ANSWERED:
                tally["answered without citing it" if kind == KIND_ANSWER
                      else "answered without the rule in its instructions"] += 1
            else:
                tally[_OUTCOME_WORDS.get(target.get("after"), str(target.get("after")))] += 1
        breakdown = ", ".join(f"{count} {words}" for words, count in tally.most_common())
        return False, (
            f"None of the {len(targets)} past {_plural(len(targets), 'question', 'questions')} "
            f"was answered {uses} ({breakdown})."
        )

    unchanged = (
        f"{len(compared)} of {len(compared)} other {_plural(len(compared), 'answer', 'answers')} unchanged."
        if compared else "There were no other answered questions to compare against."
    )
    if left_out:
        unchanged += (
            f" {left_out} other {_plural(left_out, 'question', 'questions')} the agent no longer "
            f"answers without this fix either {_plural(left_out, 'was', 'were')} left out."
        )
    return True, (
        f"{len(fixed)} of {len(targets)} past {_plural(len(targets), 'question', 'questions')} "
        f"now answered {uses}; {unchanged}"
    )
