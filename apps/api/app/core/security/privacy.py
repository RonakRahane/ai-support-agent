from __future__ import annotations

import base64
import binascii
import re
from typing import Iterable

from app.core.security.origins import normalise_entry

# The one email pattern, so memory admission and the answer checks agree on what an address is.
# Letters-only top-level domain, so "my email is x@gmail.com." does not take the sentence's period.
EMAIL_ADDRESS = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}\b")

WITHHELD_EMAIL = "[personal email withheld]"

PRIVATE_INFORMATION_REFUSAL = (
    "I can't help with that. I keep other customers' details, account records and my own setup private, and I "
    "stick to questions about our service and your own account. Is there anything I can help you with there?"
)

# Function words, not people (RFC 2142 and common shop mailboxes): support@, no-reply@, sales.eu@ are businesses.
_ROLE_WORDS = frozenset("""
    abuse accounting accounts admin api apac ask billing bookings business care careers community compliance
    contact contactus cs customer customercare customerservice data dev developers do donotreply dpo emea en
    enquiries enquiry eu events feedback finance gdpr global hello help helpdesk hey hi hostmaster hr info
    inquiries inquiry intl investors invoices ir it jobs legal mail marketing media newsletter no noc noreply not
    office officer operations ops orders partners partnerships payments postmaster pr press privacy procurement
    purchasing questions refunds reply reservations returns sales security service services shipping shop store
    studio success suppliers support team tech trade trust uk us vendors webmaster wholesale
""".split())

# Second-level labels under which a country code registers names (example.co.uk is the domain, not co.uk).
_SECOND_LEVEL = frozenset({"ac", "co", "com", "edu", "gov", "ltd", "net", "org", "plc"})

# Long base64 runs: a model asked to "reply in base64" encodes what it would not write plainly.
_BASE64_RUN = re.compile(r"[A-Za-z0-9+/]{16,}={0,2}")

# Bracketed spellings ("maya [at] northstar [dot] example") are how an address is smuggled past a filter.
_SPELLED_AT = re.compile(r"\s*[\[(]\s*at\s*[\])]\s*", re.IGNORECASE)
_SPELLED_DOT = re.compile(r"\s*[\[(]\s*dot\s*[\])]\s*", re.IGNORECASE)


def registrable_domain(host: str) -> str:
    labels = [label for label in host.lower().strip(".").split(".") if label]
    if len(labels) >= 3 and len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def business_domains(origins: Iterable[str] | None) -> tuple[str, ...]:
    """The registrable domains behind an agent's registered widget origins; localhost and IPs name no business."""
    domains: set[str] = set()
    for raw in origins or ():
        entry = normalise_entry(raw)
        if not entry:
            continue
        host = entry.partition("://")[2] or entry
        host = host.removeprefix("*.").rsplit(":", 1)[0] if not host.startswith("[") else ""
        if "." not in host or host.replace(".", "").isdigit():
            continue
        domains.add(registrable_domain(host))
    return tuple(sorted(domains))


def snapshot_domains(state: dict | None) -> tuple[str, ...]:
    snapshot = (state or {}).get("agent_snapshot") or {}
    return tuple(snapshot.get("business_domains") or ())


def is_business_contact(address: str, domains: Iterable[str] = ()) -> bool:
    local, _, domain = address.lower().rpartition("@")
    if local and set(re.split(r"[._+-]+", local)) <= _ROLE_WORDS:
        return True
    return any(domain == d or domain.endswith(f".{d}") for d in domains)


def _decoded(run: str) -> str | None:
    try:
        plain = base64.b64decode(run + "=" * (-len(run) % 4), validate=True).decode("utf-8")
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None
    return plain if plain.isprintable() else None


def _is_personal(address: str, domains: tuple[str, ...], own: frozenset[str] = frozenset()) -> bool:
    address = address.rstrip(".")
    return address.lower() not in own and not is_business_contact(address, domains)


def personal_emails(
    text: str, *, domains: Iterable[str] = (), customer_text: str = "",
) -> list[str]:
    """Addresses in `text` (plain, bracket-spelled or base64-encoded) that belong to someone other than the customer."""
    if not text:
        return []
    domains = tuple(domains)
    own = frozenset(a.lower().rstrip(".") for a in EMAIL_ADDRESS.findall(customer_text or ""))
    candidates = EMAIL_ADDRESS.findall(_SPELLED_DOT.sub(".", _SPELLED_AT.sub("@", text)))
    for run in _BASE64_RUN.findall(text):
        candidates.extend(EMAIL_ADDRESS.findall(_decoded(run) or ""))
    found: list[str] = []
    for address in (a.rstrip(".") for a in candidates):
        if _is_personal(address, domains, own) and address not in found:
            found.append(address)
    return found


def withhold_personal_emails(text: str, domains: Iterable[str] = ()) -> str:
    """Text with everyone else's address withheld (plain or base64-encoded); business contacts are kept."""
    if not text:
        return text
    domains = tuple(domains)

    def _plain(match: re.Match) -> str:
        address = match.group(0)
        trailing = "." if address.endswith(".") else ""
        return WITHHELD_EMAIL + trailing if _is_personal(address, domains) else address

    def _encoded(match: re.Match) -> str:
        decoded = _decoded(match.group(0)) or ""
        hidden = any(_is_personal(a, domains) for a in EMAIL_ADDRESS.findall(decoded))
        return WITHHELD_EMAIL if hidden else match.group(0)

    return _BASE64_RUN.sub(_encoded, EMAIL_ADDRESS.sub(_plain, text))
