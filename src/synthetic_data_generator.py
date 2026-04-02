import uuid
import random
from datetime import datetime, timezone, timedelta
from faker import Faker

fake = Faker()

MERCHANT_CATEGORIES = ["travel", "dining", "hotels", "retail", "entertainment", "transport"]

def generate_cardholder() -> dict:
    """Generate a synthetic cardholder profile."""
    return {
        "cardholder_id": f"cardholder_{uuid.uuid4().hex[:8]}",
        "name": fake.name(),
        "card_token": f"card_{uuid.uuid4().hex[:12]}",
        "created_at": datetime.now(timezone.utc).isoformat()
    }


def generate_agent(agent_level: int, parent_id: str) -> dict:
    """
    Generate a synthetic agent profile.

    Args:
        agent_level — 1 = root agent, 2 = sub-agent, 3 = sub-sub-agent
        parent_id   — ID of the parent agent or cardholder
    """
    level_labels = {1: "root", 2: "sub", 3: "subsub"}
    label = level_labels.get(agent_level, "unknown")

    return {
        "agent_id": f"agent_{label}_{uuid.uuid4().hex[:8]}",
        "agent_level": agent_level,
        "parent_id": parent_id,
        "created_at": datetime.now(timezone.utc).isoformat()
    }


def generate_scope(
    allowed_categories: list = None,
    spend_limit: float = None,
    transaction_count: int = None,
    validity_hours: int = None
) -> dict:
    """
    Generate a scope constraint dict.
    If parameters not supplied, random realistic values are used.
    """
    if allowed_categories is None:
        allowed_categories = random.sample(
            MERCHANT_CATEGORIES,
            k=random.randint(1, len(MERCHANT_CATEGORIES))
        )

    if spend_limit is None:
        spend_limit = round(random.choice([100, 200, 500, 1000, 2000]), 2)

    if transaction_count is None:
        transaction_count = random.choice([5, 10, 20, 50])

    if validity_hours is None:
        validity_hours = random.choice([24, 72, 168, 720])  # 1d, 3d, 7d, 30d

    now = datetime.now(timezone.utc)
    valid_until = now + timedelta(hours=validity_hours)

    return {
        "merchant_categories": allowed_categories,
        "spend_limit": spend_limit,
        "transaction_count": transaction_count,
        "valid_from": now.isoformat(),
        "valid_until": valid_until.isoformat()
    }


def generate_transaction(
    agent_id: str,
    merchant_category: str = None,
    amount: float = None
) -> dict:
    """
    Generate a synthetic transaction fired by a sub-sub-agent.

    Args:
        agent_id          — ID of the agent firing the transaction
        merchant_category — if None, randomly selected
        amount            — if None, randomly generated
    """
    if merchant_category is None:
        merchant_category = random.choice(MERCHANT_CATEGORIES)

    if amount is None:
        amount = round(random.uniform(10.0, 1500.0), 2)

    return {
        "transaction_id": f"txn_{uuid.uuid4().hex[:12]}",
        "agent_id": agent_id,
        "merchant_category": merchant_category,
        "amount": amount,
        "currency": "USD",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "merchant_name": fake.company(),
        "merchant_location": fake.city()
    }


def generate_full_chain_data(root_scope: dict = None) -> dict:
    """
    Generate a complete synthetic dataset for a 4-level delegation chain.
    Returns cardholder, all 3 agents, root scope, and a sample transaction.
    """
    cardholder = generate_cardholder()

    agent1 = generate_agent(agent_level=1, parent_id=cardholder["cardholder_id"])
    agent2 = generate_agent(agent_level=2, parent_id=agent1["agent_id"])
    agent3 = generate_agent(agent_level=3, parent_id=agent2["agent_id"])

    if root_scope is None:
        root_scope = generate_scope(
            allowed_categories=["travel", "dining", "hotels"],
            spend_limit=500.0,
            transaction_count=10,
            validity_hours=720
        )

    transaction = generate_transaction(agent_id=agent3["agent_id"])

    print(f"[synthetic_data_generator] Chain generated:")
    print(f"  Cardholder : {cardholder['cardholder_id']} ({cardholder['name']})")
    print(f"  Agent 1    : {agent1['agent_id']}")
    print(f"  Agent 2    : {agent2['agent_id']}")
    print(f"  Agent 3    : {agent3['agent_id']}")
    print(f"  Transaction: {transaction['transaction_id']} "
          f"— {transaction['merchant_category']} ${transaction['amount']}")

    return {
        "cardholder": cardholder,
        "agent1": agent1,
        "agent2": agent2,
        "agent3": agent3,
        "root_scope": root_scope,
        "transaction": transaction
    }


if __name__ == "__main__":
    data = generate_full_chain_data()
    print("\n[test] Sample transaction:")
    print(f"  ID       : {data['transaction']['transaction_id']}")
    print(f"  Category : {data['transaction']['merchant_category']}")
    print(f"  Amount   : ${data['transaction']['amount']}")
    print(f"  Merchant : {data['transaction']['merchant_name']}, "
          f"{data['transaction']['merchant_location']}")