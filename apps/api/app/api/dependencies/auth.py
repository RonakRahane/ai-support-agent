import os
import jwt
import requests
from fastapi import HTTPException, Security, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jwt import PyJWKClient
from pydantic import BaseModel

from app.config import get_settings

security = HTTPBearer()


def _get_clerk_config():
    """
    Load Clerk configuration from our central Settings object so it
    respects the .env file instead of relying on os.environ at import time.
    """
    settings = get_settings()

    issuer = settings.CLERK_ISSUER
    if issuer and not issuer.endswith("/"):
        issuer += "/"

    jwks_url = f"{issuer}.well-known/jwks.json" if issuer else ""
    jwk_client = PyJWKClient(jwks_url) if jwks_url else None

    return issuer, jwk_client, settings.APP_ENV


class User(BaseModel):
    id: str


async def verify_token(credentials: HTTPAuthorizationCredentials = Security(security)) -> User:
    issuer, jwk_client, app_env = _get_clerk_config()

    if not issuer:
        # If no clerk configuration is set, we bypass auth for local development
        # ONLY IN DEVELOPMENT!
        if app_env == "development":
            return User(id="dev-user")
        raise HTTPException(status_code=500, detail="Authentication is not configured")

    # Ensure issuer doesn't have a trailing slash for Clerk matching
    issuer_str = issuer.rstrip('/') if issuer else ""

    token = credentials.credentials
    try:
        signing_key = jwk_client.get_signing_key_from_jwt(token)

        data = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            issuer=issuer_str,
            options={"verify_aud": False},  # Not verifying audience purely to simplify integration
        )
        return User(id=data["sub"])
    except (jwt.ExpiredSignatureError, jwt.PyJWKClientError, jwt.InvalidTokenError) as e:
        print(f"⚠️ Clerk token verification failed: {e}")
        if isinstance(e, jwt.ExpiredSignatureError):
            raise HTTPException(status_code=401, detail="Token has expired")
        if isinstance(e, jwt.PyJWKClientError):
            raise HTTPException(status_code=401, detail="Unable to get signing key")
        # jwt.InvalidTokenError
        raise HTTPException(status_code=401, detail="Invalid token")
