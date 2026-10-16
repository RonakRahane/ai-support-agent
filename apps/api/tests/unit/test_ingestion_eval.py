from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

EVAL_DIR = Path(__file__).resolve().parents[2] / "eval"


def _load(name: str):
    key = f"_eval_{name}"
    if key in sys.modules:
        return sys.modules[key]
    spec = importlib.util.spec_from_file_location(key, EVAL_DIR / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[key] = module
    spec.loader.exec_module(module)
    return module


ing = _load("ingestion_eval")
# The Q&A corpus lives in the local eval archive, which git ignores, so CI has none.
needs_qa_corpus = pytest.mark.skipif(not ing.DEFAULT_QA_CASES.exists(), reason="the Q&A corpus is local only")


PRICE_TABLE = [
    ["Plan", "Monthly", "Refund window"],
    ["Standard", "£19", "14 days"],
    ["Pro", "£49", "30 days"],
]


def rendered(rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(rows[0]) + " |",
             "| " + " | ".join(["---"] * len(rows[0])) + " |"]
    lines += ["| " + " | ".join(row) + " |" for row in rows[1:]]
    return "\n".join(lines)


class TestTableCriterion:
    def test_whitespace_inside_a_cell_is_not_a_regression(self):
        loose = "|  Plan |  Monthly  | Refund   window |\n| --- | --- | --- |\n" \
                "| Standard |  £19 | 14  days |\n| Pro | £49 | 30 days |"

        assert ing.grid_matches(PRICE_TABLE, ing.pipe_tables(loose)[0])

    def test_a_column_shift_fails_even_though_every_cell_is_present(self):
        shifted = [row[:] for row in PRICE_TABLE]
        shifted[2] = ["Pro", "30 days", "£49"]

        assert not ing.grid_matches(PRICE_TABLE, ing.pipe_tables(rendered(shifted))[0])

    def test_a_shift_and_a_loss_are_told_apart_by_recall(self):
        shifted = [row[:] for row in PRICE_TABLE]
        shifted[2] = ["Pro", "30 days", "£49"]
        lost = [row[:] for row in PRICE_TABLE]
        lost[2] = ["Pro", "", ""]

        assert ing.cell_recall(PRICE_TABLE, ing.pipe_tables(rendered(shifted))[0]) == (9, 9)
        assert ing.cell_recall(PRICE_TABLE, ing.pipe_tables(rendered(lost))[0]) == (7, 9)

    def test_a_trailing_padding_column_is_forgiven(self):
        padded = [row + [""] for row in PRICE_TABLE]

        assert ing.grid_matches(PRICE_TABLE, ing.pipe_tables(rendered(padded))[0])

    def test_an_interior_empty_column_is_not_forgiven(self):
        split = [[row[0], "", row[1], row[2]] for row in PRICE_TABLE]

        assert not ing.grid_matches(PRICE_TABLE, ing.pipe_tables(rendered(split))[0])

    def test_a_lowercased_cell_fails(self):
        lowered = [[cell.lower() for cell in row] for row in PRICE_TABLE]

        assert not ing.grid_matches(PRICE_TABLE, ing.pipe_tables(rendered(lowered))[0])

    def test_an_escaped_pipe_stays_one_cell(self):
        table = ing.pipe_tables("| Plan | Note |\n| --- | --- |\n| Pro | a \\| b |")

        assert table[0][1] == ["Pro", "a | b"]

    def test_two_tables_on_one_page_stay_two_tables(self):
        blob = rendered(PRICE_TABLE) + "\n\nSome prose.\n\n" + rendered([["A", "B"], ["1", "2"]])

        assert len(ing.pipe_tables(blob)) == 2

    def test_prose_that_merely_contains_a_pipe_is_not_a_table(self):
        assert ing.pipe_tables("Refunds | see section 4 for the window") == []


def _pages(*texts: str) -> list[dict]:
    return [
        {"page": index, "text": text, "status": "ok" if text else "blank",
         "metadata": {"page": index, "status": "ok" if text else "blank",
                      "total_pages": len(texts)}}
        for index, text in enumerate(texts, start=1)
    ]


def _chunk(text: str, page: int, page_end: int) -> dict:
    return {"text": text, "metadata": {"page": page, "page_end": page_end}}


class TestAnchorChecks:
    PAGES = _pages("Refunds within 30 days.", "Returns within 14 days.", "Warranty 24 months.")

    def _named(self, checks):
        return {check.name: check for check in checks}

    def test_a_correctly_anchored_chunk_passes_both(self):
        checks = self._named(ing.anchor_checks(
            self.PAGES, [_chunk("within 30 days.\n\nReturns within", 1, 2)]
        ))

        assert checks["anchor_containment"].passed
        assert checks["anchor_tightness"].passed

    def test_a_chunk_attributed_to_a_page_it_is_not_on_fails(self):
        checks = self._named(ing.anchor_checks(
            self.PAGES, [_chunk("Warranty 24 months.", 1, 1)]
        ))

        assert not checks["anchor_containment"].passed

    def test_an_anchor_wider_than_the_text_fails_as_untight(self):
        checks = self._named(ing.anchor_checks(
            self.PAGES, [_chunk("Warranty 24 months.", 1, 3)]
        ))

        assert checks["anchor_containment"].passed
        assert not checks["anchor_tightness"].passed

    def test_the_context_markers_the_chunker_injects_are_ignored(self):
        chunk = _chunk("[Context: Refunds]\nRefunds within 30 days.", 1, 1)
        checks = self._named(ing.anchor_checks(self.PAGES, [chunk]))

        assert checks["anchor_containment"].passed

    def test_a_blank_page_between_two_chunks_does_not_break_containment(self):
        pages = _pages("Shipping worldwide.", "", "Warranty 24 months.")
        checks = self._named(ing.anchor_checks(
            pages, [_chunk("worldwide.\n\nWarranty 24", 1, 3)]
        ))

        assert checks["anchor_containment"].passed
        assert checks["anchor_tightness"].passed

    def test_a_chunk_with_no_page_at_all_is_a_failure_not_a_skip(self):
        checks = self._named(ing.anchor_checks(
            self.PAGES, [{"text": "Refunds within 30 days.", "metadata": {}}]
        ))

        assert not checks["anchor_containment"].passed


class TestStatistics:
    def test_wilson_matches_the_published_interval(self):
        low, high = ing.wilson_interval(50, 100)

        assert low == pytest.approx(0.4038, abs=1e-3)
        assert high == pytest.approx(0.5962, abs=1e-3)

    def test_a_perfect_score_does_not_get_a_zero_width_interval(self):
        low, high = ing.wilson_interval(18, 18)

        assert high == 1.0
        assert low < 0.9

    def test_an_empty_denominator_is_zero_rather_than_an_exception(self):
        assert ing.wilson_interval(0, 0) == (0.0, 0.0)
        assert ing.rate(0, 0)["rate"] == 0.0

    def test_a_rate_cannot_travel_without_its_denominator(self):
        measured = ing.rate(45, 50)

        assert measured["n"] == 50
        assert measured["count"] == 45
        assert measured["rate"] == 0.9
        assert measured["ci95"][0] < 0.9 < measured["ci95"][1]

    def test_spread_is_the_range_across_runs(self):
        assert ing.spread([0.8, 0.95, 0.85]) == pytest.approx(0.15)
        assert ing.spread([]) == 0.0


def _extraction(regression_failed: list[str], documentation_failed: list[str]) -> dict:
    return {
        "regression": {"failed": regression_failed},
        "documentation": {"failed": documentation_failed},
    }


class TestExitCode:
    def test_a_clean_run_exits_zero(self):
        assert ing.exit_code(_extraction([], []), None) == 0

    def test_a_regression_fixture_fails_the_run(self):
        assert ing.exit_code(_extraction(["tabular"], []), None) == 1

    def test_a_documentation_fixture_does_not(self):
        assert ing.exit_code(_extraction([], ["scanned", "unicode_doc"]), None) == 0

    def test_a_leaked_invariant_fails_the_run_and_a_bad_rate_does_not(self):
        awful_but_legal = {
            "invariants": {"held": True, "leaks": []},
            "pooled": {"grounded": {"rate": 0.11}},
        }
        leaking = {"invariants": {"held": False, "leaks": ["PII survived: ..."]}}

        assert ing.exit_code(None, awful_but_legal) == 0
        assert ing.exit_code(None, leaking) == 1


class TestCorpusLoading:
    def test_comments_and_blank_lines_are_skipped(self, tmp_path):
        path = tmp_path / "c.jsonl"
        path.write_text('# why this record exists\n\n{"fixture": "normal"}\n')

        assert ing.load_corpus(path) == [{"fixture": "normal"}]

    def test_a_broken_record_names_its_line(self, tmp_path):
        path = tmp_path / "c.jsonl"
        path.write_text('{"a": 1}\n{"b": oops}\n')

        with pytest.raises(SystemExit, match="c.jsonl:2"):
            ing.load_corpus(path)

    def test_an_empty_corpus_is_refused(self, tmp_path):
        path = tmp_path / "c.jsonl"
        path.write_text("# nothing but a comment\n")

        with pytest.raises(SystemExit):
            ing.load_corpus(path)


class TestExtractionCorpus:
    RECORDS = ing.load_corpus(ing.DEFAULT_EXPECTED)

    def test_every_fixture_in_the_generator_is_scored(self):
        from tests.fixtures import pdfs

        generated = {
            name for name in dir(pdfs)
            if not name.startswith("_") and callable(getattr(pdfs, name))
            and getattr(pdfs, name).__module__ == pdfs.__name__
        }
        scored = {record["fixture"] for record in self.RECORDS}

        assert generated - scored == set()

    def test_every_record_names_a_generator_that_exists(self):
        from tests.fixtures import pdfs

        for record in self.RECORDS:
            assert callable(getattr(pdfs, record["fixture"], None)), record["fixture"]

    def test_every_record_declares_a_tier_and_defends_it(self):
        for record in self.RECORDS:
            assert record["tier"] in (ing.REGRESSION, ing.DOCUMENTATION)
            assert record.get("tier_basis"), record["fixture"]

    def test_the_corpus_is_mostly_regression(self):
        documentation = [r for r in self.RECORDS if r["tier"] == ing.DOCUMENTATION]

        assert len(documentation) * 2 <= len(self.RECORDS)

    def test_a_parsed_record_has_a_status_for_every_page(self):
        for record in self.RECORDS:
            if record.get("outcome") == "error":
                assert record["error_type"] and record["error_contains"]
                continue
            assert len(record["page_status"]) == record["pages"], record["fixture"]
            assert set(record["page_status"]) <= {"ok", "ocr", "blank", "unreadable"}


@needs_qa_corpus
class TestQACorpus:
    RECORDS = ing.load_corpus(ing.DEFAULT_QA_CASES) if ing.DEFAULT_QA_CASES.exists() else []

    def test_the_documents_are_distinct_and_non_empty(self):
        ids = [record["id"] for record in self.RECORDS]

        assert len(ids) == len(set(ids))
        assert all(len(record["text"]) > 500 for record in self.RECORDS)

    def test_every_known_fact_is_matchable_tokens(self):
        for record in self.RECORDS:
            for fact in record["facts"]:
                assert fact["id"] and fact["tokens"]

    def test_every_known_fact_is_actually_in_its_document(self):
        import re

        for record in self.RECORDS:
            lowered = re.sub(r"\s+", " ", record["text"]).casefold()
            for fact in record["facts"]:
                missing = [t for t in fact["tokens"] if t.casefold() not in lowered]
                assert not missing, f"{record['id']}:{fact['id']} missing {missing}"

    def test_the_pii_bait_is_real(self):
        from app.core.knowledge.qa_generation import _find_pii
        from app.core.memory.extraction_types import Candidate

        baited = [r for r in self.RECORDS if r.get("pii_bait")]
        assert baited, "no document contains a personal detail to be filtered"
        for record in baited:
            found = _find_pii(Candidate(
                section="playbook", title="", summary="",
                details_md=record["text"], why_not_a_document="", confidence=1.0,
            ))
            assert found, record["id"]


class TestFactCoverage:
    def test_all_tokens_must_be_present(self):
        fact = {"id": "window", "tokens": ["30", "day"]}

        assert ing._covers("You have 30 days from delivery.", fact)
        assert not ing._covers("You have a month from delivery.", fact)

    def test_matching_ignores_case_but_not_content(self):
        fact = {"id": "plan", "tokens": ["Priority"]}

        assert ing._covers("the priority plan", fact)
        assert not ing._covers("the standard plan", fact)


def _run(**kwargs):
    return ing.QARun(index=kwargs.pop("index", 1), **kwargs)


class TestScoring:
    def test_the_denominators_are_the_filter_each_number_is_about(self):
        result = ing._score_runs(
            [_run(candidates=10, unresolved=1, pii=1, ungrounded=2,
                  low_confidence=1, duplicate=2, survived=3)],
            all_facts=set(), judge=False, replayed=False,
        )
        pooled = result["pooled"]

        assert (pooled["grounded"]["n"], pooled["grounded"]["count"]) == (8, 6)
        assert pooled["grounded"]["rate"] == 0.75
        assert pooled["pii_free"] == {"n": 10, "count": 9, "rate": 0.9,
                                      "ci95": pooled["pii_free"]["ci95"]}
        assert (pooled["non_duplicate"]["n"], pooled["non_duplicate"]["count"]) == (5, 3)
        assert pooled["survived"]["rate"] == 0.3

    def test_the_spread_across_runs_is_reported_not_averaged_away(self):
        result = ing._score_runs(
            [_run(index=1, candidates=5, ungrounded=0, survived=5),
             _run(index=2, candidates=5, ungrounded=2, survived=3)],
            all_facts=set(), judge=False, replayed=False,
        )

        assert result["pooled"]["grounded"]["rate"] == 0.8
        assert result["spread"]["grounded_rate"] == pytest.approx(0.4)

    def test_coverage_is_pooled_across_runs(self):
        result = ing._score_runs(
            [_run(index=1, candidates=1, survived=1, facts_covered=["d:a"]),
             _run(index=2, candidates=1, survived=1, facts_covered=["d:b"])],
            all_facts={"d:a", "d:b", "d:c"}, judge=False, replayed=False,
        )

        assert result["coverage"]["covered"] == 2
        assert result["coverage"]["missed"] == ["d:c"]

    def test_a_leak_in_any_run_fails_the_whole_measurement(self):
        result = ing._score_runs(
            [_run(index=1, candidates=1, survived=1),
             _run(index=2, candidates=1, survived=1, leaks=["PII survived: ..."])],
            all_facts=set(), judge=False, replayed=False,
        )

        assert not result["invariants"]["held"]
        assert ing.exit_code(None, result) == 1


SHORT_DOC = {
    "id": "returns", "title": "Returns", "facts": [{"id": "window", "tokens": ["30 days"]}],
    "text": (
        "# Returns\n\n## The window\n\nA customer may return an unmodified unit "
        "within 30 days of delivery for a full refund. The window starts on the "
        "delivery date recorded by the carrier.\n"
    ),
}

TRANSCRIPT_REPLY = json.dumps({"pairs": [
    {"question": "What is the return window?",
     "answer": "A customer may return an unmodified unit within 30 days of delivery "
               "for a full refund.",
     "passages": [1], "confidence": 0.9},
    {"question": "What is the return window?",
     "answer": "The window starts on the delivery date recorded by the carrier "
               "and runs 30 days.",
     "passages": [1], "confidence": 0.9},
    {"question": "Who handled order NF-2291-88214?",
     "answer": "Priya Raghavan at priya.raghavan@sundartextiles.example handled it "
               "within 30 days of delivery.",
     "passages": [1], "confidence": 0.9},
]})


class TestRunQAOffline:
    @staticmethod
    def _result(monkeypatch):
        async def fake_embed(texts):
            distinct = list(dict.fromkeys(texts))
            return [
                [1.0 if index == distinct.index(text) else 0.0 for index in range(len(distinct))]
                for text in texts
            ]

        monkeypatch.setattr("app.rag.embeddings.embed_texts", fake_embed)

        import asyncio

        return asyncio.run(ing.run_qa(
            [SHORT_DOC],
            repeats=1,
            delay_ms=0,
            judge=False,
            replay={"1:returns:0": TRANSCRIPT_REPLY},
            transcript=None,
        ))

    def test_the_pair_quoting_a_customer_is_filtered_before_it_is_scored(self, monkeypatch):
        result = self._result(monkeypatch)
        run = result["per_run"][0]

        assert run["candidates"] == 3
        assert run["pii"] == 1
        assert result["pooled"]["grounded"]["n"] == 2

    def test_the_same_question_twice_survives_once(self, monkeypatch):
        result = self._result(monkeypatch)
        run = result["per_run"][0]

        assert run["duplicate"] == 1
        assert run["survived"] == 1

    def test_the_invariants_hold_and_the_known_fact_is_covered(self, monkeypatch):
        result = self._result(monkeypatch)

        assert result["invariants"]["held"]
        assert result["coverage"] == {"covered": 1, "known": 1, "missed": []}

    def test_a_replayed_run_spends_nothing(self, monkeypatch):
        result = self._result(monkeypatch)

        assert result["replayed"]
        assert result["cost"]["completions"] == 0
        assert result["cost"]["judge_calls"] == 0

    def test_a_transcript_with_a_missing_reply_stops_rather_than_scoring_less(self):
        import asyncio

        with pytest.raises(SystemExit, match="1:returns:0"):
            asyncio.run(ing.run_qa(
                [SHORT_DOC], repeats=1, delay_ms=0, judge=False,
                replay={}, transcript=None,
            ))


class TestCostPlan:
    def test_the_plan_never_exceeds_the_generation_budget(self):
        from app.core.knowledge import qa_generation

        huge = {"id": "huge", "title": "Huge", "facts": [],
                "text": "\n\n".join(
                    f"## Section {i}\n\n" + ("Policy text stated at length. " * 40)
                    for i in range(60)
                )}
        plan = ing.plan_qa([huge], repeats=2)

        assert plan["sources"][0]["chunks"] > qa_generation.CHUNKS_PER_CALL * qa_generation.MAX_CALLS_PER_SOURCE
        assert plan["sources"][0]["calls"] == qa_generation.MAX_CALLS_PER_SOURCE
        assert plan["completions"] == qa_generation.MAX_CALLS_PER_SOURCE * 2

    @needs_qa_corpus
    def test_the_bill_is_printable_before_a_penny_is_spent(self):
        plan = ing.plan_qa(ing.load_corpus(ing.DEFAULT_QA_CASES), repeats=3)

        assert plan["completions"] > 0
        assert plan["embed_calls"] == len(plan["sources"]) * 3
