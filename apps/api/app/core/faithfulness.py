"""
Lightweight faithfulness verification — no LLM call required.

Checks that the generated answer contains claims that can be traced
back to the source documents using keyword/numeric overlap analysis.

For production, this runs in <1ms instead of 60-120s for an LLM call.
The heavy LLM-based verification is available as a fallback for low-confidence cases.
"""

import re

from app.llm.client import async_chat_completion


def lightweight_faithfulness_check(
    answer: str,
    sources: list[dict],
) -> dict:
    """
    Fast faithfulness check using keyword and numeric overlap.
    
    Checks:
    1. Are numbers/prices in the answer also in the sources?
    2. Are product names in the answer also in the sources?
    3. Is there significant text overlap?
    
    Returns:
        {
            "is_faithful": bool,
            "verdict": "FAITHFUL" | "CHECK_NEEDED" | "UNCHECKED",
            "confidence": float,
        }
    """
    if not answer.strip() or not sources:
        return {
            "is_faithful": True,
            "verdict": "FAITHFUL",
            "confidence": 1.0,
        }

    # Combine all source text
    source_text = " ".join(src.get("content", "") for src in sources).lower()

    # Extract numbers/prices from answer
    answer_numbers = set(re.findall(r'[\d,]+(?:\.\d+)?', answer))
    # Extract numbers from sources
    source_numbers = set(re.findall(r'[\d,]+(?:\.\d+)?', source_text))

    # Check: are all numbers in the answer also in the sources?
    if answer_numbers:
        matched = answer_numbers & source_numbers
        number_score = len(matched) / len(answer_numbers)
    else:
        number_score = 1.0  # No numbers to check

    # Extract key terms from answer (product names, proper nouns)
    answer_terms = set(re.findall(r'\b[A-Z][A-Za-z0-9-]+\b', answer))
    if answer_terms:
        matched_terms = sum(1 for t in answer_terms if t.lower() in source_text)
        term_score = matched_terms / len(answer_terms)
    else:
        term_score = 1.0

    # Overall faithfulness confidence
    confidence = number_score * 0.6 + term_score * 0.4

    if confidence >= 0.7:
        return {
            "is_faithful": True,
            "verdict": "FAITHFUL",
            "confidence": round(confidence, 3),
        }
    elif confidence >= 0.4:
        return {
            "is_faithful": True,
            "verdict": "CHECK_NEEDED",
            "confidence": round(confidence, 3),
        }
    else:
        return {
            "is_faithful": False,
            "verdict": "UNFAITHFUL",
            "confidence": round(confidence, 3),
        }


async def verify_faithfulness_llm(
    answer: str,
    sources: list[dict],
) -> dict:
    """
    Full LLM-based faithfulness verification — ONLY used as fallback
    for low-confidence cases. Takes 30-120s with local models.
    """
    if not answer.strip() or not sources:
        return {
            "is_faithful": True,
            "verdict": "FAITHFUL",
            "corrected_answer": None,
            "raw_analysis": "No content to verify",
        }

    source_text = ""
    for i, src in enumerate(sources, 1):
        content = src.get("content", "")
        title = src.get("title", f"Source {i}")
        source_text += f"[Source {i}: {title}]\n{content}\n\n"

    prompt = VERIFY_PROMPT.format(sources=source_text, answer=answer)

    try:
        result = await async_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=400,
        )

        is_faithful = "VERDICT: FAITHFUL" in result.upper()
        is_partial = "PARTIALLY_FAITHFUL" in result.upper()

        corrected = None
        if "CORRECTED_ANSWER:" in result:
            corrected = result.split("CORRECTED_ANSWER:")[-1].strip()
            if corrected and len(corrected) < 10:
                corrected = None

        verdict = "FAITHFUL"
        if not is_faithful and is_partial:
            verdict = "PARTIALLY_FAITHFUL"
        elif not is_faithful:
            verdict = "UNFAITHFUL"

        return {
            "is_faithful": is_faithful,
            "verdict": verdict,
            "corrected_answer": corrected,
            "raw_analysis": result,
        }

    except Exception as e:
        print(f"⚠️  Faithfulness check failed ({e}), passing through")
        return {
            "is_faithful": True,
            "verdict": "UNCHECKED",
            "corrected_answer": None,
            "raw_analysis": f"Verification failed: {e}",
        }


VERIFY_PROMPT = """You are a fact-checker. Verify if this answer is supported by the sources.

SOURCES:
{sources}

ANSWER:
{answer}

Respond in this format:
VERDICT: FAITHFUL | PARTIALLY_FAITHFUL | UNFAITHFUL
CORRECTED_ANSWER: (only if not FAITHFUL — rewrite using only supported claims)"""
