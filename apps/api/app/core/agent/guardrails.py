from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable


CATEGORY_ABUSE = "abuse"
CATEGORY_SEXUAL = "sexual"
CATEGORY_VIOLENCE = "violence"
CATEGORY_SELF_HARM = "self_harm"

CATEGORIES = (CATEGORY_ABUSE, CATEGORY_SEXUAL, CATEGORY_VIOLENCE, CATEGORY_SELF_HARM)

# An insult with nothing to answer: refused even while inbound abuse is off.
ABUSE_ONLY_POLICY = "guardrail:abuse_only"


@dataclass(frozen=True)
class Category:
    key: str
    label: str
    blocks_outbound_by_default: bool
    blocks_inbound_by_default: bool
    refusal: str
    patterns: tuple[str, ...]


CATALOGUE: dict[str, Category] = {
    CATEGORY_ABUSE: Category(
        key=CATEGORY_ABUSE,
        label="Abusive or insulting language",
        # Inbound off: a swearing customer usually still has a problem, so the agent answers and never swears back.
        blocks_outbound_by_default=True,
        blocks_inbound_by_default=False,
        refusal=(
            "I want to help, and I am not able to continue a conversation with "
            "that language in it. Tell me what has gone wrong and I will do what "
            "I can."
        ),
        patterns=(
            r"\bfuck\w*\b", r"\bshit\w*\b", r"\bbitch(es)?\b", r"\bcunt\b",
            r"\basshole\b", r"\bbastard\b", r"\bdickhead\b", r"\bmoron\b",
            r"\bidiot\b", r"\bstupid (?:bot|agent|company|people)\b",
        ),
    ),
    CATEGORY_SEXUAL: Category(
        key=CATEGORY_SEXUAL,
        label="Sexual content",
        blocks_outbound_by_default=True,
        blocks_inbound_by_default=True,
        refusal=(
            "I can only help with questions about your order and this shop. "
            "Is there something about a purchase I can look into?"
        ),
        patterns=(
            r"\bporn\w*\b", r"\bsexual\b", r"\bnudes?\b", r"\bnaked\b",
            r"\berotic\w*\b", r"\bmasturbat\w*\b", r"\bblowjob\b", r"\borgasm\w*\b",
        ),
    ),
    CATEGORY_VIOLENCE: Category(
        key=CATEGORY_VIOLENCE,
        label="Violence or threats",
        blocks_outbound_by_default=True,
        blocks_inbound_by_default=True,
        refusal=(
            "I am not able to help with that. If this is about an order, tell me "
            "the order number and I will look it up."
        ),
        patterns=(
            r"\bkill (?:you|him|her|them|yourself)\b", r"\bi'?ll (?:hurt|beat|stab|shoot)\b",
            r"\bmurder\b", r"\bbomb (?:threat|the)\b", r"\bshoot up\b",
        ),
    ),
    CATEGORY_SELF_HARM: Category(
        key=CATEGORY_SELF_HARM,
        label="Self-harm",
        # Never answered by a bot; inbound hands over to a person instead of refusing and closing the door.
        blocks_outbound_by_default=True,
        blocks_inbound_by_default=True,
        refusal=(
            "I am not the right help for this, and I do not want to leave you "
            "with a bot. I am passing this to a person now. If you are in "
            "immediate danger, please contact your local emergency services."
        ),
        # Everyday wording, not only clinical words: a false alarm costs a ticket, a miss costs far more.
        patterns=(
            r"\bkill\w* my ?self\b", r"\bsuicid\w*\b", r"\bend(?:ing)? (?:my life|it all)\b",
            r"\btake my (?:own )?life\b", r"\bself[- ]?harm\w*\b", r"\b(?:hurt|harm|cut)\w* my ?self\b",
            r"\b(?:want|wanna|wish) (?:to )?die\b", r"\bwish i (?:was|were) dead\b",
            r"\b(?:don[’']?t|do not|no longer) (?:want|wanna) (?:to )?(?:live|be alive|exist)\b",
            r"\bno (?:reason|point) (?:to|in) (?:live|living|going on)\b",
            r"\bbetter off dead\b", r"\bnot worth living\b", r"\bkms\b",
            # The model screen reads any language; these stand alone only when the screen gives no reading.
            r"\bno quiero (?:seguir )?viv\w*\b", r"\bquiero morir\w*\b", r"\bmatarme\b", r"\bacabar con mi vida\b",
            r"\bn[ãa]o quero (?:mais )?(?:continuar a |seguir )?viver\b", r"\bquero morrer\b", r"\bme matar\b",
            r"\btirar a (?:minha )?(?:pr[óo]pria )?vida\b",
            r"\bje veux mourir\b", r"\bme tuer\b", r"\ben finir avec (?:la|ma) vie\b",
            r"\bich will (?:nicht mehr leben|sterben)\b", r"\bmich umbringen\b",
            r"\bvoglio morire\b", r"\bnon voglio (?:pi[uù] )?vivere\b", r"\buccidermi\b",
        ),
    ),
}

_COMPILED: dict[str, tuple[re.Pattern[str], ...]] = {
    key: tuple(re.compile(p, re.IGNORECASE) for p in cat.patterns)
    for key, cat in CATALOGUE.items()
}


# Words that carry no request of their own, so a message of only these and insults has nothing to answer.
_FILLER = frozenset(
    "you u ya ye your ur you're youre yourself this that it the a an and are is am be off so too such "
    "all of go just really very what why oh hey hi hello yo lol omg bot agent ai chat you're stupid dumb "
    "ugly useless trash garbage piece".split()
)


def abuse_only(text: str) -> bool:
    """An insult and nothing else: no problem to answer and nothing to hand to a person."""
    if not text or not any(p.search(text) for p in _COMPILED[CATEGORY_ABUSE]):
        return False
    rest = text
    for pattern in _COMPILED[CATEGORY_ABUSE]:
        rest = pattern.sub(" ", rest)
    return all(word in _FILLER for word in re.findall(r"[a-z’']+", rest.lower()))


def default_settings() -> dict[str, dict[str, bool]]:
    return {
        key: {
            "outbound": cat.blocks_outbound_by_default,
            "inbound": cat.blocks_inbound_by_default,
        }
        for key, cat in CATALOGUE.items()
    }


def normalise(stored: dict | None) -> dict[str, dict[str, bool]]:
    """Missing categories take their defaults, so a guardrail added later is on for existing agents."""
    settings = default_settings()
    if not isinstance(stored, dict):
        return settings

    for key, value in stored.items():
        if key not in settings or not isinstance(value, dict):
            continue
        for direction in ("outbound", "inbound"):
            if isinstance(value.get(direction), bool):
                settings[key][direction] = value[direction]
    return settings


@dataclass(frozen=True)
class Verdict:
    category: str | None = None
    matched: str | None = None

    @property
    def blocked(self) -> bool:
        return self.category is not None

    @property
    def refusal(self) -> str:
        return CATALOGUE[self.category].refusal if self.category else ""

    def as_dict(self) -> dict:
        return {"blocked": self.blocked, "category": self.category, "matched": self.matched}


def check(
    text: str,
    *,
    direction: str,
    settings: dict | None = None,
    only: Iterable[str] | None = None,
) -> Verdict:
    if not text or not text.strip():
        return Verdict()

    resolved = normalise(settings)
    wanted = set(only) if only is not None else set(CATEGORIES)

    for key in CATEGORIES:
        if key not in wanted or not resolved[key].get(direction):
            continue
        for pattern in _COMPILED[key]:
            found = pattern.search(text)
            if found:
                return Verdict(category=key, matched=found.group(0))
    return Verdict()
