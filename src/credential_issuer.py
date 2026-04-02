import jwt
import uuid
from datetime import datetime, timezone, timedelta
from src.root_authority import load_private_key, load_public_key


ALGORITHM = "RS256"


def issue_credential(
    issuer_id: str,
    subject_id: str,
    scope: dict,
    validity_hours: int,
    chain_depth: int,
    signing_key=None
) -> str:
    """
    Issue a signed JWT credential from issuer to subject.

    Args:
        issuer_id      — identity of the issuing party (human or agent)
        subject_id     — identity of the party being delegated to
        scope          — dict of constraints: merchant_categories, spend_limit,
                         transaction_count, valid_from, valid_until
        validity_hours — how long this credential is valid for
        chain_depth    — depth of this credential in the chain (0 = human root)
        signing_key    — private key to sign with; defaults to root private key

    Returns:
        Signed JWT string
    """
    if signing_key is None:
        signing_key = load_private_key()

    now = datetime.now(timezone.utc)
    expiry = now + timedelta(hours=validity_hours)

    payload = {
        "jti": str(uuid.uuid4()),        # unique token ID
        "iss": issuer_id,                # issuer
        "sub": subject_id,               # subject (delegate)
        "iat": now,                      # issued at
        "exp": expiry,                   # expiry
        "chain_depth": chain_depth,      # position in delegation chain
        "scope": {
            "merchant_categories": scope.get("merchant_categories", []),
            "spend_limit": scope.get("spend_limit", 0.0),
            "transaction_count": scope.get("transaction_count", 0),
            "valid_from": scope.get("valid_from", now.isoformat()),
            "valid_until": scope.get("valid_until", expiry.isoformat()),
        }
    }

    token = jwt.encode(payload, signing_key, algorithm=ALGORITHM)
    print(f"[credential_issuer] Credential issued: {issuer_id} → {subject_id} "
          f"(depth {chain_depth}, expires {expiry.strftime('%Y-%m-%d %H:%M UTC')})")
    return token


def decode_credential(token: str) -> dict:
    """
    Decode and verify a JWT credential using the root public key.

    Args:
        token — signed JWT string

    Returns:
        Decoded payload as dict

    Raises:
        jwt.ExpiredSignatureError    — if credential is expired
        jwt.InvalidTokenError        — if signature is invalid or token is malformed
    """
    public_key = load_public_key()
    return jwt.decode(token, public_key, algorithms=[ALGORITHM])


def narrow_scope(parent_scope: dict, requested_scope: dict) -> dict:
    """
    Produce a narrowed scope — child scope cannot exceed parent scope.

    Rules:
        merchant_categories — intersection of parent and requested
        spend_limit         — minimum of parent and requested
        transaction_count   — minimum of parent and requested
        valid_until         — earliest of parent and requested
    """
    parent_categories = set(parent_scope.get("merchant_categories", []))
    requested_categories = set(requested_scope.get("merchant_categories", []))
    narrowed_categories = list(parent_categories & requested_categories) \
        if requested_categories else list(parent_categories)

    narrowed_spend = min(
        parent_scope.get("spend_limit", float("inf")),
        requested_scope.get("spend_limit", float("inf"))
    )

    narrowed_count = min(
        parent_scope.get("transaction_count", float("inf")),
        requested_scope.get("transaction_count", float("inf"))
    )

    parent_until = parent_scope.get("valid_until")
    requested_until = requested_scope.get("valid_until")
    if parent_until and requested_until:
        narrowed_until = min(parent_until, requested_until)
    else:
        narrowed_until = parent_until or requested_until

    return {
        "merchant_categories": narrowed_categories,
        "spend_limit": narrowed_spend,
        "transaction_count": narrowed_count,
        "valid_from": requested_scope.get("valid_from", parent_scope.get("valid_from")),
        "valid_until": narrowed_until,
    }


if __name__ == "__main__":
    # Quick test — issue a root credential from human to Agent 1
    root_scope = {
        "merchant_categories": ["travel", "dining"],
        "spend_limit": 500.0,
        "transaction_count": 20,
    }

    token = issue_credential(
        issuer_id="cardholder_001",
        subject_id="agent_001",
        scope=root_scope,
        validity_hours=720,   # 30 days
        chain_depth=0
    )

    print("\n[test] Decoding issued credential:")
    decoded = decode_credential(token)
    print(f"  issuer : {decoded['iss']}")
    print(f"  subject: {decoded['sub']}")
    print(f"  scope  : {decoded['scope']}")
    print(f"  depth  : {decoded['chain_depth']}")