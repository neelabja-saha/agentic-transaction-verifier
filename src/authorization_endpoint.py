from datetime import datetime, timezone
from src.verifier import verify_chain
from src.chain_constructor import reconstruct_chain


def authorize_transaction(chain: dict) -> dict:
    """
    Simulated card network authorization endpoint.
    Receives a built chain and returns an authorization decision.

    This simulates the integration point where a real Visa or
    Mastercard authorization API would call the verifier before
    settling an agent-initiated transaction.

    Args:
        chain — output from chain_constructor.build_chain()

    Returns:
        authorization_response dict
    """
    print("\n[authorization_endpoint] Transaction received for authorization")
    print(f"  Transaction ID : {chain['transaction']['transaction_id']}")
    print(f"  Agent          : {chain['transaction']['agent_id']}")
    print(f"  Merchant       : {chain['transaction']['merchant_name']}")
    print(f"  Category       : {chain['transaction']['merchant_category']}")
    print(f"  Amount         : ${chain['transaction']['amount']}")
    print(f"  Timestamp      : {chain['transaction']['timestamp']}")

    # Reconstruct ordered credential list
    credentials = reconstruct_chain(chain)

    # Call the verifier
    print("\n[authorization_endpoint] Calling verifier...")
    verdict = verify_chain(credentials, chain["transaction"])

    # Build authorization response
    response = _build_authorization_response(verdict, chain["transaction"])

    # Log the decision
    status_symbol = "✓" if response["authorized"] else "✗"
    print(f"\n[authorization_endpoint] Decision: {status_symbol} {verdict['decision']} "
          f"— {verdict['reason_code']}")

    return response


def _build_authorization_response(verdict: dict, transaction: dict) -> dict:
    """
    Build the authorization response returned to the caller.
    Mirrors the structure a real card network would return.
    """
    return {
        "authorized": verdict["decision"] == "APPROVED",
        "transaction_id": transaction["transaction_id"],
        "decision": verdict["decision"],
        "reason_code": verdict["reason_code"],
        "detail": verdict["detail"],
        "chain_depth_verified": verdict["chain_depth"],
        "scope_evaluation": verdict["scope_evaluation"],
        "chain_evaluation": verdict["chain_evaluation"],
        "authorized_at": datetime.now(timezone.utc).isoformat(),
        "network": "synthetic_card_network_v1"
    }


if __name__ == "__main__":
    from src.synthetic_data_generator import generate_full_chain_data
    from src.chain_constructor import build_chain

    print("[test] Generating synthetic chain data...")
    chain_data = generate_full_chain_data()

    print("\n[test] Building delegation chain...")
    chain = build_chain(chain_data)

    print("\n[test] Submitting to authorization endpoint...")
    response = authorize_transaction(chain)

    print(f"\n[test] Authorization response:")
    print(f"  Authorized : {response['authorized']}")
    print(f"  Decision   : {response['decision']}")
    print(f"  Reason     : {response['reason_code']}")
    print(f"  Detail     : {response['detail']}")
    print(f"  Network    : {response['network']}")