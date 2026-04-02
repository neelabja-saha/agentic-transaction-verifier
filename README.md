# agentic-transaction-verifier

A credentialing and chain-verification SDK that plugs into card network authorization flows, so that agent-initiated transactions carry the same liability clarity as human-initiated ones.

**Project 3 of an ongoing portfolio of agentic AI systems.**
Built on synthetic, simulated data — nothing from production systems.

---

## What Problem Does This Solve?

Projects 1 and 2 of this portfolio established that LLM agents can act autonomously and that their outputs can be audited and scored for reliability. Project 3 addresses the next unsolved layer: what happens when those agents transact financially on a human's behalf?

Card networks today validate a single question: is this card valid, are there sufficient funds, does fraud scoring pass? They answer nothing about the delegation chain that produced the transaction.

In an agentic commerce world, the chain looks like this:

```
Human → Agent → Sub-agent → Sub-sub-agent → Transaction
```

The card network sees only the last arrow. It has no visibility into whether the human actually authorised the agent, whether each delegation step stayed within the scope the human defined, or whether the transaction itself is within permitted constraints.

This is the trust gap. The agentic-transaction-verifier closes it.

---

## Architecture — 7 Components

```
Root Authority
    Generates RSA key pair (synthetic issuing bank)
    Signs the human cardholder's root credential
        │
        ▼
Credential Issuer
    Issues a signed JWT at each delegation level
    Scope can only narrow down the chain — never widen
        │
        ▼
Synthetic Data Generator
    Produces cardholders, agents, and transactions
    Configurable parameters, fully randomised
        │
        ▼
Chain Constructor
    Reconstructs the full 4-level chain from sub-sub-agent upward
    Assembles ordered JWT list for the Verifier
        │
        ▼
Verifier  ← core of the SDK
    Validates signatures, chain integrity, and all 4 scope constraints
    Returns signed attestation + structured JSON verdict
        │
        ▼
Simulated Authorization Endpoint
    Mocks the card network authorization API call
    Receives chain + transaction → calls Verifier → returns decision
        │
        ▼
Output Generator
    Signed attestation JWT — tamper-resistant pass/fail record
    Structured JSON verdict — full chain evaluation, per-constraint results
```

---

## Delegation Chain — 4 Levels

| Level | Identity | Issues Credential To | Scope Authority |
|---|---|---|---|
| 0 | Human cardholder (root) | Agent 1 | Sets maximum scope — cannot be exceeded downstream |
| 1 | Agent 1 (root agent) | Agent 2 (sub-agent) | Can pass full scope or narrow it — cannot widen |
| 2 | Agent 2 (sub-agent) | Agent 3 (sub-sub-agent) | Can pass full scope or narrow it — cannot widen |
| 3 | Agent 3 (sub-sub-agent) | Fires transaction | Operates within final scope — this is what gets verified |

---

## Scope Constraints

Agent 3 fires the transaction. The Verifier evaluates all 4 constraints across every level of the chain before returning a decision.

| Constraint | Enforcement Rule |
|---|---|
| Merchant category | Transaction MCC must appear in the intersection of all permitted sets down the chain |
| Spend limit | Transaction amount must not exceed the minimum spend limit across all chain levels |
| Time window | Transaction timestamp must fall within the validity window of every JWT in the chain |
| Transaction count | Running count for Agent 3 must not exceed the permitted maximum |

---

## Verifier — What It Checks

The Verifier runs 7 checks in sequence. The first failure encountered stops the chain and returns a rejection.

1. **Signature validity** — each JWT verified against the issuing party's public key
2. **Chain integrity** — each JWT's subject matches the next JWT's issuer; no gaps or substitutions
3. **Expiry** — no credential in the chain is expired at transaction time
4. **Merchant category** — transaction MCC within the permitted set at every chain level
5. **Spend limit** — transaction amount does not exceed the most restrictive limit in the chain
6. **Time window** — transaction timestamp within the validity window of every credential
7. **Transaction count** — Agent 3's running count has not exceeded the permitted maximum

---

## Outputs

**Signed Attestation**
A JWT signed by the root authority. Tamper-resistant — can be verified by any party with the root public key.

```json
{
  "transaction_id": "txn_8f3a...",
  "decision": "REJECTED",
  "reason_code": "SPEND_LIMIT_VIOLATION",
  "chain_depth": 4,
  "verified_at": "2026-03-15T14:32:01Z"
}
```

**Structured JSON Verdict**
Full chain evaluation with per-constraint results and violation detail.

```json
{
  "transaction_id": "txn_8f3a...",
  "decision": "REJECTED",
  "reason_code": "SPEND_LIMIT_VIOLATION",
  "chain": [
    { "level": 0, "identity": "cardholder_synthetic_001", "signature": "VALID", "expired": false },
    { "level": 1, "identity": "agent_root_042", "signature": "VALID", "expired": false },
    { "level": 2, "identity": "agent_sub_017", "signature": "VALID", "expired": false },
    { "level": 3, "identity": "agent_subsub_003", "signature": "VALID", "expired": false }
  ],
  "scope_evaluation": {
    "merchant_category": { "permitted": ["travel", "dining"], "transaction": "travel", "result": "PASS" },
    "spend_limit": { "most_restrictive": 200.00, "transaction_amount": 347.50, "result": "FAIL", "violation_at_level": 2 },
    "time_window": { "result": "PASS" },
    "transaction_count": { "permitted": 10, "current_count": 4, "result": "PASS" }
  },
  "verified_at": "2026-03-15T14:32:01Z"
}
```

---

## Reason Codes

| Code | Meaning |
|---|---|
| `CHAIN_VALID` | All checks passed — transaction approved |
| `SIGNATURE_INVALID` | JWT signature failed verification — credential tampered or unrecognised key |
| `CHAIN_BROKEN` | Subject/issuer mismatch — gap or substitution in delegation |
| `CREDENTIAL_EXPIRED` | One or more credentials expired at transaction time |
| `MERCHANT_CATEGORY_VIOLATION` | Transaction MCC outside permitted set |
| `SPEND_LIMIT_VIOLATION` | Transaction amount exceeds most restrictive chain limit |
| `TIME_WINDOW_VIOLATION` | Transaction timestamp outside a credential's validity window |
| `TRANSACTION_COUNT_EXCEEDED` | Agent 3 has exceeded its permitted transaction count |

---

## Demo Scenarios

`main.py` runs 8 scenarios at startup. Each produces a signed attestation and JSON verdict.

| Scenario | What It Tests | Expected Decision |
|---|---|---|
| Happy path | Valid 4-level chain, all constraints satisfied | APPROVED — CHAIN_VALID |
| Scope narrowing | Agent 1 narrows category; Agent 3 transacts within narrowed scope | APPROVED |
| Merchant category violation | Agent 3 transacts outside permitted category | REJECTED — MERCHANT_CATEGORY_VIOLATION |
| Spend limit breach | Agent 3 exceeds most restrictive chain limit | REJECTED — SPEND_LIMIT_VIOLATION |
| Expired credential | Agent 2 credential expired at transaction time | REJECTED — CREDENTIAL_EXPIRED |
| Chain break | Agent 3 issuer does not match Agent 2 subject | REJECTED — CHAIN_BROKEN |
| Transaction count cap | Agent 3 fires transaction 11, limit is 10 | REJECTED — TRANSACTION_COUNT_EXCEEDED |
| Tampered payload | Agent 2 JWT payload modified after signing | REJECTED — SIGNATURE_INVALID |

---

## Project Structure

```
agentic-transaction-verifier/
├── main.py                          # Orchestrator — runs all 8 demo scenarios
├── requirements.txt
├── .env.example
├── docs/
│   ├── PRD.md
│   └── PM_RETROSPECTIVE.md
└── src/
    ├── root_authority.py            # RSA key pair generation, root credential issuance
    ├── credential_issuer.py         # JWT issuance at each delegation level
    ├── synthetic_data_generator.py  # Cardholders, agents, transactions
    ├── chain_constructor.py         # Reconstruct 4-level chain from sub-sub-agent upward
    ├── verifier.py                  # Core — signature, chain integrity, scope verification
    ├── authorization_endpoint.py    # Simulated card network authorization mock
    └── output_generator.py          # Signed attestation + structured JSON verdict
```

---

## Setup

**Prerequisites**
- Python 3.11+

**Install dependencies**
```
pip install -r requirements.txt
```

**Configure environment**
```
cp .env.example .env
```

**Run**
```
python main.py
```

All 8 demo scenarios run automatically. Outputs written to `output/` as attestation JWTs and JSON verdict files.

---

## Requirements

```
PyJWT
cryptography
python-dotenv
faker
pytest
```

---

## Design Decisions and Trade-offs

**Why JWT over a full PKI?**
PKI (Public Key Infrastructure) with a proper Certificate Authority is the production-grade answer — it adds revocation lists, cross-organisation trust hierarchies, and certificate lifecycle management. For a portfolio demonstration, JWT with RS256 signing achieves the same core proof: a credential is issued, signed, and verifiable without the issuer being present at verification time. The synthetic RSA key pair plays the role of the issuing bank. V2 will introduce a proper CA structure.

**Why scope can only narrow down the chain?**
A sub-agent cannot grant permissions its parent didn't have. This is the principle of least privilege applied to delegation. If Agent 1 is permitted to transact at travel merchants only, Agent 2 cannot re-grant dining permissions — even if the human's root credential originally included dining. The Verifier enforces this by taking the intersection of permitted sets, not the union.

**Why 7 sequential checks rather than parallel evaluation?**
Signature validity and chain integrity are prerequisites — there is no point evaluating scope constraints against a chain that may have been tampered with or constructed fraudulently. Failing fast on the most fundamental checks also produces cleaner, more actionable reason codes for the merchant.

**Why a simulated authorization endpoint rather than direct Verifier calls?**
The endpoint makes the integration point explicit. In production, Visa or Mastercard's authorization API would call an equivalent endpoint before settling a transaction. Simulating it here demonstrates where the SDK plugs in — the architecture is not hypothetical.

---

## PM Retrospective

See `docs/PM_RETROSPECTIVE.md` for the full log of design decisions, edge cases discovered during development, and planned enhancements.

---

## Related Projects

- [data-ingestion-agent](https://github.com/neelabja-saha/data-ingestion-agent) — Project 1: autonomous pipeline failure detection and RCA
- [hallucination-auditor-metaagent](https://github.com/neelabja-saha/hallucination-auditor-metaagent) — Project 2: reliability auditing and scoring for LLM agent outputs

---

## Roadmap (V2)

- Credential revocation — real-time revocation list; Verifier checks revocation status before approving
- Full PKI hierarchy — replace synthetic RSA key pair with a proper Certificate Authority structure
- Visa / Mastercard sandbox integration — replace simulated endpoint with real network sandbox APIs
- Multi-agent topology — support non-linear delegation (one agent delegating to multiple sub-agents in parallel)
- Delegation audit trail — tamper-resistant log of every delegation event and verification call
- Know Your Agent (KYA) registry — persistent agent identity store with onboarding and reputation scoring
