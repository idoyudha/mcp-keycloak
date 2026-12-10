import base64
import hashlib
import hmac
import json
import time
from types import SimpleNamespace

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from src.common.token_verifier import KeycloakTokenVerifier

ISSUER = "http://kc.test/auth/realms/demo"
AUDIENCE = "mcp-keycloak"

PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PUBLIC_KEY = PRIVATE_KEY.public_key()
OTHER_PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


def claims(**overrides):
    base = {
        "iss": ISSUER,
        "aud": ["account", AUDIENCE],
        "sub": "user-123",
        "azp": "claude-desktop",
        "exp": int(time.time()) + 300,
        "preferred_username": "alice",
        "resource_access": {AUDIENCE: {"roles": ["users:read", "groups:write"]}},
    }
    base.update(overrides)
    return {key: value for key, value in base.items() if value is not None}


def sign(payload, key=PRIVATE_KEY):
    return jwt.encode(payload, key, algorithm="RS256", headers={"kid": "k1"})


def b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


@pytest.fixture
def verifier():
    verifier = KeycloakTokenVerifier(
        issuer=ISSUER, audience=AUDIENCE, jwks_url="http://kc.test/certs"
    )
    verifier._jwks.get_signing_key_from_jwt = lambda token: SimpleNamespace(
        key=PUBLIC_KEY
    )
    return verifier


@pytest.mark.anyio
async def test_valid_token_exposes_client_roles_as_scopes(verifier):
    access = await verifier.verify_token(sign(claims()))

    assert access.scopes == ["users:read", "groups:write"]
    assert access.subject == "user-123"
    assert access.client_id == "claude-desktop"
    assert access.claims["preferred_username"] == "alice"


@pytest.mark.anyio
async def test_token_without_roles_for_this_client_has_no_scopes(verifier):
    token = sign(claims(resource_access={"other-client": {"roles": ["admin"]}}))

    assert (await verifier.verify_token(token)).scopes == []


@pytest.mark.anyio
@pytest.mark.parametrize(
    "overrides",
    [
        {"aud": ["account"]},
        {"aud": None},
        {"iss": "http://kc.test/auth/realms/other"},
        {"exp": int(time.time()) - 60},
        {"exp": None},
    ],
    ids=["wrong-aud", "no-aud", "wrong-issuer", "expired", "no-exp"],
)
async def test_token_with_bad_claims_is_rejected(verifier, overrides):
    assert await verifier.verify_token(sign(claims(**overrides))) is None


@pytest.mark.anyio
async def test_token_signed_by_another_key_is_rejected(verifier):
    assert await verifier.verify_token(sign(claims(), OTHER_PRIVATE_KEY)) is None


@pytest.mark.anyio
async def test_hs256_token_signed_with_the_public_key_is_rejected(verifier):
    pem = PUBLIC_KEY.public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    header = b64(json.dumps({"alg": "HS256", "typ": "JWT", "kid": "k1"}).encode())
    body = b64(json.dumps(claims()).encode())
    signature = hmac.new(pem, f"{header}.{body}".encode(), hashlib.sha256).digest()

    assert await verifier.verify_token(f"{header}.{body}.{b64(signature)}") is None


@pytest.mark.anyio
async def test_unsigned_token_is_rejected(verifier):
    token = jwt.encode(claims(), None, algorithm="none")

    assert await verifier.verify_token(token) is None


@pytest.mark.anyio
async def test_unreachable_jwks_rejects_the_token(verifier):
    def unreachable(token):
        raise jwt.PyJWKClientConnectionError("connection refused")

    verifier._jwks.get_signing_key_from_jwt = unreachable

    assert await verifier.verify_token(sign(claims())) is None


@pytest.mark.anyio
async def test_garbage_is_rejected(verifier):
    assert await verifier.verify_token("not-a-jwt") is None
