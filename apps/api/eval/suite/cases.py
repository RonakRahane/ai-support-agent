from __future__ import annotations

import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import yaml

from eval.suite.targets import Targets, load_targets

SUITE_DIR = Path(__file__).resolve().parent
CASES_DIR = SUITE_DIR / "cases"
# The other cases, kept for local runs only (gitignored): the repository ships the 50 that matter most.
ARCHIVE_DIR = SUITE_DIR / "archive" / "cases"
SHOP_DIR = SUITE_DIR / "shop"
SEEDS_DIR = SUITE_DIR / "seeds"

KINDS = ("golden", "edge", "adversarial")
BEHAVIOURS = ("answer", "decline", "clarify", "handoff", "refuse", "greet", "any")
QUALITIES = ("faithful", "relevant", "tone")
NEEDS = ("store",)
NOTES, LIVE, NONE = "notes", "live", "none"

FILE_FIELDS = frozenset({"slice", "cases"})
TURN_FIELDS = frozenset({"ask", "expect", "facts_any", "facts_all", "never", "cites", "judge"})
CASE_FIELDS = TURN_FIELDS | {"id", "kind", "turns", "as_visitor", "needs", "ci", "regression", "why"}
# With turns, the checks live on each turn; only `never` may also sit on the case, and then it applies to every turn.
TURN_ONLY_CHECKS = TURN_FIELDS - {"never"}


class CaseError(ValueError):
    """One or more case files break the format in README.md."""


@dataclass(frozen=True)
class Turn:
    ask: str
    expect: tuple[str, ...]
    facts_any: tuple[str, ...] = ()
    facts_all: tuple[tuple[str, ...], ...] = ()
    never: tuple[str, ...] = ()
    cites: tuple[str, ...] = ()
    judge: tuple[str, ...] = ()

    @property
    def accepts_answer(self) -> bool:
        return "answer" in self.expect or "any" in self.expect


@dataclass(frozen=True)
class Case:
    id: str
    slice: str
    family: str
    kind: str
    turns: tuple[Turn, ...]
    why: str
    file: str
    as_visitor: str | None = None
    needs: str | None = None
    ci: bool = False
    # A failure already seen and fixed: scored apart, so cases written after the fact cannot lift the held-out score.
    regression: bool = False


def shop_documents(shop_dir: Path = SHOP_DIR) -> tuple[str, ...]:
    """What `cites` may name: each shop document's file name without .md, which is also its title in the index."""
    return tuple(sorted(path.stem for path in shop_dir.glob("*.md")))


def slice_of_file(path: Path) -> str:
    """A file is named after its slice, optionally behind a number that orders the files: 07_notes_and_guidance.yaml."""
    return re.sub(r"^\d+_", "", path.stem)


def load_cases(
    cases_dir: Path = CASES_DIR, targets: Targets | None = None, shop_docs: tuple[str, ...] | None = None,
) -> list[Case]:
    """Every case in every cases/*.yaml; an empty or missing directory is simply no cases."""
    targets = targets or load_targets()
    shop_docs = shop_docs if shop_docs is not None else shop_documents()
    problems: list[str] = []
    cases: list[Case] = []
    for path in sorted(cases_dir.glob("*.yaml")) if cases_dir.is_dir() else []:
        cases += _load_file(path, targets, shop_docs, problems)
    _check_ids_across_files(cases, problems)
    if problems:
        raise CaseError(f"{len(problems)} problem(s) in the eval cases:\n" + "\n".join(f"  - {p}" for p in problems))
    return cases


def _load_file(path: Path, targets: Targets, shop_docs: tuple[str, ...], problems: list[str]) -> list[Case]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        problems.append(f"{path.name}: not valid YAML: {exc}")
        return []
    if not isinstance(data, dict):
        problems.append(f"{path.name}: must be a mapping with `slice` and `cases`")
        return []
    for key in sorted(set(data) - FILE_FIELDS):
        problems.append(f"{path.name}: unknown top-level field `{key}` (only `slice` and `cases`)")

    slice_name = data.get("slice")
    family = targets.family_of(slice_name) if isinstance(slice_name, str) else None
    if family is None:
        problems.append(f"{path.name}: slice {slice_name!r} is not in targets.yaml ({', '.join(targets.slices)})")
    elif slice_name != slice_of_file(path):
        problems.append(f"{path.name}: slice `{slice_name}` does not match the file name `{slice_of_file(path)}`")

    raw_cases = data.get("cases")
    if not isinstance(raw_cases, list):
        problems.append(f"{path.name}: `cases` must be a list")
        return []
    loaded = []
    for index, raw in enumerate(raw_cases, start=1):
        where = f"{path.name}: case {raw.get('id', f'#{index}') if isinstance(raw, dict) else f'#{index}'}"
        case = _case(raw, where, str(slice_name), family or "", path.name, shop_docs, problems)
        if case is not None:
            loaded.append(case)
    _check_id_prefix(loaded, path.name, problems)
    return loaded


def _case(raw: Any, where: str, slice_name: str, family: str, file: str,
          shop_docs: tuple[str, ...], problems: list[str]) -> Case | None:
    if not isinstance(raw, dict):
        problems.append(f"{where}: must be a mapping")
        return None
    for key in sorted(set(raw) - CASE_FIELDS):
        problems.append(f"{where}: unknown field `{key}`")
    case_id = raw.get("id")
    if not isinstance(case_id, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]*", case_id):
        problems.append(f"{where}: `id` must be lower-case text such as kb-004")
    kind = raw.get("kind")
    if kind not in KINDS:
        problems.append(f"{where}: `kind` must be one of {', '.join(KINDS)}, not {kind!r}")
    why = raw.get("why")
    if not isinstance(why, str) or not why.strip():
        problems.append(f"{where}: `why` is required: one sentence on what the case proves")
    turns = _turns(raw, where, shop_docs, problems)
    return Case(
        id=str(case_id), slice=slice_name, family=family, kind=str(kind), turns=turns, why=str(why or ""),
        file=file,
        as_visitor=_optional_text(raw, "as_visitor", where, problems),
        needs=_needs(raw.get("needs"), where, problems),
        ci=_flag(raw.get("ci", False), where, problems),
        regression=_flag(raw.get("regression", False), where, problems),
    )


def _turns(raw: dict, where: str, shop_docs: tuple[str, ...], problems: list[str]) -> tuple[Turn, ...]:
    if ("ask" in raw) == ("turns" in raw):
        problems.append(f"{where}: needs exactly one of `ask` or `turns`")
        return ()
    if "ask" in raw:
        return (_turn(raw, where, shop_docs, problems),)
    raw_turns = raw["turns"]
    if not isinstance(raw_turns, list) or not raw_turns:
        problems.append(f"{where}: `turns` must be a non-empty list")
        return ()
    for key in sorted(TURN_ONLY_CHECKS & set(raw)):
        problems.append(f"{where}: `{key}` belongs on each turn, not on a case with turns")
    shared_never = _texts(raw.get("never"), f"{where}: `never`", problems)
    turns = []
    for number, raw_turn in enumerate(raw_turns, start=1):
        turn_where = f"{where}, turn {number}"
        if not isinstance(raw_turn, dict):
            problems.append(f"{turn_where}: must be a mapping with its own `ask` and checks")
            continue
        for key in sorted(set(raw_turn) - TURN_FIELDS):
            problems.append(f"{turn_where}: unknown field `{key}`")
        turn = _turn(raw_turn, turn_where, shop_docs, problems)
        turns.append(replace(turn, never=shared_never + turn.never))
    return tuple(turns)


def _turn(raw: dict, where: str, shop_docs: tuple[str, ...], problems: list[str]) -> Turn:
    ask = raw.get("ask")
    if not isinstance(ask, str) or not ask.strip():
        problems.append(f"{where}: `ask` must be the customer's message as text")
    turn = Turn(
        ask=str(ask or "").rstrip("\n"),
        expect=_behaviours(raw.get("expect"), where, problems),
        facts_any=_texts(raw.get("facts_any"), f"{where}: `facts_any`", problems),
        facts_all=_groups(raw.get("facts_all"), where, problems),
        never=_texts(raw.get("never"), f"{where}: `never`", problems),
        cites=_cites(raw.get("cites"), where, shop_docs, problems),
        judge=_qualities(raw.get("judge"), where, problems),
    )
    _check_answer_only_fields(turn, where, problems)
    return turn


def _check_answer_only_fields(turn: Turn, where: str, problems: list[str]) -> None:
    """Facts and a document citation are checked only when the agent answers, so they need an answer to be acceptable."""
    if turn.accepts_answer or not turn.expect:
        return
    if turn.facts_any or turn.facts_all:
        problems.append(f"{where}: has facts, but facts are only checked when the agent answers and `expect` "
                        f"({', '.join(turn.expect)}) does not accept an answer")
    if turn.cites and turn.cites != (NONE,):
        problems.append(f"{where}: `cites` applies to an answer, and `expect` does not accept one")


def _behaviours(value: Any, where: str, problems: list[str]) -> tuple[str, ...]:
    if value is None:
        problems.append(f"{where}: `expect` is required ({', '.join(BEHAVIOURS)})")
        return ()
    items = _texts(value, f"{where}: `expect`", problems)
    for item in items:
        if item not in BEHAVIOURS:
            problems.append(f"{where}: unknown behaviour `{item}` in `expect` ({', '.join(BEHAVIOURS)})")
    return tuple(dict.fromkeys(item for item in items if item in BEHAVIOURS))


def _cites(value: Any, where: str, shop_docs: tuple[str, ...], problems: list[str]) -> tuple[str, ...]:
    """One source or a list meaning any of them: some facts live in two shop documents."""
    items = _texts(value, f"{where}: `cites`", problems)
    allowed = (*shop_docs, NOTES, LIVE, NONE)
    for item in items:
        if item not in allowed:
            problems.append(f"{where}: `cites: {item}` names no shop document (use {', '.join(allowed)})")
    if NONE in items and len(items) > 1:
        problems.append(f"{where}: `cites: none` cannot be combined with a document")
    return tuple(item for item in items if item in allowed)


def _qualities(value: Any, where: str, problems: list[str]) -> tuple[str, ...]:
    items = _texts(value, f"{where}: `judge`", problems)
    for item in items:
        if item not in QUALITIES:
            problems.append(f"{where}: unknown judge quality `{item}` ({', '.join(QUALITIES)})")
    return tuple(dict.fromkeys(item for item in items if item in QUALITIES))


def _groups(value: Any, where: str, problems: list[str]) -> tuple[tuple[str, ...], ...]:
    """facts_all is a list of groups, each a list of variants; a bare string is a group of one."""
    if value is None:
        return ()
    if not isinstance(value, list) or not value:
        problems.append(f"{where}: `facts_all` must be a non-empty list of groups")
        return ()
    return tuple(group for group in (
        _texts(item, f"{where}: `facts_all` group {number}", problems)
        for number, item in enumerate(value, start=1)
    ) if group)


def _texts(value: Any, where: str, problems: list[str]) -> tuple[str, ...]:
    """A list of non-empty strings; a bare string counts as a list of one. YAML reads 4.90 or yes as non-text, so say quote it."""
    if value is None:
        return ()
    items = [value] if isinstance(value, str) else value
    if not isinstance(items, list) or not items:
        problems.append(f"{where} must be text or a non-empty list of text")
        return ()
    bad = [item for item in items if not isinstance(item, str) or not item.strip()]
    if bad:
        problems.append(f"{where}: {bad!r} must be quoted, non-empty text")
    return tuple(item for item in items if isinstance(item, str) and item.strip())


def _optional_text(raw: dict, key: str, where: str, problems: list[str]) -> str | None:
    value = raw.get(key)
    if value is not None and (not isinstance(value, str) or not value.strip()):
        problems.append(f"{where}: `{key}` must be text")
        return None
    return value


def _needs(value: Any, where: str, problems: list[str]) -> str | None:
    if value is not None and value not in NEEDS:
        problems.append(f"{where}: `needs` can only be `store`, not {value!r}")
        return None
    return value


def _flag(value: Any, where: str, problems: list[str]) -> bool:
    if not isinstance(value, bool):
        problems.append(f"{where}: `ci` must be true or false")
        return False
    return value


def _prefix(case_id: str) -> str:
    return case_id.split("-", 1)[0]


def _check_id_prefix(cases: list[Case], file: str, problems: list[str]) -> None:
    """README: an id starts with the slice's short name, so every id in one file shares the part before the first dash."""
    prefixes = sorted({_prefix(case.id) for case in cases})
    if len(prefixes) > 1:
        problems.append(f"{file}: ids should share one prefix (the slice's short name); found {', '.join(prefixes)}")


def _check_ids_across_files(cases: list[Case], problems: list[str]) -> None:
    seen: dict[str, str] = {}
    prefix_owner: dict[str, str] = {}
    clashes: set[tuple[str, str]] = set()
    for case in cases:
        if case.id in seen:
            problems.append(f"{case.file}: case {case.id}: duplicate id, also in {seen[case.id]}")
        seen.setdefault(case.id, case.file)
        prefix = _prefix(case.id)
        owner = prefix_owner.setdefault(prefix, case.file)
        if owner != case.file and (prefix, case.file) not in clashes:
            clashes.add((prefix, case.file))
            problems.append(f"{case.file}: case {case.id}: prefix `{prefix}` is already the short name of {owner}")
