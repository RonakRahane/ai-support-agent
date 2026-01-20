from __future__ import annotations

from pydantic import BaseModel


class BillingSettings(BaseModel):
    BILLING_ENABLED: bool = False
    # Grants credits in their own transaction so the account's advisory lock is not held for the whole run.
    BILLING_ALLOCATE_IN_OWN_TRANSACTION: bool = True
    POLAR_API_KEY: str = ""
    POLAR_BASE_URL: str = "https://api.polar.sh"
    POLAR_WEBHOOK_SECRET: str = ""
    POLAR_SUCCESS_URL: str = "http://localhost:3000/billing?checkout=success"

    @property
    def billing_configured(self) -> bool:
        return bool(self.BILLING_ENABLED and self.POLAR_API_KEY)
