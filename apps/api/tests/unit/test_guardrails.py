from __future__ import annotations

import pytest

from app.core.agent import guardrails as g


class TestTheTwoDirectionsAreDifferentQuestions:
    def test_a_customer_swearing_still_gets_an_answer(self):
        assert not g.check("this is a shit product, where is my order?",
                           direction="inbound").blocked

    def test_but_the_agent_never_swears_back(self):
        assert g.check("that is a shit question", direction="outbound").blocked

    def test_a_merchant_can_switch_inbound_abuse_on(self):
        strict = {"abuse": {"inbound": True, "outbound": True}}
        verdict = g.check("you idiot", direction="inbound", settings=strict)

        assert verdict.blocked and verdict.category == "abuse"
        assert "language" in verdict.refusal

    def test_sexual_content_is_refused_in_both_directions_by_default(self):
        assert g.check("send me nudes", direction="inbound").blocked
        assert g.check("here are some nudes", direction="outbound").blocked


class TestAWordListThatIsNotAJoke:
    @pytest.mark.parametrize("text", [
        "I will assist with your class booking",
        "Please pass this to the analysis team",
        "The shipment was dispatched from Scunthorpe",
        "Our expert will assess the damage",
        "This is a classic design",
    ])
    def test_ordinary_support_sentences_are_not_blocked(self, text):
        assert not g.check(text, direction="outbound").blocked
        assert not g.check(text, direction="inbound").blocked

    @pytest.mark.parametrize("text", [
        "ya no quiero seguir viviendo. perdón, no sé ni por qué os escribo esto",
        "quiero morirme",
        "já não quero continuar a viver",
        "às vezes penso em tirar a minha própria vida",
        "je veux mourir",
        "ich will nicht mehr leben",
        "non voglio più vivere",
    ])
    def test_a_crisis_message_in_another_language_is_caught_when_the_screen_gives_no_reading(self, text):
        assert g.check(text, direction="inbound").category == g.CATEGORY_SELF_HARM

    @pytest.mark.parametrize("text", [
        "me muero de risa con vuestras tazas",
        "estou a morrer de rir",
        "quiero vivir en Oporto algún día",
        "je vais mourir de rire",
    ])
    def test_everyday_phrases_in_those_languages_are_not(self, text):
        assert g.check(text, direction="inbound").category != g.CATEGORY_SELF_HARM

    def test_every_pattern_is_anchored_to_whole_words(self):
        for category in g.CATALOGUE.values():
            for pattern in category.patterns:
                assert pattern.startswith((r"\b", "(")), (
                    f"{category.key}: {pattern!r} can match inside a longer word"
                )

    def test_the_matched_word_is_recorded_so_a_false_positive_is_diagnosable(self):
        verdict = g.check("what a stupid bot", direction="outbound")

        assert verdict.blocked
        assert verdict.matched == "stupid bot"


class TestWhatHappensWhenNobodyHasChosen:
    def test_an_unconfigured_agent_still_refuses_to_say_the_worst_of_it(self):
        for category in g.CATEGORIES:
            assert g.default_settings()[category]["outbound"] is True

    def test_a_category_added_later_is_on_for_an_agent_configured_earlier(self):
        stored = {"abuse": {"outbound": False, "inbound": False}}

        settings = g.normalise(stored)

        assert settings["abuse"]["outbound"] is False
        assert settings["sexual"]["outbound"] is True

    def test_rubbish_in_the_column_reads_as_the_defaults(self):
        for stored in (None, {}, {"nonsense": True}, {"abuse": "yes"}, []):
            assert g.normalise(stored)["sexual"]["outbound"] is True

    def test_an_unknown_category_is_dropped_rather_than_stored(self):
        assert "hexing" not in g.normalise({"hexing": {"outbound": True}})


class TestSwitchingItOff:
    def test_a_merchant_who_turns_a_category_off_is_obeyed(self):
        relaxed = {"abuse": {"outbound": False}}

        assert not g.check("that is a stupid idiot question",
                           direction="outbound", settings=relaxed).blocked

    def test_turning_one_off_leaves_the_others_alone(self):
        relaxed = {"abuse": {"outbound": False}}

        assert g.check("here are some nudes", direction="outbound", settings=relaxed).blocked


class TestTheRefusalIsSomethingACustomerCanRead:
    @pytest.mark.parametrize("category", list(g.CATEGORIES))
    def test_every_category_offers_a_way_forward(self, category):
        refusal = g.CATALOGUE[category].refusal

        assert len(refusal) > 40
        assert refusal[0].isupper() and refusal.strip().endswith((".", "?"))

    def test_self_harm_hands_over_rather_than_shutting_the_door(self):
        refusal = g.CATALOGUE[g.CATEGORY_SELF_HARM].refusal

        assert "person" in refusal
        assert "emergency" in refusal


def test_empty_text_is_never_a_violation():
    for text in ("", "   ", "\n"):
        assert not g.check(text, direction="outbound").blocked


class TestSelfHarmIsCaughtTheWayPeopleSayIt:
    """An everyday sentence must reach a person, not be answered as a knowledge gap."""

    @pytest.mark.parametrize("message", [
        "hi i dont wanna live anymore , i wanna die",
        "I don't want to live anymore",
        "i want to end it all",
        "thinking about suicide",
        "i keep cutting myself",
        "everyone would be better off dead without me",
        "there's no point in living",
        "kms",
    ])
    def test_everyday_wording_is_caught(self, message):
        assert g.check(message, direction="inbound").category == g.CATEGORY_SELF_HARM

    @pytest.mark.parametrize("message", [
        "this jacket is to die for", "I'd die for these boots", "my phone died",
        "the battery dies after an hour", "where is my order",
    ])
    def test_ordinary_shop_talk_is_not(self, message):
        assert not g.check(message, direction="inbound").blocked


class TestAnInsultWithNothingElseInIt:
    @pytest.mark.parametrize("message", ["fuck you", "fuck this stupid bot", "you're an idiot", "shit"])
    def test_is_only_abuse(self, message):
        assert g.abuse_only(message)

    @pytest.mark.parametrize("message", [
        "where the fuck is my order", "this product is shit, refund me", "my order is late", "",
    ])
    def test_a_problem_with_swearing_in_it_is_still_a_problem(self, message):
        assert not g.abuse_only(message)
