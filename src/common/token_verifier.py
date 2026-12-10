"""Verifies access tokens issued by the Keycloak realm that protects this server."""

import logging

import anyio
import jwt
from mcp.server.auth.provider import AccessToken

logger = logging.getLogger(__name__)


class KeycloakTokenVerifier:
    """Offline JWT verification against the realm's published signing keys."""

    def __init__(self, issuer: str, audience: str, jwks_url: str):
        self.issuer = issuer
        self.audience = audience
        self._jwks = jwt.PyJWKClient(jwks_url)

    async def verify_token(self, token: str) -> AccessToken | None:
        """Return the caller's access info, or None when the token is not acceptable."""
        try:
            signing_key = await anyio.to_thread.run_sync(
                self._jwks.get_signing_key_from_jwt, token
            )
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self.audience,
                issuer=self.issuer,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except jwt.PyJWTError as error:
            logger.warning("Rejected access token: %s", error)
            return None

        roles = (
            claims.get("resource_access", {}).get(self.audience, {}).get("roles", [])
        )
        return AccessToken(
            token=token,
            client_id=claims.get("azp", ""),
            scopes=list(roles),
            expires_at=claims["exp"],
            subject=claims["sub"],
            claims={
                "iss": claims["iss"],
                "preferred_username": claims.get("preferred_username"),
            },
        )
