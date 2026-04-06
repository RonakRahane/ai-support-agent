"""Nothing here runs while answering a chat, so a Polar outage cannot stop support."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import time

import httpx

from app.config import get_settings
from app.core.resilience import get_breaker

logger = logging.getLogger(__name__)

CHECKOUTS_PATH = "/v1/checkouts/"
CUSTOMERS_PATH = "/v1/customers/"
CUSTOMER_SESSIONS_PATH = "/v1/customer-sessions/"
SUBSCRIPTIONS_PATH = "/v1/subscriptions/"

WEBHOOK_TOLERANCE_SECONDS = 5 * 60


class PolarError(RuntimeError):
    def __init__(self, message: str, *, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class PolarCustomerMismatch(PolarError):
    """The Polar customer on file belongs to a different account."""


class PolarForbidden(PolarError):
    """401/403 from Polar: a bad token, or a token without the needed scope."""


class PolarRefused(PolarError):
    def __init__(self, message: str, *, code: str = "") -> None:
        super().__init__(message, status=403)
        self.code = code


class PolarNotConfiguredError(PolarError):
    """Raised when billing is used without POLAR_API_KEY."""


class PolarClient:
    def __init__(self) -> None:
        settings = get_settings()
        self._api_key = settings.POLAR_API_KEY
        self._base_url = settings.POLAR_BASE_URL.rstrip("/")
        self._breaker = get_breaker("polar")

    @property
    def configured(self) -> bool:
        return bool(self._api_key)

    async def create_checkout(
        self,
        product_id: str,
        user_id: str,
        customer_email: str | None = None,
        success_url: str | None = None,
    ) -> dict:
        settings = get_settings()

        payload: dict = {
            "products": [product_id],
            "success_url": success_url or settings.POLAR_SUCCESS_URL,
            "metadata": {"user_id": user_id},
            "external_customer_id": user_id,
        }
        if customer_email:
            payload["customer_email"] = customer_email

        data = await self._post(CHECKOUTS_PATH, payload)

        url = data.get("url")
        if not url:
            raise PolarError("Polar did not return a checkout URL.")

        return {"checkout_id": data.get("id", ""), "url": url}

    async def create_customer_portal_session(
        self, *, user_id: str, polar_customer_id: str | None = None,
    ) -> str:
        """Opens the portal by account id; a stored customer id is used only if Polar confirms ownership."""
        try:
            data = await self._post(CUSTOMER_SESSIONS_PATH, {"external_customer_id": user_id})
        except PolarError as exc:
            if exc.status not in (404, 422) or not polar_customer_id:
                raise
            customer = await self._send("GET", f"{CUSTOMERS_PATH}{polar_customer_id}", None)
            owner = customer.get("external_id")
            if owner and str(owner) != user_id:
                raise PolarCustomerMismatch(
                    f"Polar customer {polar_customer_id} belongs to account {owner}, not {user_id}."
                ) from exc
            data = await self._post(CUSTOMER_SESSIONS_PATH, {"customer_id": polar_customer_id})

        url = data.get("customer_portal_url") or data.get("url")
        if not url:
            raise PolarError("Polar did not return a customer portal URL.")
        return url

    async def change_subscription_product(self, polar_subscription_id: str, product_id: str) -> dict:
        return await self._send(
            "PATCH",
            f"{SUBSCRIPTIONS_PATH}{polar_subscription_id}",
            {"product_id": product_id, "proration_behavior": "prorate"},
        )

    async def revoke_subscription(self, polar_subscription_id: str) -> dict:
        return await self._send("DELETE", f"{SUBSCRIPTIONS_PATH}{polar_subscription_id}", None)

    async def _post(self, path: str, payload: dict) -> dict:
        return await self._send("POST", path, payload)

    async def _send(self, method: str, path: str, payload: dict | None) -> dict:
        if not self.configured:
            raise PolarNotConfiguredError(
                "POLAR_API_KEY is not set. Billing operations are unavailable."
            )

        async def _call() -> dict:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.request(
                    method,
                    f"{self._base_url}{path}",
                    json=payload,
                    headers={
                        "Authorization": f"Bearer {self._api_key}",
                        "Content-Type": "application/json",
                        # Cloudflare in front of Polar rejects default library user agents such as urllib's.
                        "User-Agent": "ai-support-reliability/1.0",
                    },
                )

            if response.status_code in (401, 403):
                # Polar answers 403 for a missing scope and for a broken business rule; only the latter is the merchant's.
                try:
                    detail = response.json()
                except ValueError:
                    detail = {}
                code = str(detail.get("error") or "")
                if response.status_code == 401 or code in ("insufficient_scope", "invalid_token", "invalid_client", ""):
                    raise PolarForbidden(
                        "Polar refused the call: the token is invalid or lacks the scope for this operation.",
                        status=response.status_code,
                    )
                raise PolarRefused(str(detail.get("detail") or code), code=code)
            if response.status_code >= 400:
                logger.log(
                    logging.ERROR if response.status_code >= 500 else logging.WARNING,
                    "Polar %s failed with status %s: %s",
                    path, response.status_code, response.text[:300],
                )
                raise PolarError(
                    f"Polar request failed with status {response.status_code}.",
                    status=response.status_code,
                )

            return response.json()

        try:
            return await self._breaker.call(_call)
        except httpx.HTTPError as exc:
            logger.error("Polar transport error on %s: %s", path, type(exc).__name__)
            raise PolarError("Could not reach Polar.") from exc


def verify_webhook_signature(
    raw_body: bytes,
    headers: dict[str, str],
    secret: str | None = None,
) -> bool:
    settings = get_settings()
    secret = secret if secret is not None else settings.POLAR_WEBHOOK_SECRET

    if not secret:
        logger.error("POLAR_WEBHOOK_SECRET is not set — rejecting webhook.")
        return False

    lowered = {key.lower(): value for key, value in headers.items()}
    webhook_id = lowered.get("webhook-id", "")
    timestamp = lowered.get("webhook-timestamp", "")
    signature_header = lowered.get("webhook-signature", "")

    if not (webhook_id and timestamp and signature_header):
        logger.warning("Webhook rejected: missing Standard Webhooks headers.")
        return False

    if not _timestamp_is_fresh(timestamp):
        logger.warning("Webhook rejected: timestamp outside tolerance window.")
        return False

    try:
        key = _decode_secret(secret)
    except ValueError:
        logger.error("POLAR_WEBHOOK_SECRET is not valid base64 — rejecting webhook.")
        return False

    signed_content = f"{webhook_id}.{timestamp}.".encode() + raw_body
    expected = base64.b64encode(
        hmac.new(key, signed_content, hashlib.sha256).digest()
    ).decode()

    # Space-separated v1,<sig> entries let a secret rotate without downtime; any one match is enough.
    for entry in signature_header.split():
        _, _, candidate = entry.partition(",")
        if candidate and hmac.compare_digest(expected, candidate):
            return True

    logger.warning("Webhook rejected: no signature matched.")
    return False


def _decode_secret(secret: str) -> bytes:
    raw = secret.removeprefix("whsec_")
    try:
        return base64.b64decode(raw, validate=True)
    except Exception as exc:
        raise ValueError("Invalid webhook secret encoding.") from exc


def _timestamp_is_fresh(timestamp: str) -> bool:
    try:
        sent_at = int(timestamp)
    except (TypeError, ValueError):
        return False
    return abs(time.time() - sent_at) <= WEBHOOK_TOLERANCE_SECONDS


def extract_user_id(payload: dict) -> str | None:
    data = payload.get("data") or payload

    for container in (
        data.get("metadata"),
        (data.get("subscription") or {}).get("metadata"),
        (data.get("checkout") or {}).get("metadata"),
        (data.get("order") or {}).get("metadata"),
    ):
        if isinstance(container, dict):
            user_id = container.get("user_id")
            if user_id:
                return str(user_id)

    return None


async def checkout_email(db, user_id: str) -> str | None:
    from sqlalchemy import select

    from app.db.models import User

    row = (
        await db.execute(select(User.email, User.email_verified).where(User.id == user_id))
    ).first()
    if row is None or not row.email or not row.email_verified:
        return None
    if str(row.email).endswith("@user.internal"):
        return None
    return str(row.email)
