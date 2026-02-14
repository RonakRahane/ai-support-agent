from __future__ import annotations

import re

GREETING = "greeting"
# Not billed and not an answer: kept out of BILLABLE_OUTCOMES and the metrics' known outcomes.
GREETED = "greeted"

HELLO, THANKS, GOODBYE = "hello", "thanks", "goodbye"

_THAT_S = r"(?:that s|thats|that is)"
_I_M = r"(?:i m|im|i am)"

_SALUTATION = (
    r"h+i+|he+y+|hel+o+|hiya|howdy|greetings|namaste"
    r"|good (?:morning|afternoon|evening)"
)
_ADDRESSEE = r"(?: (?:there|all|everyone|team|folks|guys|mate|sir|madam|maam)){0,2}"
# Never a message on its own: a bare "ok", "perfect" or "that's it" may be a yes to what the agent asked.
_ACKNOWLEDGEMENT = (
    r"ok(?:ay)?|k|alright|cool|great|perfect|awesome|excellent|brilliant|lovely|amazing|wonderful"
    rf"|fantastic|super|nice|sweet|oh|ah|wow|got it|noted|understood|sounds good|good to know|{_THAT_S} it"
    rf"|that (?:helps|helped)|(?:{_THAT_S} |that was )?(?:very |really |super )?helpful"
    rf"|{_THAT_S} (?:great|perfect|brilliant|lovely|good|good to know|wonderful|amazing|fantastic)"
)
# "for" only with what was given, so "thanks for nothing" stays with the agent.
_THANKS = (
    r"(?:(?:many|big) )?(?:thanks|thanx|thnx|thank (?:you|u)|thankyou|thanku|thx|ty|tysm|cheers)"
    r"(?: (?:so|very) much| a lot| a bunch| again| anyway)?"
    r"(?: for (?:the|your|all the|all your) (?:(?:quick|fast|kind) )?"
    r"(?:help|info|information|reply|answer|support|time)| for helping(?: me)?(?: out)?)?"
    r"|(?:much |really )?appreciated|(?:i )?(?:really )?appreciate (?:it|that|the help|your help)"
)
_CLOSING = (
    rf"{_THAT_S} (?:all|everything)(?: i (?:needed|need|wanted)(?: to know)?)?(?: for (?:now|today))?"
    rf"|{_THAT_S} it for (?:now|today)|{_I_M} (?:good|all set)|all (?:good|set)|nothing else"
)
# "no" counts only in front of a thanks or a closing phrase: alone it answers a question.
_GOODBYE = (
    r"(?:good ?)?bye+(?: ?bye+)?|see (?:you|ya|u)(?: (?:later|soon|around))?|cya|take care|good ?night"
    r"|have a (?:nice|good|great|lovely|wonderful) (?:day|evening|night|weekend|one)"
    r"|talk (?:to you )?(?:later|soon)"
    rf"|{_CLOSING}|(?:no|nope|nah) (?:{_THAT_S} it|{_CLOSING}|{_THANKS})"
)


def _only(*units: str) -> re.Pattern[str]:
    unit = "(?:" + "|".join(f"(?:{u})" for u in units) + f"){_ADDRESSEE}"
    return re.compile(rf"{unit}(?: (?:and )?{unit})*")


_ONLY_ACKNOWLEDGEMENT = _only(_ACKNOWLEDGEMENT)
# Narrowest first, so a thank-you that opens with hello is thanks and one that ends with bye is goodbye.
_KINDS = (
    (HELLO, _only(_SALUTATION, _ACKNOWLEDGEMENT)),
    (THANKS, _only(_SALUTATION, _ACKNOWLEDGEMENT, _THANKS)),
    (GOODBYE, _only(_SALUTATION, _ACKNOWLEDGEMENT, _THANKS, _GOODBYE)),
)
# A wave or a smile, with any skin tone or emoji presentation selector.
_ONLY_GREETING_EMOJI = re.compile(
    "(?:[\U0001F44B\U0001F642\U0001F60A\U0001F600\U0001F603\U0001F604\U0001F601\u263A\U0001F917]"
    "[\U0001F3FB-\U0001F3FF\uFE0F]*\\s*)+"
)

_REPLIES = {
    HELLO: "{opener} How can I help you today?",
    THANKS: "You're welcome! Is there anything else I can help with?",
    GOODBYE: "Goodbye, and take care!",
}

_MAX_CHARS = 50


def _normalise(text: str) -> str:
    # Digits are kept on purpose: 'hi 10423' is an order number with a greeting in front of it.
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def small_talk(text: str | None) -> str | None:
    """HELLO, THANKS or GOODBYE when that is the whole message, else None."""
    if not text or len(text) > _MAX_CHARS:
        return None
    said = _normalise(text)
    if not said:
        return HELLO if _ONLY_GREETING_EMOJI.fullmatch(text.strip()) else None
    if _ONLY_ACKNOWLEDGEMENT.fullmatch(said):
        return None
    for kind, grammar in _KINDS:
        if grammar.fullmatch(said):
            # "hello?" asks whether anyone is there; "thanks?" or "that's all?" is a question for the agent.
            return kind if kind == HELLO or "?" not in text else None
    return None


def is_greeting(text: str | None) -> bool:
    return small_talk(text) is not None


def _opener(said: str) -> str:
    for part in ("morning", "afternoon", "evening"):
        if said.startswith(f"good {part}"):
            return f"Good {part}!"
    if said.startswith("hel"):
        return "Hello!"
    if said.startswith("he"):
        return "Hey!"
    if said.startswith("namaste"):
        return "Namaste!"
    return "Hi!"


def greeting_reply(text: str) -> str:
    return _REPLIES[small_talk(text) or HELLO].format(opener=_opener(_normalise(text)))
