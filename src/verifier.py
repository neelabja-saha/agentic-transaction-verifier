import jwt
from datetime import datetime, timezone
from src.credential_issuer import decode_credential
from src.root_authority import load_public_key


ALGORITHM = "RS256"


def verify_chain(credentials: list, transaction: dict) -> dict:
    chain_evaluation = []
    now = datetime.now(timezone.utc)
    decoded_credentials = []

    for i, token in enumerate(credentials):
        try:
            decoded = decode_credential(token)
            chain_evaluation.append({
                "level": i,
                "iss": decoded["iss"],
                "sub": decoded["sub"],
                "chain_depth": decoded["chain_depth"],
                "signature": "VALID",
                "expired": False
            })
            decoded_credentials.append(decoded)

        except jwt.ExpiredSignatureError:
            chain_evaluation.append({"level": i, "signature": "VALID", "expired": True})
            return _build_verdict(
                decision="REJECTED",
                reason_code="CREDENTIAL_EXPIRED",
                chain_evaluation=chain_evaluation,
                scope_evaluation={},
                transaction=transaction,
                detail=f"Credential at level {i} is expired"
            )

        except jwt.InvalidTokenError as e:
            chain_evaluation.append({"level": i, "signature": "INVALID", "expired": False})
            return _build_verdict(
                decision="REJECTED",
                reason_code="SIGNATURE_INVALID",
                chain_evaluation=chain_evaluation,
                scope_evaluation={},
                transaction=transaction,
                detail=f"Credential at level {i} failed signature verification: {str(e)}"
            )

    for i in range(len(decoded_credentials) - 1):
        current_sub = decoded_credentials[i]["sub"]
        next_iss = decoded_credentials[i + 1]["iss"]
        if current_sub != next_iss:
            return _build_verdict(
                decision="REJECTED",
                reason_code="CHAIN_BROKEN",
                chain_evaluation=chain_evaluation,
                scope_evaluation={},
                transaction=transaction,
                detail=f"Chain broken between level {i} and {i + 1}: "
                       f"sub '{current_sub}' does not match iss '{next_iss}'"
            )

    all_scopes = [d["scope"] for d in decoded_credentials]
    scope_evaluation = {}

    permitted_categories = set(all_scopes[0]["merchant_categories"])
    for scope in all_scopes[1:]:
        permitted_categories &= set(scope["merchant_categories"])

    txn_category = transaction["merchant_category"]
    category_pass = txn_category in permitted_categories
    scope_evaluation["merchant_category"] = {
        "permitted": list(permitted_categories),
        "transaction": txn_category,
        "result": "PASS" if category_pass else "FAIL"
    }

    if not category_pass:
        return _build_verdict(
            decision="REJECTED",
            reason_code="MERCHANT_CATEGORY_VIOLATION",
            chain_evaluation=chain_evaluation,
            scope_evaluation=scope_evaluation,
            transaction=transaction,
            detail=f"Transaction category '{txn_category}' not in permitted set: "
                   f"{list(permitted_categories)}"
        )

    most_restrictive_limit = min(s["spend_limit"] for s in all_scopes)
    txn_amount = transaction["amount"]
    spend_pass = txn_amount <= most_restrictive_limit
    scope_evaluation["spend_limit"] = {
        "most_restrictive": most_restrictive_limit,
        "transaction_amount": txn_amount,
        "result": "PASS" if spend_pass else "FAIL"
    }

    if not spend_pass:
        return _build_verdict(
            decision="REJECTED",
            reason_code="SPEND_LIMIT_VIOLATION",
            chain_evaluation=chain_evaluation,
            scope_evaluation=scope_evaluation,
            transaction=transaction,
            detail=f"Transaction amount ${txn_amount} exceeds most restrictive "
                   f"chain limit ${most_restrictive_limit}"
        )

    time_pass = True
    time_fail_detail = ""
    for i, scope in enumerate(all_scopes):
        valid_until = datetime.fromisoformat(scope["valid_until"])
        if valid_until.tzinfo is None:
            valid_until = valid_until.replace(tzinfo=timezone.utc)
        if now > valid_until:
            time_pass = False
            time_fail_detail = (
                f"Credential at level {i} validity window "
                f"expired at {scope['valid_until']}"
            )
            break

    scope_evaluation["time_window"] = {
        "result": "PASS" if time_pass else "FAIL",
        "detail": (
            time_fail_detail if not time_pass
            else "All credentials within validity window"
        )
    }

    if not time_pass:
        return _build_verdict(
            decision="REJECTED",
            reason_code="TIME_WINDOW_VIOLATION",
            chain_evaluation=chain_evaluation,
            scope_evaluation=scope_evaluation,
            transaction=transaction,
            detail=time_fail_detail
        )

    most_restrictive_count = min(s["transaction_count"] for s in all_scopes)
    current_count = transaction.get("current_count", 0)
    count_pass = current_count < most_restrictive_count
    scope_evaluation["transaction_count"] = {
        "permitted": most_restrictive_count,
        "current_count": current_count,
        "result": "PASS" if count_pass else "FAIL"
    }

    if not count_pass:
        return _build_verdict(
            decision="REJECTED",
            reason_code="TRANSACTION_COUNT_EXCEEDED",
            chain_evaluation=chain_evaluation,
            scope_evaluation=scope_evaluation,
            transaction=transaction,
            detail=f"Agent has reached transaction limit of {most_restrictive_count}"
        )

    return _build_verdict(
        decision="APPROVED",
        reason_code="CHAIN_VALID",
        chain_evaluation=chain_evaluation,
        scope_evaluation=scope_evaluation,
        transaction=transaction,
        detail="All checks passed — chain valid, all scope constraints satisfied"
    )


def _build_verdict(
    decision: str,
    reason_code: str,
    chain_evaluation: list,
    scope_evaluation: dict,
    transaction: dict,
    detail: str
) -> dict:
    return {
        "transaction_id": transaction["transaction_id"],
        "decision": decision,
        "reason_code": reason_code,
        "detail": detail,
        "chain_depth": len(chain_evaluation),
        "chain_evaluation": chain_evaluation,
        "scope_evaluation": scope_evaluation,
        "verified_at": datetime.now(timezone.utc).isoformat()
    }


if __name__ == "__main__":
    from src.synthetic_data_generator import generate_full_chain_data
    from src.chain_constructor import build_chain, reconstruct_chain

    print("[test] Building chain...")
    chain_data = generate_full_chain_data()
    chain = build_chain(chain_data)
    credentials = reconstruct_chain(chain)

    print("\n[test] Running verification — happy path...")
    verdict = verify_chain(credentials, chain["transaction"])
    print(f"\n  Decision   : {verdict['decision']}")
    print(f"  Reason     : {verdict['reason_code']}")
    print(f"  Detail     : {verdict['detail']}")
    print(f"  Verified at: {verdict['verified_at']}")