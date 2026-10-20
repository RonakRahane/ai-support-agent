from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import sys
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

DEFAULT_EXPECTED = API_ROOT / "eval" / "extraction_expected.jsonl"
DEFAULT_QA_CASES = API_ROOT / "eval" / "archive" / "qa_eval.jsonl"
RESULTS = API_ROOT / "eval" / "results"

REGRESSION = "regression"
DOCUMENTATION = "documentation"


def load_corpus(path: Path) -> list[dict]:
    records = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        try:
            records.append(json.loads(stripped))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path}:{number}: {exc}") from exc
    if not records:
        raise SystemExit(f"No records in {path}")
    return records


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


_TABLE_LINE = re.compile(r"^\s*\|.*\|\s*$")
_SEPARATOR_CELL = re.compile(r"^:?-{2,}:?$")


def normalise_cell(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).replace("\\|", "|").strip()


def split_row(line: str) -> list[str]:
    body = line.strip()
    if body.startswith("|"):
        body = body[1:]
    if body.endswith("|") and not body.endswith("\\|"):
        body = body[:-1]
    return [normalise_cell(cell) for cell in re.split(r"(?<!\\)\|", body)]


def pipe_tables(markdown: str) -> list[list[list[str]]]:
    tables: list[list[list[str]]] = []
    current: list[list[str]] = []

    def flush() -> None:
        if current:
            tables.append([row for row in current if not _is_separator(row)])
            current.clear()

    for line in markdown.splitlines():
        if _TABLE_LINE.match(line):
            current.append(split_row(line))
        else:
            flush()
    flush()
    return [table for table in tables if table]


def _is_separator(row: list[str]) -> bool:
    return bool(row) and all(_SEPARATOR_CELL.match(cell or "") for cell in row)


def trim_padding(grid: list[list[str]]) -> list[list[str]]:
    """Drops trailing all-empty rows and columns (render padding); interior empty columns stay, so the check fails."""
    rows = [list(row) for row in grid]
    while rows and not any(cell for cell in rows[-1]):
        rows.pop()
    if not rows:
        return []
    width = max(len(row) for row in rows)
    rows = [row + [""] * (width - len(row)) for row in rows]
    while width > 1 and all(not row[width - 1] for row in rows):
        width -= 1
        rows = [row[:width] for row in rows]
    return rows


def grid_matches(expected: list[list[str]], actual: list[list[str]]) -> bool:
    return trim_padding([[normalise_cell(c) for c in row] for row in expected]) == trim_padding(actual)


def cell_recall(expected: list[list[str]], actual: list[list[str]]) -> tuple[int, int]:
    wanted = [normalise_cell(c) for row in expected for c in row if normalise_cell(c)]
    pool = [c for row in actual for c in row if c]
    found = 0
    for cell in wanted:
        if cell in pool:
            pool.remove(cell)
            found += 1
    return found, len(wanted)


_CONTEXT_LINE = re.compile(r"^\[Context:.*\]$")


def _stream(text: str) -> str:
    return re.sub(r"\s+", "", text)


def chunk_stream(chunk: dict) -> str:
    body = "\n".join(
        line for line in (chunk.get("text") or "").splitlines()
        if not _CONTEXT_LINE.match(line.strip())
    )
    return _stream(body)


def page_streams(pages: list[dict]) -> list[tuple[int, str]]:
    return [
        (page["page"], _stream(page.get("text") or ""))
        for page in pages
        if (page.get("text") or "").strip()
    ]


def _span(streams: list[tuple[int, str]], first: int, last: int) -> str:
    return "".join(text for number, text in streams if first <= number <= last)


def anchor_checks(pages: list[dict], chunks: list[dict]) -> list[Check]:
    streams = page_streams(pages)
    if not streams or not chunks:
        return []

    loose: list[str] = []
    wide: list[str] = []

    for index, chunk in enumerate(chunks):
        meta = chunk.get("metadata") or {}
        first, last = meta.get("page"), meta.get("page_end")
        body = chunk_stream(chunk)
        if not body:
            continue
        if first is None or last is None:
            loose.append(f"chunk {index}: no page anchor")
            continue
        if body not in _span(streams, first, last):
            loose.append(f"chunk {index}: text is not inside pages {first}-{last}")
            continue
        if last > first:
            if body in _span(streams, first, last - 1):
                wide.append(f"chunk {index}: fits in pages {first}-{last - 1}, claims {last}")
            elif body in _span(streams, first + 1, last):
                wide.append(f"chunk {index}: fits in pages {first + 1}-{last}, claims {first}")

    return [
        Check("anchor_containment", not loose, "; ".join(loose[:3])),
        Check("anchor_tightness", not wide, "; ".join(wide[:3])),
    ]


def check_fixture(record: dict, *, ocr: bool) -> dict:
    from app.rag.chunker import chunk_pages
    from app.rag.parser import parse_pdf
    from tests.fixtures import pdfs

    name = record["fixture"]
    checks: list[Check] = []
    recall: list[dict] = []
    data = getattr(pdfs, name)()

    if record.get("outcome") == "error":
        try:
            parse_pdf(data, f"{name}.pdf")
        except Exception as exc:
            checks.append(Check("raises", True, type(exc).__name__))
            checks.append(Check(
                "error_type",
                type(exc).__name__ == record["error_type"],
                f"{type(exc).__name__} (expected {record['error_type']})",
            ))
            checks.append(Check(
                "error_message",
                record["error_contains"].lower() in str(exc).lower(),
                str(exc)[:120],
            ))
        else:
            checks.append(Check("raises", False, "parsed instead of raising"))
        return _summarise(record, checks, recall, ocr_branch=False)

    try:
        pages = parse_pdf(data, f"{name}.pdf")
    except Exception as exc:
        checks.append(Check("parses", False, f"{type(exc).__name__}: {exc}"))
        return _summarise(record, checks, recall, ocr_branch=False)

    checks.append(Check("parses", True))

    ocr_branch = bool(record.get("ocr")) and ocr
    expected_status = record["ocr"]["page_status"] if ocr_branch else record["page_status"]
    expected_empty = [] if ocr_branch else record.get("empty_pages", [])

    checks.append(Check(
        "page_count", len(pages) == record["pages"],
        f"{len(pages)} pages (expected {record['pages']})",
    ))
    actual_status = [page["status"] for page in pages]
    checks.append(Check(
        "page_status", actual_status == expected_status,
        f"{actual_status} (expected {expected_status})",
    ))
    actual_empty = [p["page"] for p in pages if not (p.get("text") or "").strip()]
    checks.append(Check(
        "empty_pages", actual_empty == expected_empty,
        f"{actual_empty} (expected {expected_empty})",
    ))
    checks.extend(_structural_checks(pages))

    if ocr_branch:
        minimum = record["ocr"].get("min_chars", 1)
        short = [p["page"] for p in pages if p["status"] == "ocr" and len(p["text"]) < minimum]
        checks.append(Check("ocr_text", not short, f"pages under {minimum} chars: {short}"))

    by_page = {page["page"]: page for page in pages}

    for page_number, heading in record.get("headings", []):
        lines = (by_page.get(page_number, {}).get("text") or "").splitlines()
        checks.append(Check(
            f"heading p{page_number} {heading!r}", heading in lines,
            "not a line of that page",
        ))

    for page_number, needle in record.get("contains", []):
        text = by_page.get(page_number, {}).get("text") or ""
        checks.append(Check(f"contains p{page_number} {needle[:32]!r}", needle in text))

    whole = "\n".join(page.get("text") or "" for page in pages)
    for needle in record.get("absent", []):
        checks.append(Check(f"absent {needle!r}", needle not in whole, "still in the text"))

    for page_number, needle in record.get("once", []):
        count = (by_page.get(page_number, {}).get("text") or "").count(needle)
        checks.append(Check(
            f"once p{page_number} {needle!r}", count == 1,
            f"appears {count} times — a table emitted twice is a table read twice",
        ))

    expected_tables = record.get("tables", [])
    if "table_count" in record:
        counted = sum(p["metadata"].get("table_count", 0) for p in pages)
        checks.append(Check(
            "table_count", counted == record["table_count"],
            f"{counted} detected (expected {record['table_count']})",
        ))

    for index, table in enumerate(expected_tables):
        page_number = table["page"]
        rendered = pipe_tables(by_page.get(page_number, {}).get("text") or "")
        matched = any(grid_matches(table["grid"], grid) for grid in rendered)
        best = max(
            (cell_recall(table["grid"], grid) for grid in rendered),
            default=(0, sum(1 for row in table["grid"] for c in row if c)),
        )
        recall.append({
            "page": page_number, "found": best[0], "expected": best[1],
            "tables_on_page": len(rendered),
        })
        checks.append(Check(
            f"table p{page_number}#{index}", matched,
            f"cell recall {best[0]}/{best[1]} across {len(rendered)} rendered table(s)"
            + ("" if matched else " — grid did not align"),
        ))

    spec = record.get("chunking") or {}
    chunks = chunk_pages(
        pages,
        chunk_size=spec.get("chunk_size", 2000),
        chunk_overlap=spec.get("chunk_overlap", 200),
        source_id=f"eval-{name}",
    )
    if "min_chunks" in spec:
        checks.append(Check(
            "chunk_count", len(chunks) >= spec["min_chunks"],
            f"{len(chunks)} chunks (expected at least {spec['min_chunks']})",
        ))
    checks.extend(anchor_checks(pages, chunks))

    return _summarise(record, checks, recall, ocr_branch=ocr_branch)


def _structural_checks(pages: list[dict]) -> list[Check]:
    numbering = [page["page"] for page in pages] == list(range(1, len(pages) + 1))
    metadata_agrees = all(
        page["metadata"].get("page") == page["page"]
        and page["metadata"].get("status") == page["status"]
        and page["metadata"].get("total_pages") == len(pages)
        for page in pages
    )
    text_matches_status = all(
        bool((page.get("text") or "").strip()) == (page["status"] in ("ok", "ocr"))
        for page in pages
    )
    return [
        Check("page_numbering", numbering, "one record per page, 1-based, in order"),
        Check("metadata_agrees", metadata_agrees, "metadata disagrees with the record"),
        Check("status_matches_text", text_matches_status, "a status that contradicts the text"),
    ]


def _summarise(record: dict, checks: list[Check], recall: list[dict], *, ocr_branch: bool) -> dict:
    failures = [f"{c.name}: {c.detail}" if c.detail else c.name for c in checks if not c.passed]
    return {
        "fixture": record["fixture"],
        "tier": record.get("tier", REGRESSION),
        "checks": len(checks),
        "passed": sum(1 for c in checks if c.passed),
        "failures": failures,
        "ocr_branch": ocr_branch,
        "table_recall": recall,
        "detail": [{"name": c.name, "passed": c.passed, "detail": c.detail} for c in checks],
    }


def run_extraction(records: list[dict]) -> dict:
    import fitz

    from app.rag.parser import ocr_available

    ocr = ocr_available()
    started = time.time()
    results = [check_fixture(record, ocr=ocr) for record in records]

    def tier(name: str) -> dict:
        rows = [r for r in results if r["tier"] == name]
        return {
            "fixtures": len(rows),
            "fixtures_clean": sum(1 for r in rows if not r["failures"]),
            "checks": sum(r["checks"] for r in rows),
            "checks_passed": sum(r["passed"] for r in rows),
            "failed": [r["fixture"] for r in rows if r["failures"]],
        }

    found = sum(r["found"] for res in results for r in res["table_recall"])
    wanted = sum(r["expected"] for res in results for r in res["table_recall"])

    return {
        "ocr_available": ocr,
        "pymupdf": fitz.__doc__.strip().splitlines()[0] if fitz.__doc__ else "unknown",
        "wall_seconds": round(time.time() - started, 2),
        "fixtures": results,
        "regression": tier(REGRESSION),
        "documentation": tier(DOCUMENTATION),
        "table_cell_recall": {"found": found, "expected": wanted},
        "caveats": _extraction_caveats(results),
    }


def _extraction_caveats(results: list[dict]) -> list[str]:
    return [
        f"{len(results)} fixtures, all generated by PyMuPDF — the library that "
        "parses them. Nothing here proves the parser survives another producer's "
        "output; a corpus of real customer documents kept outside the repository "
        "is what would.",
        "No fixture has a borderless table, a column-spanning header, or a table "
        "continued across a page break. Those are where rendering "
        "degrades, and this corpus does not measure them.",
        "The table criterion compares cell text position by position. It passes a "
        "table whose surrounding prose was lost, and it says nothing about where "
        "on the page the table was.",
        "Heading detection is measured on documents with two type sizes. A "
        "document with one size, or with six, is a different problem.",
    ]


def wilson_interval(successes: int, total: int, z: float = 1.96) -> tuple[float, float]:
    if total <= 0:
        return (0.0, 0.0)
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / denominator
    return (max(0.0, centre - margin), min(1.0, centre + margin))


def rate(successes: int, total: int) -> dict:
    low, high = wilson_interval(successes, total)
    return {
        "n": total,
        "count": successes,
        "rate": round(successes / total, 3) if total else 0.0,
        "ci95": [round(low, 3), round(high, 3)],
    }


def spread(values: list[float]) -> float:
    return round(max(values) - min(values), 3) if values else 0.0


@dataclass
class QARun:
    index: int
    candidates: int = 0
    malformed: int = 0
    unresolved: int = 0
    pii: int = 0
    ungrounded: int = 0
    low_confidence: int = 0
    duplicate: int = 0
    survived: int = 0
    judge_calls: int = 0
    completions: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    embed_calls: int = 0
    facts_covered: list[str] = field(default_factory=list)
    leaks: list[str] = field(default_factory=list)
    pairs: list[dict] = field(default_factory=list)

    @property
    def reached_gate(self) -> int:
        return self.candidates - self.unresolved - self.pii

    @property
    def grounded_rate(self) -> float:
        return (self.reached_gate - self.ungrounded) / max(1, self.reached_gate)


def plan_qa(cases: list[dict], repeats: int) -> dict:
    from app.core.knowledge import qa_candidates, qa_generation

    rows = []
    for case in cases:
        chunks = _chunks_for(case)
        selected = qa_generation.sample_chunks(chunks, qa_generation.CHUNKS_PER_CALL * qa_generation.MAX_CALLS_PER_SOURCE)
        batches = min(
            math.ceil(len(selected) / qa_generation.CHUNKS_PER_CALL) if selected else 0,
            qa_generation.MAX_CALLS_PER_SOURCE,
        )
        rows.append({
            "id": case["id"], "chunks": len(chunks), "read": len(selected), "calls": batches,
        })

    calls = sum(row["calls"] for row in rows)
    return {
        "sources": rows,
        "repeats": repeats,
        "completions": calls * repeats,
        "max_pairs": calls * qa_candidates.MAX_PAIRS_PER_CALL * repeats,
        "max_judge_calls": calls * qa_candidates.MAX_PAIRS_PER_CALL * repeats,
        "embed_calls": len(cases) * repeats,
        "call_ceiling_per_source": qa_generation.MAX_CALLS_PER_SOURCE,
    }


def _chunks_for(case: dict) -> list:
    import uuid

    from app.db.models import Document
    from app.rag.chunker import chunk_pages
    from app.rag.parser import parse_text

    pages = parse_text(case["text"], case["title"])
    if not pages:
        return []

    source_id = uuid.uuid5(uuid.NAMESPACE_URL, f"eval:{case['id']}")
    return [
        Document(
            id=uuid.uuid4(),
            title=case["title"],
            content=chunk["text"],
            chunk_index=index,
            parent_doc_id=source_id,
            metadata_=chunk["metadata"],
        )
        for index, chunk in enumerate(chunk_pages(pages, source_id=str(source_id)))
    ]


async def _abstaining_judge(answer: str, sources: list[dict]) -> None:
    return None


async def run_qa(
    cases: list[dict],
    *,
    repeats: int,
    delay_ms: int,
    judge: bool,
    replay: dict | None,
    transcript: list | None,
) -> dict:
    """Calls production's gates in production's order (PII, grounding, confidence, duplication), writing no rows."""
    from app.core.knowledge import qa_candidates, qa_generation, qa_grounding
    from app.llm.completion import async_chat_completion_with_usage
    from app.rag.embeddings import embed_texts

    runs: list[QARun] = []
    all_facts = {f"{case['id']}:{fact['id']}" for case in cases for fact in case.get("facts", [])}

    for index in range(1, repeats + 1):
        run = QARun(index=index)
        accepted: list[tuple[str, list[float]]] = []

        for case in cases:
            chunks = _chunks_for(case)
            selected = qa_generation.sample_chunks(chunks, qa_generation.CHUNKS_PER_CALL * qa_generation.MAX_CALLS_PER_SOURCE)
            batches = [
                selected[i:i + qa_generation.CHUNKS_PER_CALL]
                for i in range(0, len(selected), qa_generation.CHUNKS_PER_CALL)
            ][:qa_generation.MAX_CALLS_PER_SOURCE]

            survivors: list[dict] = []

            for batch_number, batch in enumerate(batches):
                passages, labels = qa_candidates.render_passages(batch)
                key = f"{index}:{case['id']}:{batch_number}"

                if replay is not None:
                    raw = replay.get(key)
                    if raw is None:
                        raise SystemExit(f"the transcript has no reply for {key}")
                else:
                    if delay_ms and run.completions:
                        await asyncio.sleep(delay_ms / 1000.0)
                    result = await async_chat_completion_with_usage(
                        messages=qa_candidates.build_generation_messages(
                            passages, document_title=case["title"],
                        ),
                        temperature=0.2,
                        max_tokens=qa_generation.GENERATION_MAX_TOKENS,
                    )
                    raw = result.text
                    run.prompt_tokens += result.prompt_tokens
                    run.completion_tokens += result.completion_tokens
                    run.completions += 1
                    if transcript is not None:
                        transcript.append({"key": key, "raw": raw})

                candidates, parse_rejections = qa_candidates._parse_pairs(raw, labels)
                run.malformed += len(parse_rejections)
                by_id = {str(chunk.id): chunk for chunk in batch}

                for candidate in candidates:
                    run.candidates += 1
                    cited = [by_id[cid] for cid in candidate.chunk_ids if cid in by_id]
                    if not cited:
                        run.unresolved += 1
                        continue

                    if qa_generation._find_pii(qa_generation._as_pii_candidate(candidate)) is not None:
                        run.pii += 1
                        continue

                    verdict = await qa_grounding.gate(
                        candidate.answer, cited,
                        judge=None if judge else _abstaining_judge,
                    )
                    passed, grounded_confidence, reason = verdict
                    if judge:
                        run.judge_calls += int(
                            await _was_judged(candidate.answer, cited, qa_grounding)
                        )
                    if not passed:
                        run.ungrounded += 1
                        continue

                    confidence = min(candidate.confidence, grounded_confidence)
                    if confidence < qa_generation.MIN_CONFIDENCE:
                        run.low_confidence += 1
                        continue

                    survivors.append({
                        "case": case["id"],
                        "question": candidate.question,
                        "answer": candidate.answer,
                        "confidence": round(confidence, 3),
                        "reason": reason,
                    })

            if not survivors:
                continue

            vectors = await embed_texts([s["question"] for s in survivors])
            run.embed_calls += 1

            for survivor, vector in zip(survivors, vectors):
                if any(
                    qa_generation._cosine(vector, seen) >= qa_generation.DUPLICATE_SIMILARITY
                    for _, seen in accepted
                ):
                    run.duplicate += 1
                    continue
                accepted.append((survivor["question"], vector))
                run.survived += 1
                run.pairs.append(survivor)
                for fact in case.get("facts", []):
                    if _covers(survivor["answer"], fact):
                        run.facts_covered.append(f"{case['id']}:{fact['id']}")

        run.leaks = await _leak_checks(run, accepted)
        runs.append(run)

    return _score_runs(runs, all_facts, judge=judge, replayed=replay is not None)


async def _was_judged(answer: str, cited: list, qa) -> bool:
    from app.core.agent.groundedness import verify_groundedness

    cheap = await verify_groundedness(
        answer, [qa.as_source(c) for c in cited], judge=_abstaining_judge,
    )
    return cheap.details.get("tier") == "judge"


def _covers(answer: str, fact: dict) -> bool:
    lowered = re.sub(r"\s+", " ", answer).casefold()
    return all(re.sub(r"\s+", " ", token).casefold() in lowered for token in fact["tokens"])


async def _leak_checks(run: QARun, accepted: list[tuple[str, list[float]]]) -> list[str]:
    """Re-checks invariants on the survivors; these fail the run, since a broken filter yields a plausible queue."""
    from app.core.knowledge import qa_candidates, qa_generation

    leaks = []
    for pair in run.pairs:
        candidate = qa_candidates.QACandidate(
            question=pair["question"], answer=pair["answer"],
            chunk_ids=(), confidence=pair["confidence"],
        )
        if qa_generation._find_pii(qa_generation._as_pii_candidate(candidate)) is not None:
            leaks.append(f"PII survived: {pair['question'][:60]!r}")
    for i in range(len(accepted)):
        for j in range(i + 1, len(accepted)):
            if qa_generation._cosine(accepted[i][1], accepted[j][1]) >= qa_generation.DUPLICATE_SIMILARITY:
                leaks.append(f"duplicate survived: {accepted[j][0][:60]!r}")
    return leaks


def _score_runs(runs: list[QARun], all_facts: set[str], *, judge: bool, replayed: bool) -> dict:
    candidates = sum(r.candidates for r in runs)
    pii = sum(r.pii for r in runs)
    ungrounded = sum(r.ungrounded for r in runs)
    low_confidence = sum(r.low_confidence for r in runs)
    duplicate = sum(r.duplicate for r in runs)
    reached_gate = sum(r.reached_gate for r in runs)
    reached_dedup = reached_gate - ungrounded - low_confidence
    covered = {fact for run in runs for fact in run.facts_covered}

    return {
        "runs": len(runs),
        "judge": judge,
        "replayed": replayed,
        "per_run": [
            {
                "run": r.index, "candidates": r.candidates, "malformed": r.malformed,
                "unresolved": r.unresolved, "pii": r.pii, "ungrounded": r.ungrounded,
                "low_confidence": r.low_confidence, "duplicate": r.duplicate,
                "survived": r.survived, "grounded_rate": round(r.grounded_rate, 3),
                "leaks": r.leaks,
            }
            for r in runs
        ],
        "pooled": {
            "candidates": candidates,
            "grounded": rate(reached_gate - ungrounded, reached_gate),
            "pii_free": rate(candidates - pii, candidates),
            "non_duplicate": rate(reached_dedup - duplicate, reached_dedup),
            "survived": rate(sum(r.survived for r in runs), candidates),
        },
        "spread": {
            "grounded_rate": spread([r.grounded_rate for r in runs]),
            "survival_rate": spread([r.survived / max(1, r.candidates) for r in runs]),
        },
        "coverage": {
            "covered": len(covered), "known": len(all_facts),
            "missed": sorted(all_facts - covered),
        },
        "invariants": {
            "leaks": [leak for run in runs for leak in run.leaks],
            "held": not any(run.leaks for run in runs),
        },
        "cost": {
            "completions": sum(r.completions for r in runs),
            "judge_calls": sum(r.judge_calls for r in runs),
            "embed_calls": sum(r.embed_calls for r in runs),
            "prompt_tokens": sum(r.prompt_tokens for r in runs),
            "completion_tokens": sum(r.completion_tokens for r in runs),
        },
        "caveats": _qa_caveats(candidates, len(runs)),
    }


def _qa_caveats(candidates: int, runs: int) -> list[str]:
    low, high = wilson_interval(int(candidates * 0.9), max(candidates, 1))
    return [
        f"{candidates} pairs over {runs} run(s). At this n a rate near 0.9 carries "
        f"a 95% interval of about ±{round((high - low) / 2 * 100)} points — two runs "
        "that differ by less than that differ by nothing.",
        "Three documents from one fictional company, written by the author of the "
        "eval. They are dense in numbers, which is the easiest case for the "
        "deterministic half of the groundedness gate; a document of prose "
        "commitments would score differently.",
        "The generator's temperature is production's (0.2), not 0. This measures "
        "the configuration that ships, and it is why repeats exist.",
        "Grounding here is judged against the passages the model was shown, which "
        "is generation's question. Whether an approved pair still resolves after a "
        "re-index is `reground_source_pairs`, and is not measured here.",
        "The database-side filters — the 20-pair queue cap, dedup against pairs "
        "already stored, the approval gate — are integration-tested, not measured "
        "here. This eval never writes a row.",
    ]


def report_extraction(result: dict) -> None:
    print()
    print(f"extraction — {len(result['fixtures'])} fixtures · "
          f"OCR {'available' if result['ocr_available'] else 'absent'} · "
          f"{result['wall_seconds']}s")
    print(f"  {'fixture':<22}{'tier':<15}{'checks':>8}   result")
    for row in result["fixtures"]:
        verdict = "ok" if not row["failures"] else f"FAILED ({len(row['failures'])})"
        print(f"  {row['fixture']:<22}{row['tier']:<15}"
              f"{row['passed']:>4}/{row['checks']:<3}   {verdict}")
        for failure in row["failures"]:
            print(f"      · {failure}")

    for name in (REGRESSION, DOCUMENTATION):
        tier = result[name]
        suffix = "" if name == REGRESSION else "   (reported, never gates)"
        print(f"  {name:<15}{tier['checks_passed']}/{tier['checks']} checks · "
              f"{tier['fixtures_clean']}/{tier['fixtures']} fixtures clean{suffix}")

    recall = result["table_cell_recall"]
    if recall["expected"]:
        print(f"  table cell recall  {recall['found']}/{recall['expected']} cells "
              "(diagnostic: high recall with a failed grid is a column shift)")
    print()
    print("  what this cannot tell you:")
    for line in result["caveats"]:
        print(f"    - {line}")


def report_qa(result: dict) -> None:
    pooled = result["pooled"]
    print()
    print(f"q&a generation — {result['runs']} run(s), {pooled['candidates']} candidate pairs"
          f"{' · replayed transcript' if result['replayed'] else ''}"
          f"{'' if result['judge'] else ' · deterministic tier only'}")
    print(f"  {'run':<6}{'cands':>7}{'unres':>7}{'pii':>6}{'ungrnd':>8}{'lowconf':>9}"
          f"{'dup':>6}{'survived':>10}{'grounded':>10}")
    for row in result["per_run"]:
        print(f"  {row['run']:<6}{row['candidates']:>7}{row['unresolved']:>7}{row['pii']:>6}"
              f"{row['ungrounded']:>8}{row['low_confidence']:>9}{row['duplicate']:>6}"
              f"{row['survived']:>10}{row['grounded_rate']:>10.2f}")

    for name in ("grounded", "pii_free", "non_duplicate", "survived"):
        metric = pooled[name]
        print(f"  {name:<16}{metric['rate']:.2f}  "
              f"[{metric['ci95'][0]:.2f}, {metric['ci95'][1]:.2f}]  n={metric['n']}")
    print(f"  spread across runs   grounded {result['spread']['grounded_rate']:.2f} · "
          f"survival {result['spread']['survival_rate']:.2f}")

    coverage = result["coverage"]
    print(f"  fact coverage        {coverage['covered']}/{coverage['known']} known facts"
          + (f" · missed {', '.join(coverage['missed'][:6])}" if coverage["missed"] else ""))

    invariants = result["invariants"]
    print(f"  invariants           {'held' if invariants['held'] else 'VIOLATED'}"
          f" — {len(invariants['leaks'])} leak(s)")
    for leak in invariants["leaks"]:
        print(f"      · {leak}")

    cost = result["cost"]
    print(f"  cost                 {cost['completions']} completions · "
          f"{cost['judge_calls']} judge calls · {cost['embed_calls']} embed calls · "
          f"{cost['prompt_tokens']}+{cost['completion_tokens']} tokens")
    print()
    print("  what this cannot tell you:")
    for line in result["caveats"]:
        print(f"    - {line}")


def report_plan(plan: dict) -> None:
    print()
    print(f"q&a dry run — what {plan['repeats']} repeat(s) would cost")
    print(f"  {'source':<26}{'chunks':>8}{'read':>7}{'calls':>7}")
    for row in plan["sources"]:
        print(f"  {row['id']:<26}{row['chunks']:>8}{row['read']:>7}{row['calls']:>7}")
    print(f"  ceiling per source   {plan['call_ceiling_per_source']} completions "
          "(qa.MAX_CALLS_PER_SOURCE)")
    print(f"  completions          {plan['completions']}")
    print(f"  judge calls          0-{plan['max_judge_calls']} "
          "(only pairs in the uncertain band cost one)")
    print(f"  embedding calls      {plan['embed_calls']}")
    print(f"  pairs                0-{plan['max_pairs']}")


def exit_code(extraction: dict | None, qa_result: dict | None) -> int:
    """Fails only on a regression-tier extraction fixture or a Q&A invariant, never on a rate or documentation fixture."""
    if extraction and extraction[REGRESSION]["failed"]:
        return 1
    if qa_result and not qa_result["invariants"]["held"]:
        return 1
    return 0


def write_scorecard(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nwrote {path}")


def _scorecard_path(extraction: bool, qa_half: bool) -> Path:
    stem = "ingestion" if extraction and qa_half else ("ingestion-extraction" if extraction else "ingestion-qa")
    return RESULTS / f"{date.today().isoformat()}-{stem}.json"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ingestion_eval.py",
        description=(
            "Score PDF extraction against a fixture corpus, and Q&A "
            "generation against documents with known content."
        ),
        epilog=(
            "The extraction half needs no provider and runs in CI. The Q&A half "
            "spends model calls and does not. Use --dry-run to see the bill first."
        ),
    )
    parser.add_argument("--extraction-only", action="store_true",
                        help="Score extraction. No provider, no database, no network.")
    parser.add_argument("--qa-only", action="store_true",
                        help="Score Q&A generation. Needs a model.")
    parser.add_argument("--expected", type=Path, default=DEFAULT_EXPECTED,
                        help="Extraction corpus (default: eval/extraction_expected.jsonl)")
    parser.add_argument("--qa-cases", type=Path, default=DEFAULT_QA_CASES,
                        help="Q&A corpus (default: eval/archive/qa_eval.jsonl, local only)")
    parser.add_argument("--repeats", type=int, default=3,
                        help="Q&A passes over the corpus. More than one because a "
                             "single generation run is a sample, not a rate.")
    parser.add_argument("--delay-ms", type=int, default=400,
                        help="Pause between generation calls. Pacing: a 429 retried "
                             "mid-run makes the measurement non-reproducible.")
    parser.add_argument("--no-judge", action="store_true",
                        help="Score groundedness on the deterministic tier only — no "
                             "judge calls. Cheaper, and strictly harsher.")
    parser.add_argument("--dry-run", action="store_true",
                        help="Print what the Q&A half would cost and stop.")
    parser.add_argument("--transcript", type=Path, default=None,
                        help="Write every model reply here, so a scoring change can "
                             "later be measured against fixed generations.")
    parser.add_argument("--replay", type=Path, default=None,
                        help="Score a saved transcript instead of generating. No "
                             "generation calls; grounding and embedding still run.")
    parser.add_argument("--out", type=Path, default=None,
                        help="Scorecard path (default: eval/results/"
                             "<date>-ingestion*.json)")
    parser.add_argument("--no-scorecard", action="store_true",
                        help="Do not write a scorecard. What CI passes.")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if args.extraction_only and args.qa_only:
        raise SystemExit("--extraction-only and --qa-only are mutually exclusive")

    do_extraction = not args.qa_only
    do_qa = not args.extraction_only

    extraction = None
    qa_result = None

    if do_extraction:
        records = load_corpus(args.expected)
        print(f"{len(records)} fixtures from {args.expected}")
        extraction = run_extraction(records)
        report_extraction(extraction)

    if do_qa:
        cases = load_corpus(args.qa_cases)
        print(f"\n{len(cases)} source documents from {args.qa_cases}")
        plan = plan_qa(cases, args.repeats)
        if args.dry_run:
            report_plan(plan)
            raise SystemExit(exit_code(extraction, None))

        replay = None
        if args.replay:
            replay = {row["key"]: row["raw"] for row in json.loads(args.replay.read_text())}
        transcript: list | None = [] if args.transcript else None

        report_plan(plan)
        qa_result = asyncio.run(run_qa(
            cases,
            repeats=args.repeats,
            delay_ms=args.delay_ms,
            judge=not args.no_judge,
            replay=replay,
            transcript=transcript,
        ))
        report_qa(qa_result)
        if args.transcript and transcript is not None:
            args.transcript.parent.mkdir(parents=True, exist_ok=True)
            args.transcript.write_text(json.dumps(transcript, indent=2, ensure_ascii=False))
            print(f"\nwrote {args.transcript}")

    if not args.no_scorecard:
        write_scorecard(
            args.out or _scorecard_path(do_extraction, do_qa),
            {
                "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "extraction": extraction,
                "qa": qa_result,
            },
        )

    raise SystemExit(exit_code(extraction, qa_result))


if __name__ == "__main__":
    main()
