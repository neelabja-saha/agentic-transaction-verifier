from src.credential_issuer import issue_credential, narrow_scope, decode_credential


def build_chain(chain_data: dict) -> dict:
    """
    Build a 4-level delegation chain from synthetic chain data.
    Issues a JWT credential at each level, narrowing scope at each step.

    Args:
        chain_data — output from synthetic_data_generator.generate_full_chain_data()

    Returns:
        dict containing all 4 credentials and the transaction
    """
    cardholder = chain_data["cardholder"]
    agent1 = chain_data["agent1"]
    agent2 = chain_data["agent2"]
    agent3 = chain_data["agent3"]
    root_scope = chain_data["root_scope"]
    transaction = chain_data["transaction"]

    # Level 0 — Human → Agent 1
    # Full root scope passed to Agent 1
    print("\n[chain_constructor] Issuing Level 0 credential: Human → Agent 1")
    credential_0 = issue_credential(
        issuer_id=cardholder["cardholder_id"],
        subject_id=agent1["agent_id"],
        scope=root_scope,
        validity_hours=720,      # 30 days
        chain_depth=0
    )

    # Level 1 — Agent 1 → Agent 2
    # Agent 1 narrows scope before passing to Agent 2
    decoded_0 = decode_credential(credential_0)
    agent1_requested_scope = narrow_scope(
        parent_scope=decoded_0["scope"],
        requested_scope={
            "merchant_categories": decoded_0["scope"]["merchant_categories"],
            "spend_limit": decoded_0["scope"]["spend_limit"],
            "transaction_count": decoded_0["scope"]["transaction_count"],
            "valid_until": decoded_0["scope"]["valid_until"]
        }
    )

    print("[chain_constructor] Issuing Level 1 credential: Agent 1 → Agent 2")
    credential_1 = issue_credential(
        issuer_id=agent1["agent_id"],
        subject_id=agent2["agent_id"],
        scope=agent1_requested_scope,
        validity_hours=168,      # 7 days
        chain_depth=1
    )

    # Level 2 — Agent 2 → Agent 3
    # Agent 2 narrows scope further before passing to Agent 3
    decoded_1 = decode_credential(credential_1)
    agent2_requested_scope = narrow_scope(
        parent_scope=decoded_1["scope"],
        requested_scope={
            "merchant_categories": decoded_1["scope"]["merchant_categories"],
            "spend_limit": min(decoded_1["scope"]["spend_limit"], 200.0),
            "transaction_count": min(decoded_1["scope"]["transaction_count"], 5),
            "valid_until": decoded_1["scope"]["valid_until"]
        }
    )

    print("[chain_constructor] Issuing Level 2 credential: Agent 2 → Agent 3")
    credential_2 = issue_credential(
        issuer_id=agent2["agent_id"],
        subject_id=agent3["agent_id"],
        scope=agent2_requested_scope,
        validity_hours=24,       # 1 day
        chain_depth=2
    )

    print("[chain_constructor] Chain built successfully — 3 credentials issued")
    print(f"  Level 0: {cardholder['cardholder_id']} → {agent1['agent_id']}")
    print(f"  Level 1: {agent1['agent_id']} → {agent2['agent_id']}")
    print(f"  Level 2: {agent2['agent_id']} → {agent3['agent_id']}")

    return {
        "credential_0": credential_0,   # Human → Agent 1
        "credential_1": credential_1,   # Agent 1 → Agent 2
        "credential_2": credential_2,   # Agent 2 → Agent 3
        "transaction": transaction,
        "cardholder": cardholder,
        "agent1": agent1,
        "agent2": agent2,
        "agent3": agent3
    }


def reconstruct_chain(chain: dict) -> list:
    """
    Reconstruct the ordered list of credentials from the chain dict.
    Returns credentials in order from root (Level 0) to leaf (Level 2).

    Args:
        chain — output from build_chain()

    Returns:
        Ordered list of JWT strings [credential_0, credential_1, credential_2]
    """
    return [
        chain["credential_0"],
        chain["credential_1"],
        chain["credential_2"]
    ]


if __name__ == "__main__":
    from src.synthetic_data_generator import generate_full_chain_data

    print("[test] Generating synthetic chain data...")
    chain_data = generate_full_chain_data()

    print("\n[test] Building delegation chain...")
    chain = build_chain(chain_data)

    print("\n[test] Reconstructing ordered credential list...")
    credentials = reconstruct_chain(chain)
    print(f"  Credentials in chain: {len(credentials)}")

    from src.credential_issuer import decode_credential
    for i, cred in enumerate(credentials):
        decoded = decode_credential(cred)
        print(f"\n  Credential {i}:")
        print(f"    iss        : {decoded['iss']}")
        print(f"    sub        : {decoded['sub']}")
        print(f"    chain_depth: {decoded['chain_depth']}")
        print(f"    spend_limit: ${decoded['scope']['spend_limit']}")
        print(f"    categories : {decoded['scope']['merchant_categories']}")