import jwt
import json
import os
from datetime import datetime, timezone
from src.root_authority import load_private_key


ALGORITHM = "RS256"
OUTPUT_DIR = "output"


def generate_signed_attestation(authorization_response: dict) -> str:
    private_key = load_private_key()
    now = datetime.now(timezone.utc)

    payload = {
        "iss": "synthetic_card_network_v1",
        "iat": now,
        "transaction_id": authorization_response["transaction_id"],
        "decision": authorization_response["decision"],
        "reason_code": authorization_response["reason_code"],
        "chain_depth_verified": authorization_response["chain_depth_verified"],
        "authorized_at": authorization_response["authorized_at"]
    }

    attestation = jwt.encode(payload, private_key, algorithm=ALGORITHM)
    print(f"[output_generator] Signed attestation generated for "
          f"{authorization_response['transaction_id']}")
    return attestation


def generate_json_verdict(authorization_response: dict) -> dict:
    return {
        "transaction_id": authorization_response["transaction_id"],
        "decision": authorization_response["decision"],
        "reason_code": authorization_response["reason_code"],
        "detail": authorization_response["detail"],
        "chain_depth_verified": authorization_response["chain_depth_verified"],
        "chain_evaluation": authorization_response["chain_evaluation"],
        "scope_evaluation": authorization_response["scope_evaluation"],
        "authorized_at": authorization_response["authorized_at"],
        "network": authorization_response["network"],
        "generated_at": datetime.now(timezone.utc).isoformat()
    }


def save_outputs(attestation: str, verdict: dict, scenario_name: str = "default") -> dict:
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    attestation_filename = f"{OUTPUT_DIR}/{scenario_name}_attestation_{timestamp}.jwt"
    verdict_filename = f"{OUTPUT_DIR}/{scenario_name}_verdict_{timestamp}.json"

    with open(attestation_filename, "w") as f:
        f.write(attestation)

    with open(verdict_filename, "w") as f:
        json.dump(verdict, f, indent=2)

    print(f"[output_generator] Attestation saved -> {attestation_filename}")
    print(f"[output_generator] Verdict saved     -> {verdict_filename}")

    return {
        "attestation_path": attestation_filename,
        "verdict_path": verdict_filename
    }


def print_verdict_summary(verdict: dict) -> None:
    decision_symbol = "+" if verdict["decision"] == "APPROVED" else "x"

    print("\n" + "=" * 60)
    print(f"  VERDICT SUMMARY")
    print("=" * 60)
    print(f"  Transaction : {verdict['transaction_id']}")
    print(f"  Decision    : [{decision_symbol}] {verdict['decision']}")
    print(f"  Reason      : {verdict['reason_code']}")
    print(f"  Detail      : {verdict['detail']}")
    print(f"  Chain depth : {verdict['chain_depth_verified']} levels verified")
    print(f"  Verified at : {verdict['authorized_at']}")
    print("\n  Scope evaluation:")
    for constraint, result in verdict["scope_evaluation"].items():
        status = "+" if result["result"] == "PASS" else "x"
        print(f"    [{status}] {constraint}: {result['result']}")
    print("=" * 60)


if __name__ == "__main__":
    from src.synthetic_data_generator import generate_full_chain_data
    from src.chain_constructor import build_chain
    from src.authorization_endpoint import authorize_transaction

    print("[test] Running full pipeline...")
    chain_data = generate_full_chain_data()
    chain = build_chain(chain_data)
    response = authorize_transaction(chain)

    print("\n[test] Generating outputs...")
    attestation = generate_signed_attestation(response)
    verdict = generate_json_verdict(response)

    paths = save_outputs(attestation, verdict, scenario_name="test_run")
    print_verdict_summary(verdict)

    print(f"\n[test] Files written:")
    print(f"  {paths['attestation_path']}")
    print(f"  {paths['verdict_path']}")