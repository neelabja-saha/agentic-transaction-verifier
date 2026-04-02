# PRD — agentic-transaction-verifier

**Project 3 of an ongoing portfolio of agentic AI systems.**
Trust Layer SDK — Card Network as Validator for Agent-Initiated Transactions

**Version:** 1.0
**Status:** Draft
**Date:** March 2026

---

## 1. One-Sentence Definition

A credentialing and chain-verification SDK that plugs into card network authorization flows, so that agent-initiated transactions carry the same liability clarity as human-initiated ones.

---

## 2. Problem

### 2.1 Context

Projects 1 and 2 of this portfolio established two things:

- **Project 1 — data-ingestion-agent:** LLM agents can autonomously run root cause analysis, generate reports, and take operational actions without human intervention.
- **Project 2 — hallucination-auditor-metaagent:** The outputs of those agents can be audited, scored for reliability, and improved through a structured meta-agent pipeline.

Project 3 addresses the next unsolved layer: what happens when those agents transact financially on a human's behalf?

### 2.2 The Gap

Card networks today validate a single question: is this card valid, are there sufficient funds, does fraud scoring pass? They answer nothing about the delegation chain that produced the transaction.

In an agentic commerce world, the chain looks like this:

```
Human → Agent → Sub-agent → Sub-sub-agent → Transaction
```

The card network sees only the last arrow. It has no visibility into:

- Whether the human actually authorised the agent that initiated this chain
- Whether each delegation step stayed within the scope the human defined
- Whether any credential in the chain has expired or been revoked
- Whether the transaction itself is within the permitted merchant category, spend limit, time window, or transaction count

This is the problem Mastercard's CDO named directly: *"How can merchants know the consumer authorized the agent? How can they know the agent carried out the instructions correctly?"* The agentic-transaction-verifier builds the infrastructure to answer both questions.

### 2.3 Why Existing Solutions Fall Short

| Existing Approach | What It Does | Where It Breaks |
|---|---|---|
| Pre-flight KYC (Trulioo, Sumsub) | Verifies identity once at onboarding | Does not verify delegation chain at action time |
| On-chain registries (ERC-8004) | Stores agent credentials on blockchain | Cannot reach enterprise web2 authorization flows |
| Enterprise NHI tools (Oasis, Aembit) | Governs service account access | Governs access, not provenance or scope at transaction time |
| Mastercard Verifiable Intent | Cryptographic link of identity + intent | Early-stage; no open standard; no chain depth beyond 1 level |

---

## 3. Goal

Build a working SDK — in Python, on synthetic data — that demonstrates end-to-end delegation chain credentialing and verification, simulating the authorization call a card network would make before settling an agent-initiated transaction.

This is a portfolio and concept-demonstration project. It is not connected to production systems. All cardholder identities, agent identities, and transactions are synthetic.

---

## 4. Scope — V1

### 4.1 In Scope

- JWT-based credential issuance for a 4-level delegation chain (Human → Agent → Sub-agent → Sub-sub-agent)
- Scope constraint enforcement across 4 dimensions: merchant category, spend limit per transaction, time window (expiry), number of transactions allowed
- Chain verification at simulated transaction time — full chain reconstructed and validated before authorization
- Signed attestation output: pass/fail with reason code
- Structured JSON verdict output: full chain state, scope evaluation per constraint, violation detail
- Synthetic data generator for cardholders, agents, and transactions
- Simulated card network authorization endpoint (mock)
- PM Retrospective as a living log throughout development

### 4.2 Out of Scope — V1

- Real card network integration (Visa, Mastercard APIs)
- Production PKI / Certificate Authority infrastructure
- Credential revocation (V2)
- UI or dashboard — SDK outputs only
- Multi-agent topology — non-linear delegation (V2)
- Auditing agents beyond the synthetic chain defined in this project

---

## 5. Architecture

### 5.1 Technology Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Credential format | JWT (JSON Web Token) | Lightweight, Python-native via PyJWT, maps to how real agentic credential systems work (incl. Mastercard Verifiable Intent) |
| Signing algorithm | RS256 (RSA + SHA-256) | Asymmetric — verifier needs only the public key; private key never leaves the issuing authority |
| Root authority | Synthetic RSA key pair | Simulates the issuing bank in production; generated locally, not connected to any real PKI |
| Language | Python 3.11+ | Consistent with Projects 1 and 2 |
| Data | Synthetic, simulated | Consistent with portfolio convention; no production data |
| Output formats | Signed attestation + structured JSON | Machine-readable; suitable for downstream integration demonstration |

### 5.2 Component Map

**Root Authority**
Generates and holds the RSA key pair that acts as the root trust anchor. Issues the first credential to the human cardholder. In production this role would be played by the issuing bank. Exposes a public key that the Verifier uses to validate signatures.

**Credential Issuer**
Issues a signed JWT at each delegation level. Each JWT contains: issuer identity, subject identity (the agent being delegated to), scope constraints inherited and optionally narrowed from the parent credential, issued-at and expiry timestamps, and a chain depth indicator. A sub-agent cannot grant wider scope than it received — scope can only narrow down the chain, never widen.

**Synthetic Data Generator**
Produces: synthetic cardholder profiles (name, card token, root credential), synthetic agent profiles (agent ID, type, parent agent ID), synthetic transactions (merchant category, amount, timestamp). All data is randomly generated with configurable parameters.

**Chain Constructor**
Given a transaction fired by a sub-sub-agent, reconstructs the full 4-level chain by traversing parent agent references. Assembles the ordered list of JWTs — human credential, Agent 1 credential, Agent 2 credential, Agent 3 credential — for presentation to the Verifier.

**Verifier**
The core of the SDK. Receives the chain of JWTs and the proposed transaction. Validates signature validity, chain integrity, expiry, and all 4 scope constraints in sequence. Returns a signed attestation and a structured JSON verdict.

**Simulated Authorization Endpoint**
A mock of the card network authorization call. Receives the chain + transaction, calls the Verifier, and returns an authorization decision. Simulates the integration point where the real Visa or Mastercard authorization API would sit.

**Output Generator**
Formats the Verifier output into: (1) a signed attestation JWT — tamper-resistant pass/fail record signed by the root authority; (2) a structured JSON verdict — full chain evaluation, per-constraint scope results, and violation detail if any.

---

## 6. Delegation Chain — 4 Levels

| Level | Identity | Issues Credential To | Scope Authority |
|---|---|---|---|
| 0 | Human cardholder (root) | Agent 1 | Sets maximum scope — cannot be exceeded by any downstream agent |
| 1 | Agent 1 (root agent) | Agent 2 (sub-agent) | Can pass full scope or narrow it — cannot widen |
| 2 | Agent 2 (sub-agent) | Agent 3 (sub-sub-agent) | Can pass full scope or narrow it — cannot widen |
| 3 | Agent 3 (sub-sub-agent) | Fires transaction | Operates within final scope — transaction is what gets verified |

---

## 7. Scope Constraints

| Constraint | Type | Enforcement Rule | Example |
|---|---|---|---|
| Merchant category | Allowlist | Transaction MCC must appear in the intersection of all permitted sets down the chain | Human permits travel + dining; Agent 1 narrows to travel only; Agent 3 cannot transact at a restaurant |
| Spend limit | Ceiling | Transaction amount must not exceed the minimum spend limit across all chain levels | Human sets $500; Agent 2 narrows to $200; Agent 3 cannot transact above $200 |
| Time window | Expiry | Transaction timestamp must fall within the validity window of every JWT in the chain | Human credential valid 30 days; Agent 1 credential valid 7 days; transaction must occur within 7 days |
| Transaction count | Counter | Running count for Agent 3 must not exceed the permitted maximum | Agent 3 permitted 10 transactions; transaction 11 is rejected regardless of other constraints |

---

## 8. Outputs

### 8.1 Signed Attestation

A JWT signed by the root authority. Contains:

- `transaction_id` — unique identifier for the transaction
- `decision` — `APPROVED` or `REJECTED`
- `reason_code` — see reason codes below
- `verified_at` — timestamp of verification
- `chain_depth` — number of levels verified

The attestation is itself signed — tamper-resistant and verifiable by any party holding the root public key.

### 8.2 Structured JSON Verdict

A detailed machine-readable record containing:

- Full chain: ordered list of agent identities and credential metadata
- Per-level signature verification result
- Per-constraint evaluation: permitted value, transaction value, result (pass/fail), violation detail if any
- Final decision and reason code
- Verification timestamp

---

## 9. Failure Modes the SDK Must Handle

| Failure Mode | Description | Expected Reason Code |
|---|---|---|
| Signature invalid | Any JWT tampered with or signed by an unrecognised key | `SIGNATURE_INVALID` — level indicated |
| Chain broken | Subject of JWT N does not match issuer of JWT N+1 | `CHAIN_BROKEN` — break point indicated |
| Credential expired | One or more JWTs expired at transaction time | `CREDENTIAL_EXPIRED` — expired credential indicated |
| Merchant category violation | Transaction MCC not in permitted set at one or more levels | `MERCHANT_CATEGORY_VIOLATION` — restricting level indicated |
| Spend limit violation | Transaction amount exceeds most restrictive chain limit | `SPEND_LIMIT_VIOLATION` — limit and amount shown |
| Time window violation | Transaction timestamp outside validity window of one or more credentials | `TIME_WINDOW_VIOLATION` — offending credential indicated |
| Transaction count exceeded | Agent 3 has exceeded its permitted transaction count | `TRANSACTION_COUNT_EXCEEDED` — count shown |
| Valid chain, all constraints pass | All signatures valid, chain intact, all scope constraints satisfied | `CHAIN_VALID` — decision: APPROVED |

---

## 10. Project Structure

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

## 11. Demo Scenarios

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

## 12. Portfolio Narrative

Project 3 completes the first logical arc of this agentic AI portfolio:

- **Project 1** demonstrated that agents can act autonomously — diagnosing problems and generating reports without human intervention.
- **Project 2** demonstrated that the reliability of those agents can be measured, scored, and improved through a structured auditing pipeline.
- **Project 3** demonstrates that the financial actions of those agents can be authorised, scoped, and verified — carrying the same liability clarity as actions taken directly by a human.

Together the three projects address the full reliability stack: can agents act? Can we trust what they conclude? Can we trust what they do — financially, at action time, through a chain of delegation?

---

## 13. V2 Roadmap

- **Credential revocation** — real-time revocation list; Verifier checks revocation status before approving
- **Full PKI hierarchy** — replace synthetic RSA key pair with a proper Certificate Authority structure
- **Visa / Mastercard sandbox integration** — replace simulated authorization endpoint with real network sandbox APIs
- **Multi-agent topology** — support non-linear delegation (one agent delegating to multiple sub-agents in parallel)
- **Delegation audit trail** — tamper-resistant log of every delegation event and verification call
- **Know Your Agent (KYA) registry** — persistent agent identity store with onboarding, verification, and reputation scoring

---

## 14. Dependencies

| Library | Purpose |
|---|---|
| `PyJWT` | JWT issuance and verification |
| `cryptography` | RSA key pair generation and signing |
| `python-dotenv` | Environment variable management |
| `faker` | Synthetic data generation |
| `pytest` | Test coverage for Verifier logic |
