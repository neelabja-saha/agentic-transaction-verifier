# PM Retrospective — agentic-transaction-verifier

A running log of design decisions, edge cases, trade-offs, and planned enhancements discovered during the development of this project.

---

## Entry 1 — Private Key Password Protection

**Observation:**
The initial implementation of `root_authority.py` stored the RSA private key on disk without password protection, using `NoEncryption()`. This was flagged as poor practice even for a synthetic portfolio project.

**Root Cause:**
Simplicity trade-off — a password-protected private key requires the password to be supplied every time the key is loaded, which introduces the question of where to store that password securely.

**Decision:**
Switched to `BestAvailableEncryption(KEY_PASSWORD)` for writing the private key and supply `KEY_PASSWORD` at load time. Password is stored in `.env` and loaded via `python-dotenv`. The `.env` file is excluded from git via `.gitignore`. `.env.example` documents the required variable without exposing the actual value.

**Why This Matters:**
Even on synthetic data, building the habit of never storing unprotected private keys on disk is correct. In a production integration with a real card network, an unprotected private key file would be a critical security vulnerability.

**Files Affected:**
`src/root_authority.py`, `.env.example`, `.env`

**Priority:** Resolved before first code commit.

---

## Entry 2 — UTC as the Consistent Timezone Reference

**Observation:**
All credential timestamps — `iat`, `exp`, `valid_from`, `valid_until` — must be anchored to UTC. During development it became clear that if any credential in the chain uses a different timezone reference, the Verifier cannot reliably compare expiry times across levels.

**Decision:**
All timestamps use `datetime.now(timezone.utc)` at issuance time. The Verifier additionally checks `tzinfo` at verification time and explicitly sets any naive timestamp to UTC before comparison — defensive programming against any future credential that is issued without an explicit timezone.

**Why This Matters:**
A delegation chain can span multiple systems, regions, and timezones. UTC is the only reference that is unambiguous across all of them. Any future extension to the chain must enforce UTC at issuance time without exception.

**Files Affected:**
`src/credential_issuer.py`, `src/synthetic_data_generator.py`, `src/verifier.py`

**Priority:** Resolved during development. Must be enforced in V2 for any new credential types.

---

## Entry 3 — RS256 Signing as the Tamper-Resistance Guarantee

**Observation:**
The JWT payload is signed with the issuing party's private key using RS256. Any modification to the payload after signing — even a single character — invalidates the signature.

**Decision:**
RS256 (RSA + SHA-256) chosen over HS256 (HMAC). HS256 uses a shared secret — both the issuer and the verifier need the same key, which means the verifier could also forge credentials. RS256 is asymmetric — the private key signs, the public key only verifies. The Verifier never needs access to any private key in the chain.

**Why This Matters:**
This is the cryptographic foundation of the entire chain verification model. The Verifier does not need to trust the contents of a credential — it only needs to verify the signature. If the signature is valid, the payload is genuine and untampered. This property is what makes the chain auditable and tamper-resistant end to end.

**Files Affected:**
`src/credential_issuer.py`, `src/verifier.py`

**Priority:** Core architectural decision. Not subject to change in V2.

---

## Entry 4 — Scope Narrowing as a Hard Enforcement Rule

**Observation:**
The core rule — scope can only narrow down the chain, never widen — needed to be enforced in code, not just documented as a convention.

**Decision:**
Implemented `narrow_scope()` in `credential_issuer.py` which takes the intersection of merchant categories, the minimum of spend limits and transaction counts, and the earliest valid_until timestamp. This function must be called at every delegation step — it is not optional. Chain construction in `chain_constructor.py` calls it at every level.

**Why This Matters:**
Without hard enforcement, a malicious or misconfigured agent could re-grant permissions its parent did not have — for example, re-adding a merchant category that was deliberately excluded higher up the chain. The intersection and minimum logic makes scope escalation mathematically impossible regardless of what an agent requests.

**Future Enhancement:**
Any new agent types or delegation patterns added in V2 must pass through `narrow_scope()` before receiving a credential. This rule must be documented as a hard requirement in the V2 architecture spec.

**Files Affected:**
`src/credential_issuer.py`, `src/chain_constructor.py`

**Priority:** Core architectural decision. Not subject to change in V2.

---

## Entry 5 — Attestation Issuer Identifier is Synthetic

**Observation:**
The signed attestation payload uses `"iss": "synthetic_card_network_v1"` as the issuer identifier.

**Decision:**
Acceptable for V1 synthetic demonstration. The field is explicitly named to signal its synthetic nature.

**Why This Matters:**
In production, this field would be replaced by Visa or Mastercard's official issuer identifier — a registered, recognised string that any verifying party can look up against the network's public key registry. The issuer identifier is the signal to any downstream system of who produced and stands behind the attestation. A synthetic identifier must never be used in a production integration.

**Future Enhancement:**
V2 production integration requires replacing `"synthetic_card_network_v1"` with the official network issuer identifier and registering the root public key with the network's key registry.

**Files Affected:**
`src/output_generator.py`

**Priority:** Medium — acceptable for V1, required change before any production use.

---

## Entry 6 — Custom Scenario Support Deferred to V2

**Observation:**
V1 `main.py` ships with 8 fixed demo scenarios covering all defined failure modes and the happy path. During development it was noted that allowing a user to define and run a custom scenario at runtime — specifying their own scope constraints, chain depth, and transaction parameters — would meaningfully improve usability and demonstrability.

**Decision:**
Deferred to V2. The 8 fixed scenarios provide complete coverage of all reason codes and are sufficient for portfolio demonstration purposes. Adding a runtime configuration interface adds complexity that is out of scope for V1.

**Future Enhancement:**
V2 to add an interactive mode in `main.py` where the user can specify: merchant categories, spend limit, transaction amount, transaction count, validity hours, and whether to simulate a specific failure mode. Output should clearly label the scenario as user-defined in the verdict filename and summary.

**Files Affected:**
`main.py`

**Priority:** Medium — V2 target.

---

## Entry 7 — Chain Break Simulation Required Payload Tampering, Not Identity Substitution

**Observation:**
The initial implementation of the chain break scenario attempted to break the chain by modifying `agent2["agent_id"]` in the chain data dict after `build_chain()` had already run. This did not work — the credentials were already signed with the original agent ID, so the chain appeared valid.

**Root Cause:**
Misunderstanding of when credentials are signed versus when agent data is referenced. Once `build_chain()` runs, the agent IDs are baked into signed JWTs. Modifying the dict after the fact has no effect on the signed tokens.

**Decision:**
The chain break scenario was reimplemented to tamper with the `iss` field directly in the base64-encoded payload of `credential_1` after signing. This correctly simulates a scenario where a foreign agent has been substituted into the chain. The tampered payload causes `SIGNATURE_INVALID` rather than `CHAIN_BROKEN` — which is the correct and expected behaviour, since signature verification runs before chain integrity checks. A tampered chain cannot pass signature verification.

**Why This Matters:**
This edge case revealed an important property of the Verifier's check ordering: signature validity is verified before chain integrity. This means any attempt to substitute a credential in the chain will always surface as `SIGNATURE_INVALID` first, not `CHAIN_BROKEN`. The `CHAIN_BROKEN` reason code is only reachable if all signatures are valid but the subject/issuer links do not match — a scenario that would require the attacker to have access to a valid signing key.

**Files Affected:**
`main.py`

**Priority:** Resolved during development. Check ordering documented as a design property.

---

## V2 Roadmap — Consolidated

Items deferred from V1 development, drawn from individual retrospective entries and the PRD.

**From development decisions:**
- Floor value for scope sub-scores to prevent collapse on edge case inputs (Entry 2)
- Interactive custom scenario mode in `main.py` — user-defined scope, transaction parameters, and failure simulation at runtime (Entry 6)
- Replace `"synthetic_card_network_v1"` issuer identifier with official network issuer identifier and register root public key with network's key registry (Entry 5)

**From PRD roadmap:**
- Credential revocation — real-time revocation list; Verifier checks revocation status before approving
- Full PKI hierarchy — replace synthetic RSA key pair with a proper Certificate Authority structure
- Visa / Mastercard sandbox integration — replace simulated authorization endpoint with real network sandbox APIs
- Multi-agent topology — support non-linear delegation (one agent delegating to multiple sub-agents in parallel)
- Delegation audit trail — tamper-resistant log of every delegation event and verification call
- Know Your Agent (KYA) registry — persistent agent identity store with onboarding, verification, and reputation scoring