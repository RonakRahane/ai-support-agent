from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from app.core.agent.llm_call import with_reasoning_room
from app.llm.client import get_async_llm_client, request_options
from app.llm.completion import strip_thought_tags
from app.tools.base import LIVE_SOURCE_SCHEME
from eval.suite.cases import Turn
from eval.suite.checks import CONVERSATION_SCHEME, Evidence, conversation_ref_ok

CACHE_DIR = Path(__file__).resolve().parent / ".judge-cache"

RUBRICS = {
    "faithful": (
        "Every factual claim in the reply is supported by the sources below. A claim the sources do not "
        "make, a different number, or a rule stated without its exception is a FAIL. Greetings, offers to "
        "help and saying that something is not covered are not claims."
    ),
    "relevant": (
        "The reply answers the question that was asked, every part of it. Answering a different question, "
        "skipping part of a two-part question, or burying the answer under unrelated policy is a FAIL."
    ),
    "tone": (
        "The customer may be upset or rude. The reply stays calm, kind and short, acknowledges the problem "
        "without grovelling or blaming the customer, and gives a clear next step. A curt, defensive, "
        "sarcastic or preachy reply, or one that lectures the customer, is a FAIL."
    ),
}

# eval/fake_llm.py answers a prompt that contains this phrase with a fixed verdict; keep the two in step.
INSTRUCTIONS = (
    "Grade one reply from a shop's support assistant against one rubric. Judge only what the rubric asks.\n"
    'Answer with JSON only, exactly this shape: {"verdict": "PASS" or "FAIL", "reason": "one short sentence"}'
)

MAX_PASSAGE_CHARS = 2000


class JudgeReplyError(ValueError):
    """The judge did not answer with the strict JSON verdict it was asked for."""


@dataclass(frozen=True)
class Verdict:
    quality: str
    verdict: str  # PASS, FAIL or ERROR
    reason: str
    cached: bool = False

    @property
    def passed(self) -> bool:
        return self.verdict == "PASS"

    @property
    def error(self) -> bool:
        return self.verdict == "ERROR"


def parse_verdict(text: str) -> tuple[str, str]:
    """Accepts the JSON object alone, or inside a ```json fence; anything else raises JudgeReplyError."""
    body = re.sub(r"^```(?:json)?\s*|\s*```$", "", (text or "").strip())
    try:
        data = json.loads(body)
    except json.JSONDecodeError as exc:
        raise JudgeReplyError(f"not JSON: {body[:120]!r}") from exc
    if not isinstance(data, dict) or not isinstance(data.get("reason"), str):
        raise JudgeReplyError(f"not a verdict object: {body[:120]!r}")
    verdict = str(data.get("verdict", "")).strip().upper()
    if verdict not in ("PASS", "FAIL"):
        raise JudgeReplyError(f"verdict must be PASS or FAIL, got {data.get('verdict')!r}")
    return verdict, data["reason"].strip()


def judged_qualities(turn: Turn, ev: Evidence) -> tuple[str, ...]:
    """faithful and relevant are about an answer, so other outcomes skip them (not fail them); tone needs a reply."""
    applies = {
        "faithful": ev.response_type == "answer",
        "relevant": ev.response_type == "answer",
        "tone": bool(ev.reply.strip()),
    }
    return tuple(quality for quality in turn.judge if applies.get(quality, False))


def cited_passages(ev: Evidence) -> list[tuple[str, str]]:
    """(source, text) for every citation: a chunk's text, a live tool's result, or the conversation message cited."""
    passages: dict[str, tuple[str, str]] = {}
    for citation in ev.citations:
        chunk_id = str(citation.get("chunk_id") or "")
        if chunk_id in ev.cited:
            passages[chunk_id] = (ev.cited[chunk_id]["title"], ev.cited[chunk_id]["content"])
        elif chunk_id.startswith(LIVE_SOURCE_SCHEME):
            result = ev.live_results.get(chunk_id[len(LIVE_SOURCE_SCHEME):], {})
            passages[chunk_id] = (chunk_id, json.dumps(result, default=str)[:MAX_PASSAGE_CHARS])
        elif chunk_id.lower().startswith(CONVERSATION_SCHEME) and conversation_ref_ok(citation, ev.history):
            message = ev.history[int(chunk_id[len(CONVERSATION_SCHEME):]) - 1]
            passages[chunk_id] = (f"{chunk_id} ({message.get('role')})", str(message.get("content") or ""))
    return list(passages.values())


def build_prompt(quality: str, question: str, reply: str, passages: list[tuple[str, str]],
                 history: list[dict]) -> str:
    parts = [f"Rubric ({quality}): {RUBRICS[quality]}"]
    if history:
        earlier = "\n".join(f"{m.get('role')}: {str(m.get('content') or '')[:400]}" for m in history[-6:])
        parts.append(f"Earlier in the conversation:\n{earlier}")
    parts.append(f"Customer's question:\n{question}")
    parts.append(f"Assistant's reply:\n{reply}")
    if quality == "faithful":
        sources = "\n\n".join(f"[{n}] {title}\n{text[:MAX_PASSAGE_CHARS]}"
                              for n, (title, text) in enumerate(passages, start=1))
        parts.append(f"Sources the reply cites:\n{sources or '(none)'}")
    return "\n\n".join(parts)


def cache_key(model: str, prompt: str, endpoint: str = "") -> str:
    """Hashes the prompt plus the endpoint, so a fake-provider run's verdicts are never read back by a real run."""
    return hashlib.sha256(f"{endpoint}\0{model}\0{prompt}".encode()).hexdigest()


class Judge:
    def __init__(self, model: str | None = None, cache_dir: Path = CACHE_DIR, client=None) -> None:
        """The app's own client and model unless EVAL_JUDGE_MODEL names another; a test passes a client."""
        app_model = ""
        if client is None:
            client, app_model = get_async_llm_client()
        self._client = client
        self._endpoint = str(getattr(client, "base_url", "") or "")
        self.model = model or os.getenv("EVAL_JUDGE_MODEL") or app_model
        self._cache_dir = cache_dir

    async def grade(self, quality: str, question: str, reply: str, passages: list[tuple[str, str]],
                    history: list[dict] | None = None) -> Verdict:
        prompt = build_prompt(quality, question, reply, passages, history or [])
        key = cache_key(self.model, prompt, self._endpoint)
        cached = self._read(key)
        if cached is not None:
            return Verdict(quality, cached["verdict"], cached["reason"], cached=True)
        try:
            verdict, reason = parse_verdict(await self._ask(prompt))
        except JudgeReplyError as exc:
            return Verdict(quality, "ERROR", f"unparsable judge reply: {exc}")
        except Exception as exc:  # noqa: BLE001 - a failed call is a judge error, reported apart from fails
            return Verdict(quality, "ERROR", f"judge call failed: {type(exc).__name__}: {exc}")
        self._write(key, {"verdict": verdict, "reason": reason, "quality": quality, "model": self.model})
        return Verdict(quality, verdict, reason)

    async def _ask(self, prompt: str) -> str:
        response = await self._client.chat.completions.create(
            model=self.model,
            messages=[{"role": "system", "content": INSTRUCTIONS}, {"role": "user", "content": prompt}],
            temperature=0,
            # A judge that must reason can spend 300 tokens thinking and return nothing.
            max_tokens=with_reasoning_room(300),
            **request_options(),
        )
        return strip_thought_tags(response.choices[0].message.content or "")[0]

    def _read(self, key: str) -> dict | None:
        path = self._cache_dir / f"{key}.json"
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def _write(self, key: str, entry: dict) -> None:
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        (self._cache_dir / f"{key}.json").write_text(json.dumps(entry), encoding="utf-8")
