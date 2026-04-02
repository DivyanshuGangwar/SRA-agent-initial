import json
import urllib.request

import jwt

from common.config import config
from common.logging_config import setup_logging

logger = setup_logging(__name__)

_jwks_cache: dict = {}


def get_jwks(user_pool_id: str, region: str) -> dict:
    """Fetch and cache Cognito JWKS (JSON Web Key Set)."""
    cache_key = f"{region}:{user_pool_id}"
    if cache_key in _jwks_cache:
        return _jwks_cache[cache_key]

    jwks_url = (
        f"https://cognito-idp.{region}.amazonaws.com/{user_pool_id}/.well-known/jwks.json"
    )
    with urllib.request.urlopen(jwks_url) as response:
        jwks = json.loads(response.read())
        _jwks_cache[cache_key] = jwks
        return jwks


def _get_cognito_issuer(user_pool_id: str, region: str) -> str:
    return f"https://cognito-idp.{region}.amazonaws.com/{user_pool_id}"


def _verify_and_decode_token(token: str) -> dict | None:
    """Verify Cognito JWT signature and return claims."""
    if not config.cognito_user_pool_id or not config.cognito_app_client_id:
        logger.warning("Cognito config missing; cannot verify token")
        return None

    try:
        unverified_header = jwt.get_unverified_header(token)
        kid = unverified_header.get("kid")
        if not kid:
            logger.warning("Token header missing kid")
            return None

        jwks = get_jwks(config.cognito_user_pool_id, config.aws_region)
        keys = jwks.get("keys", [])
        key = next((k for k in keys if k.get("kid") == kid), None)
        if not key:
            logger.warning("No matching JWKS key found for kid")
            return None

        public_key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(key))
        issuer = _get_cognito_issuer(config.cognito_user_pool_id, config.aws_region)

        claims = jwt.decode(
            token,
            public_key,
            algorithms=[key.get("alg", "RS256")],
            issuer=issuer,
            options={"verify_aud": False},
        )

        # Validate audience/client id for both id/access tokens
        aud = claims.get("aud")
        client_id = claims.get("client_id")
        if aud and aud != config.cognito_app_client_id:
            logger.warning("Token audience mismatch")
            return None
        if client_id and client_id != config.cognito_app_client_id:
            logger.warning("Token client_id mismatch")
            return None

        return claims
    except jwt.ExpiredSignatureError:
        logger.warning("Token expired")
        return None
    except Exception:
        logger.exception("Failed to verify token")
        return None


def extract_user_id_from_token(token: str) -> str | None:
    """Extract the user ID (sub) from a Cognito JWT with signature verification."""
    claims = _verify_and_decode_token(token)
    if not claims:
        return None
    return claims.get("sub")


def get_user_id_from_event(event: dict) -> str | None:
    """Extract user ID from API Gateway event.

    Works with both REST API (Cognito authorizer) and WebSocket (Lambda authorizer).
    """
    request_context = event.get("requestContext", {})

    # REST API with Cognito authorizer
    authorizer = request_context.get("authorizer", {})
    if "claims" in authorizer:
        return authorizer["claims"].get("sub")

    # WebSocket with Lambda authorizer
    if "principalId" in authorizer:
        return authorizer["principalId"]

    # Fallback: try Authorization header
    headers = event.get("headers") or {}
    auth_header = headers.get("Authorization") or headers.get("authorization", "")
    if auth_header.startswith("Bearer "):
        token = auth_header[7:]
        return extract_user_id_from_token(token)

    return None


def websocket_authorizer_handler(event, context):
    """Lambda authorizer for WebSocket API Gateway $connect route."""
    token = None

    # Token from query string
    query_params = event.get("queryStringParameters") or {}
    token = query_params.get("token")

    if not token:
        logger.warning("No token provided in WebSocket connect")
        return generate_policy(None, "Deny", event.get("methodArn", "*"))

    user_id = extract_user_id_from_token(token)
    if not user_id:
        logger.warning("Invalid token in WebSocket connect")
        return generate_policy(None, "Deny", event.get("methodArn", "*"))

    # For production: add full JWT signature verification using Cognito JWKS
    logger.info(f"WebSocket authorized for user: {user_id}")
    return generate_policy(user_id, "Allow", event.get("methodArn", "*"))


def generate_policy(principal_id: str | None, effect: str, resource: str) -> dict:
    """Generate an IAM policy document for API Gateway authorizer."""
    policy = {
        "principalId": principal_id or "unauthorized",
        "policyDocument": {
            "Version": "2012-10-17",
            "Statement": [
                {
                    "Action": "execute-api:Invoke",
                    "Effect": effect,
                    "Resource": resource,
                }
            ],
        },
    }
    if principal_id and effect == "Allow":
        policy["context"] = {"userId": principal_id}
    return policy
