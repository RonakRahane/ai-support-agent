"""Compare roles with at_least(), never ==; the allowlist only matches verified emails."""

from __future__ import annotations

SUPER_ADMIN = "super_admin"
ADMIN = "admin"
USER = "user"

ROLES = (USER, ADMIN, SUPER_ADMIN)

_RANK = {role: index for index, role in enumerate(ROLES)}

LEGACY_ROLES = {"owner": ADMIN, "platform_admin": SUPER_ADMIN}


def normalise_role(value: str | None) -> str:
    """Unrecognised values fall to USER (fail closed); matching is exact on purpose, with no case folding."""
    if not value:
        return USER
    candidate = LEGACY_ROLES.get(value, value)
    return candidate if candidate in _RANK else USER


def at_least(role: str | None, required: str) -> bool:
    return _RANK.get(normalise_role(role), -1) >= _RANK.get(required, len(ROLES))


OWNER = ADMIN
PLATFORM_ADMIN = SUPER_ADMIN


def platform_admin_emails(raw: str) -> frozenset[str]:
    return frozenset(
        entry.strip().casefold() for entry in (raw or "").split(",") if entry.strip()
    )


def role_for_identity(email: str | None, *, verified: bool, allowlist: frozenset[str]) -> str:
    if not allowlist or not email:
        return ADMIN
    if not verified:
        return ADMIN
    return SUPER_ADMIN if email.strip().casefold() in allowlist else ADMIN


async def reconcile_platform_admins(db, allowlist: frozenset[str]) -> tuple[int, int]:
    from sqlalchemy import select, update

    from app.db.models import User as UserRow

    if not allowlist:
        # An empty allowlist demotes nobody, so one missing env var cannot strip every admin on boot.
        return (0, 0)

    rows = (
        await db.execute(
            select(UserRow.id, UserRow.email, UserRow.role, UserRow.email_verified)
        )
    ).all()

    def allowed(row) -> bool:
        return bool(row[3]) and (row[1] or "").casefold() in allowlist

    promote = [r[0] for r in rows if allowed(r) and r[2] != SUPER_ADMIN]
    demote = [r[0] for r in rows
              if (r[1] or "").casefold() not in allowlist and r[2] == SUPER_ADMIN]

    if promote:
        await db.execute(
            update(UserRow).where(UserRow.id.in_(promote)).values(role=SUPER_ADMIN)
        )
    if demote:
        await db.execute(
            update(UserRow).where(UserRow.id.in_(demote)).values(role=ADMIN)
        )
    return (len(promote), len(demote))
