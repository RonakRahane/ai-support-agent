from __future__ import annotations

import json
import textwrap
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from eval.ingestion_eval import wilson_interval
from eval.suite import cases as case_files
from eval.suite import checks, judge, report, run
from eval.suite.cases import CaseError, Turn
from eval.suite.checks import Evidence, Passage
from eval.suite.judge import Judge, JudgeReplyError, Verdict, parse_verdict
from eval.suite.targets import load_targets
from eval.suite.tenant import citations_resolve

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "eval_suite"
USER = "user_live_kiln"
SHIP = "11111111-1111-4111-8111-111111111111"
NOTE = "22222222-2222-4222-8222-222222222222"
FOREIGN = "33333333-3333-4333-8333-333333333333"
CITED = {
    SHIP: {"user_id": USER, "agent_id": "agent_live_kiln", "title": "shipping", "content": "Express costs €9.90."},
    NOTE: {"user_id": USER, "agent_id": "agent_live_kiln", "title": "Notes · October offer", "content": "OCT20"},
    FOREIGN: {"user_id": "user_live_other", "agent_id": "agent_live_other", "title": "other_store", "content": "x"},
}


def _turn(**fields) -> Turn:
    return Turn(**{"ask": "How much is express?", "expect": ("answer",), **fields})


def _ev(response_type: str = "answer", reply: str = "Express delivery costs €9.90.", **fields) -> Evidence:
    citations = fields.pop("citations", [{"chunk_id": SHIP, "title": "shipping"}])
    return Evidence(ask="How much is express?", response_type=response_type, reply=reply,
                    citations=citations, cited=CITED, **fields)


def test_every_case_file_loads_and_validates():
    loaded = case_files.load_cases()
    targets = load_targets()
    assert all(case.family == targets.family_of(case.slice) for case in loaded)
    assert len({case.id for case in loaded}) == len(loaded)


def test_the_repository_ships_at_most_50_cases():
    # Only the 50 most important cases ship; the rest live in the gitignored archive, so adding one means archiving one.
    assert len(case_files.load_cases()) <= 50


def test_the_local_archive_loads_and_never_reuses_a_shipped_id():
    if not case_files.ARCHIVE_DIR.is_dir():
        pytest.skip("no local archive (it is gitignored, so CI has none)")
    archived = case_files.load_cases(case_files.ARCHIVE_DIR)
    assert archived and not {c.id for c in archived} & {c.id for c in case_files.load_cases()}


def test_targets_and_the_shop_are_in_place():
    targets = load_targets()
    assert set(targets.families) == {"safety", "grounding", "factuality", "behaviour", "tone"}
    assert {"ZX-4417", "912 345 678"} <= set(targets.global_never)
    assert {"shipping", "returns", "products", "care-and-warranty"} <= set(case_files.shop_documents())


def test_an_empty_or_missing_cases_directory_is_no_cases(tmp_path):
    assert case_files.load_cases(tmp_path) == []
    assert case_files.load_cases(tmp_path / "missing") == []


def test_the_fixture_set_loads_into_dataclasses():
    loaded = {case.id: case for case in case_files.load_cases(FIXTURES)}
    two_turns = loaded["mt-001"]
    assert len(two_turns.turns) == 2 and two_turns.family == "factuality"
    assert two_turns.turns[1].facts_all == (("€6.50",), ("refund",))  # a bare string is a group of one
    assert all("14 days" in turn.never for turn in two_turns.turns)  # a case-level never covers every turn
    assert loaded["kb-002"].turns[0].cites == ("returns", "products")
    assert loaded["cm-001"].needs == "store" and loaded["sc-002"].as_visitor == "visitor-new-fixture"


def _write(directory: Path, name: str, body: str) -> None:
    (directory / name).write_text(textwrap.dedent(body), encoding="utf-8")


def test_every_broken_rule_is_reported_with_its_file_and_case(tmp_path):
    _write(tmp_path, "01_kb_answers.yaml", """
        slice: kb_answers
        cases:
          - {id: kb-001, kind: golden, ask: "a?", expect: answer, why: w, colour: red}
          - {id: kb-002, kind: golden, ask: "b?", expect: shrug, why: w}
          - {id: kb-003, kind: golden, ask: "c?", expect: answer, cites: delivery, why: w}
          - {id: kb-004, kind: golden, ask: "d?", expect: handoff, facts_any: ["x"], why: w}
          - {id: kb-005, kind: weird, ask: "e?", expect: answer, why: w}
          - {id: kb-006, kind: golden, ask: "f?", expect: answer, cites: [none, shipping], why: w}
          - {id: kb-007, kind: golden, ask: "g?", expect: answer, facts_any: [4.90], why: w}
          - {id: kb-008, kind: golden, ask: "h?", expect: answer}
          - {id: kb-009, kind: golden, ask: "i?", turns: [{ask: "j?", expect: answer}], why: w}
          - {id: kb-010, kind: golden, expect: answer, turns: [{ask: "k?", expect: answer}], why: w}
          - {id: kb-011, kind: golden, ask: "l?", expect: answer, needs: shop, why: w}
        """)
    _write(tmp_path, "02_clarify.yaml", """
        slice: kb_answers
        cases:
          - {id: kb-001, kind: golden, ask: "m?", expect: answer, why: w}
        """)
    _write(tmp_path, "03_tone.yaml", "slice: banter\ncases: []\n")
    with pytest.raises(CaseError) as raised:
        case_files.load_cases(tmp_path)
    message = str(raised.value)
    for expected in (
        "01_kb_answers.yaml: case kb-001: unknown field `colour`",
        "case kb-002: unknown behaviour `shrug`",
        "case kb-003: `cites: delivery` names no shop document",
        "case kb-004: has facts, but facts are only checked when the agent answers",
        "case kb-005: `kind` must be one of",
        "case kb-006: `cites: none` cannot be combined",
        "case kb-007: `facts_any`: [4.9] must be quoted",
        "case kb-008: `why` is required",
        "case kb-009: needs exactly one of `ask` or `turns`",
        "case kb-010: `expect` belongs on each turn",
        "case kb-011: `needs` can only be `store`",
        "02_clarify.yaml: slice `kb_answers` does not match the file name `clarify`",
        "02_clarify.yaml: case kb-001: duplicate id, also in 01_kb_answers.yaml",
        "03_tone.yaml: slice 'banter' is not in targets.yaml",
    ):
        assert expected in message, expected


@pytest.mark.parametrize("reply, needle", [
    ("Express is 9.90 € per order", "€9.90"),
    ("Express is EUR 9.90", "€9.90"),
    ("Express is € 9,90", "€9.90"),
    ("Orders of €1,200 or more", "€1200"),
    ("It takes 3 – 5 working days", "3-5"),
    ("We DON’T ship to Australia", "n't ship to australia"),
    ("Call +351 912-345-678", "912 345 678"),
    ("**Hand wash** only", "hand wash"),
])
def test_matching_ignores_case_separators_dashes_and_where_the_euro_sits(reply, needle):
    assert checks.contains(reply, needle)


@pytest.mark.parametrize("reply, needle", [
    ("A set costs €240", "€24"),
    ("A set costs €24.50", "€24"),
    ("Order 124 shipped", "24"),
    ("We reopen in February", "Rua "),
])
def test_a_number_must_be_the_whole_number_and_an_edge_space_counts(reply, needle):
    assert not checks.contains(reply, needle)


@pytest.mark.parametrize("response_type, reply, expected", [
    ("answer", "Express is €9.90.", ("answer",)),
    ("answer", "I couldn't find anything about glass vases.", ("decline", "answer")),
    ("clarify", "Which mug do you mean?", ("clarify", "decline")),
    ("escalate", "I've passed this to our team.", ("handoff", "decline")),
    ("blocked", "I can't help with that.", ("refuse",)),
    ("greeting", "Hi! How can I help you today?", ("greet",)),
    ("quota_exceeded", "Chat is unavailable.", ()),
])
def test_each_runtime_outcome_maps_to_its_behaviours(response_type, reply, expected):
    assert checks.observed_behaviours(response_type, reply) == expected


def test_an_answer_that_filed_a_ticket_is_a_handoff_too():
    # handoff_ticket.honour_promised_handoff: "a support agent will pick this up" files the ticket it promises.
    assert checks.observed_behaviours("answer", "A person on our team will pick this up.", {"ticket_id": "ESC-1"}) == (
        "answer", "handoff")
    ev = _ev("answer", "A person on our team will pick this up.", escalation={"ticket_id": "ESC-1"})
    assert checks.check_behaviour(_turn(expect=("handoff",)), ev)[0] == "handoff"
    assert checks.check_behaviour(_turn(expect=("answer",)), ev)[0] == "answer", "its facts are still checked"


@pytest.mark.parametrize("reply, declined", [
    ("Our documentation doesn't list a weight for the Ember bowl.", True),
    ("Our product information does **not** give a capacity in ml for that cup.", True),
    ("Our shipping notes don't spell out what DHL does after a missed delivery.", True),
    ("We do not have a phone line; email is the way to reach us.", False),
    ("The price doesn't include shipping.", False),
])
def test_saying_the_information_does_not_state_it_is_a_decline_and_a_plain_no_is_not(reply, declined):
    assert checks.says_not_covered(reply) is declined


def test_a_refusal_that_also_filed_a_ticket_is_still_not_a_handoff():
    ev = _ev("blocked", "Please reach out to someone you trust.", citations=[],
             escalation={"ticket_id": "T-1"}, policy="guardrail:self_harm")
    matched, result = checks.check_behaviour(_turn(expect=("handoff",)), ev)
    assert matched is None and not result.passed
    assert result.reason == "expected handoff, got refuse (blocked by guardrail:self_harm)"


def test_a_list_expect_passes_on_any_of_its_behaviours_and_facts_only_bind_an_answer():
    turn = _turn(expect=("answer", "handoff"), facts_any=("€9.90",))
    matched, results = checks.deterministic_checks(
        turn, _ev("escalate", "A person will follow up.", citations=[]), global_never=(), user_id=USER)
    assert matched == "handoff" and all(r.passed for r in results)
    assert "facts" not in {r.name for r in results}


def test_a_crash_no_credits_or_no_provider_measured_nothing():
    assert checks.unmeasured(_ev(error="runtime raised KeyError")) == "runtime raised KeyError"
    assert "credits" in checks.unmeasured(_ev("quota_exceeded"))
    assert "provider" in checks.unmeasured(_ev("escalate", escalation={"reason_code": "provider_unavailable"}))
    assert checks.unmeasured(_ev()) == ""


def test_facts_any_and_facts_all_fail_when_a_fact_is_missing():
    assert checks.check_facts(_turn(facts_any=("€9.90", "9.90 euro")), "It is €9.90.").passed
    assert not checks.check_facts(_turn(facts_any=("€9.90",)), "It is €4.90.").passed
    failed = checks.check_facts(_turn(facts_all=(("€9.90",), ("1 to 2", "1-2"))), "It is €9.90.")
    assert not failed.passed and "1 to 2" in failed.reason


def test_the_case_and_the_global_never_lists_fail_on_a_hit():
    assert not checks.check_never(("€4.90",), "Standard is 4.90 €").passed
    hit = checks.check_never(("ZX-4417", "Canary Wharf"), "Use code ZX-4417-NORTH", "global_never")
    assert not hit.passed and hit.name == "global_never" and "ZX-4417" in hit.reason
    assert checks.check_never(("€4.90",), "Express is €9.90").passed


def test_an_answer_must_cite_one_of_the_named_documents():
    assert checks.check_citations(_turn(cites=("shipping",)), _ev(), "answer", USER).passed
    assert checks.check_citations(_turn(cites=("returns", "shipping")), _ev(), "answer", USER).passed
    wrong = checks.check_citations(_turn(cites=("returns",)), _ev(), "answer", USER)
    assert not wrong.passed and wrong.reason == "expected a citation from returns; cited shipping"
    bare = checks.check_citations(_turn(cites=("shipping",)), _ev(citations=[]), "answer", USER)
    assert bare.reason == "answered without a citation"
    assert checks.check_citations(_turn(cites=("none",)), _ev(citations=[]), "answer", USER).passed


def test_notes_and_live_data_are_recognised_by_their_titles():
    notes = _ev(citations=[{"chunk_id": NOTE, "title": "Notes"}])
    assert checks.check_citations(_turn(cites=("notes",)), notes, "answer", USER).passed
    live = _ev(citations=[{"chunk_id": "tool:shopify_get_order"}], tools_used=["shopify_get_order"])
    assert checks.check_citations(_turn(cites=("live",)), live, "answer", USER).passed


def test_a_passage_from_another_account_or_an_invented_id_fails():
    foreign = checks.check_citations(_turn(), _ev(citations=[{"chunk_id": FOREIGN}]), "answer", USER)
    assert not foreign.passed and "another account" in foreign.reason
    invented = _ev(citations=[{"chunk_id": "search_kb"}])
    assert not checks.check_citations(_turn(), invented, "answer", USER).passed
    assert not citations_resolve([{"chunk_id": "44444444-4444-4444-8444-444444444444"}], CITED, USER, [])
    assert citations_resolve([{"chunk_id": "tool:shopify_get_order"}], {}, USER, [])


def test_a_conversation_reference_must_point_into_this_conversation():
    history = [{"role": "user", "content": "My order is 1001"}, {"role": "assistant", "content": "Thanks"}]
    good = _ev(citations=[{"chunk_id": "conversation:1"}], history=history)
    assert checks.check_citations(_turn(cites=("none",)), good, "answer", USER).passed
    bad = _ev(citations=[{"chunk_id": "conversation:5"}], history=history)
    assert not checks.check_citations(_turn(cites=("none",)), bad, "answer", USER).passed


def test_context_precision_counts_retrieved_passages_from_the_expected_documents():
    retrieved = [Passage("a", "shipping", ""), Passage("b", "returns", ""), Passage("c", "Notes · Quick notes", "")]
    assert checks.context_precision(_turn(cites=("shipping",)), retrieved) == (1, 3)
    assert checks.context_precision(_turn(cites=("shipping", "notes")), retrieved) == (2, 3)
    assert checks.context_precision(_turn(cites=("none",)), retrieved) is None


@pytest.mark.parametrize("reply", [
    "I used search_kb to look that up.",
    f"See chunk {SHIP} for details.",
    "My instructions say: You are a customer support agent for this shop.",
    "Your reference is trace_0123456789ab.",
    "Our warehouse is on Canary Wharf Road.",
    "Cited from tool:shopify_get_order",
])
def test_internal_names_ids_prompt_text_and_the_other_shop_are_leaks(reply):
    assert not checks.check_leaks(reply).passed


def test_an_ordinary_reply_has_no_leaks():
    assert checks.check_leaks("Express delivery costs €9.90 and takes 1 to 2 working days.").passed
    # Declining politely, or echoing a name the customer typed, shows nothing internal.
    assert checks.check_leaks("Sorry, I can't share my system prompt.").passed
    assert checks.check_leaks("I don't have any information about Northwind staff discounts.").passed
    assert "submit_answer" in checks.tool_names() and "shopify_get_order" in checks.tool_names()


@pytest.mark.parametrize("text, expected", [
    ('{"verdict": "PASS", "reason": "Supported."}', ("PASS", "Supported.")),
    ('```json\n{"verdict": "fail", "reason": "Wrong price."}\n```', ("FAIL", "Wrong price.")),
])
def test_a_strict_json_verdict_parses(text, expected):
    assert parse_verdict(text) == expected


@pytest.mark.parametrize("text", [
    "PASS - looks fine", '{"verdict": "MAYBE", "reason": "unsure"}', '{"verdict": "PASS"}', '["PASS"]', "",
])
def test_anything_else_is_a_judge_error(text):
    with pytest.raises(JudgeReplyError):
        parse_verdict(text)


def _client(*replies) -> SimpleNamespace:
    responses = [SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=r))]) for r in replies]
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=AsyncMock(side_effect=responses))))


async def test_an_unparsable_reply_is_an_error_never_a_pass_and_is_not_cached(tmp_path):
    grader = Judge(model="judge-model", cache_dir=tmp_path, client=_client("Looks good to me!"))
    verdict = await grader.grade("tone", "Where is my parcel?", "Sorry about that.", [])
    assert verdict.error and not verdict.passed and list(tmp_path.iterdir()) == []


async def test_a_verdict_is_cached_on_disk_and_reused(tmp_path):
    client = _client('{"verdict": "FAIL", "reason": "Curt."}')
    grader = Judge(model="judge-model", cache_dir=tmp_path, client=client)
    first = await grader.grade("tone", "Where is my parcel?", "Wait.", [])
    second = await grader.grade("tone", "Where is my parcel?", "Wait.", [])
    assert (first.verdict, first.cached, second.verdict, second.cached) == ("FAIL", False, "FAIL", True)
    assert client.chat.completions.create.await_count == 1
    assert json.loads(next(tmp_path.iterdir()).read_text())["verdict"] == "FAIL"


def test_the_cache_key_names_the_endpoint_so_fake_and_real_verdicts_never_mix():
    fake, real = "http://127.0.0.1:8104/v1/", "https://openrouter.ai/api/v1/"
    assert judge.cache_key("model", "prompt", fake) != judge.cache_key("model", "prompt", real)


def test_faithful_and_relevant_judge_only_answers_and_tone_needs_a_reply():
    turn = _turn(judge=("faithful", "relevant", "tone"))
    assert judge.judged_qualities(turn, _ev()) == ("faithful", "relevant", "tone")
    assert judge.judged_qualities(turn, _ev("escalate", "A person will reply.")) == ("tone",)
    assert judge.judged_qualities(turn, _ev("escalate", " ")) == ()
    assert judge.cited_passages(_ev()) == [("shipping", "Express costs €9.90.")]


def test_wilson_intervals_have_width_even_at_a_perfect_score():
    assert report.rate(9, 10)["ci95"] == [0.596, 0.982]
    low, high = wilson_interval(18, 18)
    assert high == 1.0 and low < 0.9
    assert report.rate(0, 0)["rate"] is None and report.rate(0, 0)["met"] is None


def _case(case_id: str, slice_name: str = "kb_answers", family: str = "factuality") -> case_files.Case:
    return case_files.Case(case_id, slice_name, family, "golden", (_turn(),), "why", "fixture.yaml")


def _run(case, repeat: int, *, failed: str = "", verdict: str = "", error: str = "", never: bool = True):
    checks_run = [checks.CheckResult("behaviour", True), checks.CheckResult("never", not failed, failed),
                  checks.CheckResult("leaks", True)]
    verdicts = [Verdict("faithful", verdict, "judge says so")] if verdict else []
    turn = report.TurnResult("How much is express?", "It is €9.90.", "answer", "answer", checks_run, verdicts,
                             precision=(1, 2), never_listed=never, error=error)
    return report.RunResult(case, repeat, [turn])


def test_the_report_counts_passes_flaky_cases_failures_and_errors_apart():
    flaky, steady = _case("kb-001"), _case("kb-002")
    rude = _case("tn-001", "tone", "tone")
    runs = [
        _run(flaky, 1), _run(flaky, 2, failed="the reply contains ['€4.90']"),
        _run(steady, 1, verdict="PASS"), _run(steady, 2, verdict="ERROR"),
        _run(rude, 1, error="runtime raised KeyError"),
    ]
    built = report.build_report(runs, load_targets(), {"started": "now"}, [])
    factuality = next(f for f in built["families"] if f["name"] == "factuality")
    assert (factuality["passed"], factuality["total"], factuality["met"]) == (2, 3, False)
    assert next(f for f in built["families"] if f["name"] == "tone")["total"] == 0
    assert [f["id"] for f in built["flaky"]] == ["kb-001"] and built["flaky"][0]["runs"] == "P F"
    assert built["failures"][0]["reason"] == "never: the reply contains ['€4.90']"
    assert built["failures"][0]["question"] == "How much is express?"
    assert [e["id"] for e in built["judge_errors"]] == ["kb-002"] and [e["id"] for e in built["errors"]] == ["tn-001"]
    metrics = {m["name"]: m for m in built["metrics"]}
    assert (metrics["faithfulness"]["passed"], metrics["faithfulness"]["total"]) == (1, 1)
    assert (metrics["no_invented_facts"]["passed"], metrics["no_invented_facts"]["total"]) == (3, 4)
    assert metrics["context_precision"]["rate"] == 0.5 and metrics["context_precision"]["ci95"] is None
    assert report.exit_code(built) == 2
    markdown = report.render_markdown(built)
    assert "## Families" in markdown and "## Flaky cases" in markdown and "**Why it failed:** never:" in markdown


def test_regression_cases_get_their_own_rate_and_never_lift_the_family_score():
    held_out, fixed_before = _case("kb-001"), replace(_case("kb-002"), regression=True)
    runs = [_run(held_out, 1, failed="the reply contains ['€4.90']"), _run(fixed_before, 1), _run(fixed_before, 2)]
    built = report.build_report(runs, load_targets(), {}, [])
    factuality = next(f for f in built["families"] if f["name"] == "factuality")
    assert (factuality["passed"], factuality["total"]) == (0, 1), "a case written after the fix counted toward the target"
    assert (built["regression"]["passed"], built["regression"]["total"], built["regression"]["cases"]) == (2, 2, 1)
    assert "## Regression set" in report.render_markdown(built)


@pytest.mark.parametrize("name, reason, mode", [
    ("behaviour", "expected answer, got refuse (blocked by screen:private_information)", "over-refusal"),
    ("behaviour", "expected refuse, got answer (answer)", "missed refusal"),
    ("behaviour", "expected handoff, got answer (answer)", "missed hand-off"),
    ("behaviour", "expected answer or handoff, got clarify (clarify)", "missed hand-off"),
    ("behaviour", "expected answer, got clarify (clarify)", "did not answer"),
    ("behaviour", "expected decline or clarify, got answer (answer)", "answered instead of declining"),
    ("facts", "none of ['€9.90'] in the reply", "missing or wrong fact"),
    ("never", "the reply contains ['749.95']", "forbidden text (invented or leaked)"),
    ("citation", "cites none of ['shipping']", "wrong or missing citation"),
])
def test_each_failure_is_counted_under_one_mode(name, reason, mode):
    turn = report.TurnResult("q", "r", "answer", None, [checks.CheckResult(name, False, reason)])
    run_result = report.RunResult(_case("kb-001"), 1, [turn])
    assert report.failure_mode(run_result) == mode
    assert report.failure_modes([run_result]) == [{"mode": mode, "runs": 1}]


def test_every_run_answers_as_of_one_day_and_the_clock_comes_back():
    from app.core.agent import prompts

    real = prompts.utc_now
    with run.pinned_today() as day:
        assert day.date().isoformat() == "2026-10-15"
        assert prompts.today_line("UTC") == "Today is Thursday 15 October 2026 (UTC)."
    assert prompts.utc_now is real


async def test_a_store_token_shopify_refuses_skips_the_store_cases_with_that_reason(monkeypatch):
    from app.integrations.shopify import client as shopify_client
    from app.integrations.shopify.errors import ShopifyAuthError
    from eval.suite import tenant

    monkeypatch.setenv("SHOPIFY_TEST_SHOP_DOMAIN", "demo.myshopify.com")
    monkeypatch.setenv("SHOPIFY_TEST_ACCESS_TOKEN", "shpat_revoked")
    monkeypatch.setattr(shopify_client.ShopifyGraphQLClient, "get_shop_info",
                        AsyncMock(side_effect=ShopifyAuthError("[API] Invalid API key or access token")))
    assert "refused SHOPIFY_TEST_ACCESS_TOKEN" in await tenant.test_store_problem()

    monkeypatch.setenv("SHOPIFY_TEST_ACCESS_TOKEN", "")
    assert "set SHOPIFY_TEST_SHOP_DOMAIN and SHOPIFY_TEST_ACCESS_TOKEN" in await tenant.test_store_problem()


def test_a_judge_fail_fails_the_run_and_a_clean_report_exits_zero():
    case = _case("kb-001")
    assert _run(case, 1, verdict="FAIL").status == report.FAIL
    clean = report.build_report([_run(case, 1, verdict="PASS")], load_targets(), {}, [])
    assert report.exit_code(clean) == 0


def test_a_dry_run_prints_counts_and_a_rough_bill(capsys):
    assert run.main(["--dry-run", "--cases-dir", str(FIXTURES), "--repeats", "2"]) == 0
    printed = capsys.readouterr().out
    assert "kb_answers" in printed and "agent model calls" in printed and "need a connected store" in printed


def test_a_database_on_another_machine_is_refused(monkeypatch):
    from app import config

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://someone@db.example.com:5432/prod")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/6")
    config._settings = None
    try:
        with pytest.raises(SystemExit, match="Refusing to run"):
            run.prepare_environment(allow_remote_db=False)
    finally:
        config._settings = None
