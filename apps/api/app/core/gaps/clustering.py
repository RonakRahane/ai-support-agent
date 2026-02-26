"""A question's key depends only on its text, so stored gap keys never shift as data changes."""

from __future__ import annotations

import hashlib
import heapq
from dataclasses import dataclass
from typing import Sequence

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


MAX_CLUSTER_KEY_CHARS = 200

MAX_KEY_TERMS = 4

MAX_CLUSTER_TERMS = 12

MERGE_SIMILARITY = 0.55

SHORT_KEY_MAX_TERMS = 3

SPECIALISATION_MAX_EXTRA_TERMS = 2

STICKY_MATCH_SIMILARITY = 0.6

_analyzer = TfidfVectorizer(stop_words="english", ngram_range=(1, 1)).build_analyzer()

_FILLER = frozenset({
    "hi", "hello", "hey", "thanks", "thank", "please", "sorry", "just",
    "really", "actually", "wonder", "wondering", "guy", "ok", "okay", "yeah",
    "question", "ask", "tell", "know", "need", "want", "get", "got", "say",
    "help", "anyone", "someone", "quick", "doe", "did", "done", "able",
})

_CANONICAL = {
    "deliver": "ship", "delivery": "ship", "dispatch": "ship",
    "postage": "ship", "shipment": "ship", "courier": "ship",
    "cost": "price", "pric": "price", "charge": "price", "fee": "price",
    "cancellation": "cancel",
    "reimburse": "refund", "reimbursement": "refund",
}


@dataclass(frozen=True)
class QuestionCluster:
    cluster_key: str
    cluster_terms: list[str]
    question_text: str
    member_indexes: list[int]


def normalize_terms(text: str) -> list[str]:
    seen: set[str] = set()
    for token in _analyzer(text or ""):
        stem = _CANONICAL.get(_stem(token), _stem(token))
        if len(stem) < 3 or stem in _FILLER:
            continue
        seen.add(stem)
    return sorted(seen)


def cluster_key_for(terms: Sequence[str], fallback_text: str = "") -> str:
    if not terms:
        digest = hashlib.sha1((fallback_text or "").strip().lower().encode()).hexdigest()
        return "unclustered-" + digest[:16]

    chosen = sorted(sorted(terms), key=len, reverse=True)[:MAX_KEY_TERMS]
    key = "-".join(sorted(chosen))
    if len(key) <= MAX_CLUSTER_KEY_CHARS:
        return key

    digest = hashlib.sha1(key.encode()).hexdigest()[:8]
    return key[: MAX_CLUSTER_KEY_CHARS - len(digest) - 1] + "-" + digest


def cluster_key_for_question(text: str) -> str:
    return cluster_key_for(normalize_terms(text), text)


def terms_similarity(left: Sequence[str], right: Sequence[str]) -> float:
    a, b = set(left or []), set(right or [])
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def cluster_questions(questions: Sequence[str]) -> list[QuestionCluster]:
    if not questions:
        return []

    terms_by_index = [normalize_terms(q) for q in questions]
    keys = [cluster_key_for(t, questions[i]) for i, t in enumerate(terms_by_index)]

    groups: dict[str, list[int]] = {}
    for index, key in enumerate(keys):
        groups.setdefault(key, []).append(index)

    merged = _merge_similar_keys(groups, terms_by_index)

    clusters: list[QuestionCluster] = []
    for key, indexes in sorted(merged.items()):
        union: set[str] = set()
        for index in indexes:
            union.update(terms_by_index[index])
        cluster_terms = sorted(sorted(union), key=len, reverse=True)[:MAX_CLUSTER_TERMS]
        clusters.append(
            QuestionCluster(
                cluster_key=key,
                cluster_terms=sorted(cluster_terms),
                question_text=_representative(questions, keys, indexes),
                member_indexes=sorted(indexes),
            )
        )

    clusters.sort(key=lambda c: (-len(c.member_indexes), c.cluster_key))
    return clusters


def _merge_similar_keys(
    groups: dict[str, list[int]], terms_by_index: list[list[str]]
) -> dict[str, list[int]]:
    keys = sorted(groups)
    if len(keys) < 2:
        return groups

    documents = [
        " ".join(sorted({term for index in groups[key] for term in terms_by_index[index]}))
        for key in keys
    ]
    try:
        matrix = TfidfVectorizer().fit_transform(documents)
    except ValueError:
        return groups

    cosines = cosine_similarity(matrix)
    similarity = cosines.tolist()

    # Agglomerative, re-checking each merge: pairwise union-find would chain unrelated questions via one shared key.
    members: dict[str, list[str]] = {key: [key] for key in keys}
    original_terms: dict[str, set[str]] = {
        key: {term for index in groups[key] for term in terms_by_index[index]} for key in keys
    }
    cores: dict[str, set[str]] = dict(original_terms)
    position = {key: i for i, key in enumerate(keys)}

    def score(a: str, b: str) -> float | None:
        if not cores[a] or not cores[b]:
            return None
        if _is_specialisation(cores[a], cores[b]):
            return 2.0
        pairs = [
            similarity[position[x]][position[y]]
            for x in members[a] for y in members[b]
        ]
        value = sum(pairs) / len(pairs)
        return value if value >= MERGE_SIMILARITY else None

    holders: dict[str, list[int]] = {}
    for i, key in enumerate(keys):
        for term in original_terms[key]:
            holders.setdefault(term, []).append(i)
    nested = np.zeros((len(keys), len(keys)), dtype=bool)
    for i, key in enumerate(keys):
        terms = original_terms[key]
        if not terms:
            continue
        rarest = min(terms, key=lambda term: len(holders[term]))
        for j in holders[rarest]:
            if terms <= original_terms[keys[j]]:
                nested[i, j] = nested[j, i] = True
    reach = np.maximum(cosines, cosines.T)
    within_reach = MERGE_SIMILARITY - 1e-9
    core_of = np.arange(len(keys))
    alive = np.ones(len(keys), dtype=bool)

    merges = {key: 0 for key in keys}
    heap: list[tuple[float, str, str, int, int]] = []
    rows, columns = np.nonzero(np.triu(nested | (reach >= within_reach), k=1))
    for i, j in zip(rows.tolist(), columns.tolist()):
        value = score(keys[i], keys[j])
        if value is not None:
            heap.append((-value, keys[i], keys[j], 0, 0))
    heapq.heapify(heap)

    while heap:
        _, a, b, merges_a, merges_b = heapq.heappop(heap)
        if merges.get(a) != merges_a or merges.get(b) != merges_b:
            continue
        winner, loser = a, b
        w, gone = position[winner], position[loser]
        members[winner].extend(members.pop(loser))
        loser_core = cores.pop(loser)
        if len(loser_core) < len(cores[winner]):
            cores[winner] = loser_core
            core_of[w] = core_of[gone]
        del merges[loser]
        merges[winner] += 1
        alive[gone] = False
        reach[w] = np.maximum(reach[w], reach[gone])
        reach[:, w] = reach[w]

        could = alive & (nested[core_of[w], core_of] | (reach[w] >= within_reach))
        could[w] = False
        for c in np.flatnonzero(could).tolist():
            other = keys[c]
            left, right = (winner, other) if winner < other else (other, winner)
            value = score(left, right)
            if value is not None:
                heapq.heappush(heap, (-value, left, right, merges[left], merges[right]))

    merged: dict[str, list[int]] = {}
    for winner, originals in members.items():
        for key in originals:
            merged.setdefault(winner, []).extend(groups[key])
    return merged


def _is_specialisation(left: set[str], right: set[str]) -> bool:
    """A one-term subset merges only into a short key, so 'refund' cannot absorb every refund question."""
    smaller, larger = (left, right) if len(left) <= len(right) else (right, left)
    if not smaller < larger:
        return False
    if len(smaller) >= 2:
        return len(larger) <= len(smaller) + SPECIALISATION_MAX_EXTRA_TERMS
    return len(larger) <= SHORT_KEY_MAX_TERMS


def _representative(
    questions: Sequence[str],
    keys: Sequence[str],
    indexes: list[int],
) -> str:
    counts: dict[str, int] = {}
    for index in indexes:
        counts[keys[index]] = counts.get(keys[index], 0) + 1
    modal = min(counts, key=lambda k: (-counts[k], k))

    members = [i for i in indexes if keys[i] == modal]
    best = min(members, key=lambda i: (len((questions[i] or "").strip()), questions[i] or ""))
    return (questions[best] or "").strip()


def _stem(token: str) -> str:
    word = token.lower()
    if len(word) > 5 and word.endswith("ing"):
        return _undouble(word[:-3])
    if len(word) > 4 and word.endswith("ed"):
        return _undouble(word[:-2])
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 4 and word.endswith("sses"):
        return word[:-4] + "ss"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _undouble(stem: str) -> str:
    if len(stem) > 3 and stem[-1] == stem[-2] and stem[-1] not in "aeiou":
        return stem[:-1]
    return stem
