import json
from src.synthetic_data_generator import generate_full_chain_data, generate_transaction
from src.chain_constructor import build_chain
from src.authorization_endpoint import authorize_transaction
from src.output_generator import (
    generate_signed_attestation,
    generate_json_verdict,
    save_outputs,
    print_verdict_summary
)


def run_scenario(scenario_name: str, chain_data: dict, patch_fn=None) -> dict:
    """
    Run a single demo scenario end to end.

    Args:
        scenario_name — label for the scenario (used in output filenames)
        chain_data    — output from generate_full_chain_data()
        patch_fn      — optional function to modify the chain after building,
                        used to simulate failure scenarios

    Returns:
        verdict dict
    """
    print("\n" + "=" * 60)
    print(f"  SCENARIO: {scenario_name.upper().replace('_', ' ')}")
    print("=" * 60)

    chain = build_chain(chain_data)

    # Apply patch if provided — used to simulate failure scenarios
    if patch_fn:
        chain = patch_fn(chain)

    response = authorize_transaction(chain)
    attestation = generate_signed_attestation(response)
    verdict = generate_json_verdict(response)
    save_outputs(attestation, verdict, scenario_name=scenario_name)
    print_verdict_summary(verdict)

    return verdict


def main():
    print("\n" + "=" * 60)
    print("  AGENTIC TRANSACTION VERIFIER — DEMO SCENARIOS")
    print("=" * 60)
    print("  Project 3 — Trust Layer SDK for Agentic Commerce")
    print("  All data is synthetic and simulated.")
    print("=" * 60)

    results = {}

    # ── Scenario 1: Happy path ──────────────────────────────────────────────
    chain_data = generate_full_chain_data(root_scope={
        "merchant_categories": ["travel", "dining", "hotels"],
        "spend_limit": 500.0,
        "transaction_count": 10,
        "validity_hours": 720
    })
    # Force transaction into a permitted category and amount
    chain_data["transaction"] = generate_transaction(
        agent_id=chain_data["agent3"]["agent_id"],
        merchant_category="travel",
        amount=150.0
    )
    results["happy_path"] = run_scenario("happy_path", chain_data)

    # ── Scenario 2: Scope narrowing ─────────────────────────────────────────
    # Agent 1 narrows to travel only — Agent 3 transacts at travel merchant
    chain_data = generate_full_chain_data(root_scope={
        "merchant_categories": ["travel", "dining", "hotels"],
        "spend_limit": 500.0,
        "transaction_count": 10,
        "validity_hours": 720
    })
    chain_data["transaction"] = generate_transaction(
        agent_id=chain_data["agent3"]["agent_id"],
        merchant_category="travel",
        amount=100.0
    )
    results["scope_narrowing"] = run_scenario("scope_narrowing", chain_data)

    # ── Scenario 3: Merchant category violation ─────────────────────────────
    chain_data = generate_full_chain_data(root_scope={
        "merchant_categories": ["travel", "hotels"],
        "spend_limit": 500.0,
        "transaction_count": 10,
        "validity_hours": 720
    })
    # Transaction at dining — not in permitted set
    chain_data["transaction"] = generate_transaction(
        agent_id=chain_data["agent3"]["agent_id"],
        merchant_category="dining",
        amount=80.0
    )
    results["merchant_category_violation"] = run_scenario(
        "merchant_category_violation", chain_data
    )

    # ── Scenario 4: Spend limit breach ─────────────────────────────────────
    chain_data = generate_full_chain_data(root_scope={
        "merchant_categories": ["travel", "dining", "hotels"],
        "spend_limit": 500.0,
        "transaction_count": 10,
        "validity_hours": 720
    })
    # Agent 2 narrows to $200 in chain_constructor — transaction exceeds that
    chain_data["transaction"] = generate_transaction(
        agent_id=chain_data["agent3"]["agent_id"],
        merchant_category="travel",
        amount=450.0
    )
    results["spend_limit_breach"] = run_scenario("spend_limit_breach", chain_data)

    # ── Scenario 5: Expired credential ─────────────────────────────────────
    # Build chain with an already-expired root scope
    from datetime import datetime, timezone, timedelta
    expired_time = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    chain_data = generate_full_chain_data(root_scope={
        "merchant_categories": ["travel", "dining"],
        "spend_limit": 500.0,
        "transaction_count": 10,
        "validity_hours": 0,      # expires immediately
        "valid_until": expired_time
    })
    chain_data["transaction"] = generate_transaction(
        agent_id=chain_data["agent3"]["agent_id"],
        merchant_category="travel",
        amount=100.0
    )
    results["expired_credential"] = run_scenario("expired_credential", chain_data)

    # ── Scenario 6: Chain break ─────────────────────────────────────────────
    # Break the chain by tampering with credential_1's iss field
    # after it is built — subject of credential_0 won't match
    def break_chain(chain: dict) -> dict:
        """Rebuild credential_1 with a fake issuer to break the chain link."""
        import jwt as _jwt
        parts = chain["credential_1"].split(".")
        import base64, json as _json
        padding = 4 - len(parts[1]) % 4
        decoded_payload = _json.loads(
            base64.urlsafe_b64decode(parts[1] + "=" * padding)
        )
        decoded_payload["iss"] = "agent_sub_INTRUDER_999"
        fake_payload = base64.urlsafe_b64encode(
            _json.dumps(decoded_payload).encode()
        ).rstrip(b"=").decode()
        chain["credential_1"] = f"{parts[0]}.{fake_payload}.{parts[2]}"
        return chain

    chain_data = generate_full_chain_data(root_scope={
        "merchant_categories": ["travel", "dining"],
        "spend_limit": 500.0,
        "transaction_count": 10,
        "validity_hours": 720
    })
    chain_data["transaction"] = generate_transaction(
        agent_id=chain_data["agent3"]["agent_id"],
        merchant_category="travel",
        amount=100.0
    )
    results["chain_break"] = run_scenario("chain_break", chain_data, patch_fn=break_chain)

    # ── Scenario 7: Transaction count cap ──────────────────────────────────
    chain_data = generate_full_chain_data(root_scope={
        "merchant_categories": ["travel", "dining"],
        "spend_limit": 500.0,
        "transaction_count": 5,
        "validity_hours": 720
    })
    # Set current_count to exceed the limit
    chain_data["transaction"] = generate_transaction(
        agent_id=chain_data["agent3"]["agent_id"],
        merchant_category="travel",
        amount=100.0
    )
    chain_data["transaction"]["current_count"] = 6
    results["transaction_count_cap"] = run_scenario("transaction_count_cap", chain_data)

    # ── Scenario 8: Tampered payload ────────────────────────────────────────
    def tamper_credential(chain: dict) -> dict:
        """Tamper with credential_1 by appending junk to the payload segment."""
        parts = chain["credential_1"].split(".")
        parts[1] = parts[1] + "TAMPERED"
        chain["credential_1"] = ".".join(parts)
        return chain

    chain_data = generate_full_chain_data(root_scope={
        "merchant_categories": ["travel", "dining"],
        "spend_limit": 500.0,
        "transaction_count": 10,
        "validity_hours": 720
    })
    chain_data["transaction"] = generate_transaction(
        agent_id=chain_data["agent3"]["agent_id"],
        merchant_category="travel",
        amount=100.0
    )
    results["tampered_payload"] = run_scenario(
        "tampered_payload", chain_data, patch_fn=tamper_credential
    )

    # ── Final summary ───────────────────────────────────────────────────────
    print("\n" + "=" * 60)
    print("  FINAL SUMMARY — ALL SCENARIOS")
    print("=" * 60)
    for scenario, verdict in results.items():
        symbol = "✓" if verdict["decision"] == "APPROVED" else "✗"
        print(f"  {symbol} {scenario:<35} {verdict['reason_code']}")
    print("=" * 60)
    print("  Output files written to output/")
    print("  Check output/ for attestation JWTs and JSON verdicts.")
    print("=" * 60)


if __name__ == "__main__":
    main()