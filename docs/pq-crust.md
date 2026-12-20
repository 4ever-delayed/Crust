# PQ Crust — cryptographic agility preview

**Write the logic. Check the evidence. Never silently downgrade.**

This follow-up to [PR #34](https://github.com/Solizardking/Crust/pull/34)
keeps publisher artifact attestations separate from detached application
signature checks. It implements a bounded fixture verifier; it does not
upgrade a blockchain's consensus or settlement protocol.

## Research basis

Babbush et al., *Securing Elliptic Curve Cryptocurrencies against Quantum
Vulnerabilities: Resource Estimates and Mitigations* (April 2026),
[arXiv:2603.28846v2](https://arxiv.org/abs/2603.28846v2),
sections VI–VII and IX, motivates defensive inventory, migration of vulnerable
authorization mechanisms, cryptographic agility, and explicit consideration
of proof-system, privacy, and consensus dependencies. The paper's research
estimates are projections, not a claim that a cryptographically relevant
quantum computer exists today. This project does not implement quantum attacks,
recover keys, scan third-party accounts, or move dormant assets.

The initial algorithm choices follow NIST's
[PQC standards](https://csrc.nist.gov/Projects/Post-Quantum-Cryptography):
FIPS 204 ML-DSA for signatures, FIPS 205 SLH-DSA as a possible future
alternative, and FIPS 203 ML-KEM for future key establishment. A KEM is not
payload encryption. Encryption, finality, and authorization are distinct
requirements. No custom cryptographic primitives are introduced.

## Implemented now

- `stdlib/pq.crust`: actual Crust function policy, interpreted at the
  verification boundary and differential-tested against generated Python.
- `pq_shield.py`: offline ML-DSA-44 and conjunctive Ed25519 + ML-DSA-44
  verification using the pinned cryptography provider in requirements-pq.txt.
  Hybrid means BOTH signatures, not either one. This is an application-specific
  detached format, not an interoperable composite-signature standard.
- A trusted fixture enrollment binds target, synthetic network label, subject,
  authority role, epoch, suite, and exact public keys. The application chooses
  the trusted enrollment and expected intent independently of a signature.
- Signed bytes bind all scope fields plus the request ID and payload SHA-256.
  Public keys and signatures have strict lengths. No untrusted receipt boolean
  can authorize verification. Unknown, malformed, weaker, or unsupported inputs
  fail closed; missing provider or policy errors return false.
- `PqShield.lean`: abstract acceptance-model theorem source. Kernel replay
  is pending; it is not a proof of cryptographic hardness, the Python library,
  serializer, source compiler, native instructions, or a chain.
- The current adapter negotiation rules are untouched. No live adapter is enabled.

The detached format uses a fixed NUL-terminated domain and compact sorted
ASCII JSON. Intent metadata is validated, while payloads are limited to 4096
bytes and represented by a digest. Fixture network labels cannot name a live
network. The verification API confirms signatures only: it has no nonce store,
durable enrollment registry, time source, or transaction authority; verifying
the same expected intent twice is allowed. Key enrollment authenticity and the
selection of the expected intent are responsibilities of the fixture caller.
A signed digest provides integrity, not confidentiality.

## Migration inventory (design only)

| Chain profile | Separate dependencies to review | Current PQ capability |
| --- | --- | --- |
| Bitcoin | UTXO spending authorization; scripts/wallet policies | Detached synthetic evidence only |
| Solana | Account, program upgrade, validator and token authorities | Detached synthetic evidence only; EdgeNet identity probe remains separate |
| Ethereum | EOA/smart-wallet authorization, contract administrators, consensus and data-availability commitments | Detached synthetic evidence only |
| Zcash Sapling | Spending authorization, note encryption and proof system | Detached synthetic evidence only; no Sapling privacy upgrade |

Inventory categories are defensive planning roles, not proof of a capability
on a network. A valid detached signature cannot migrate an account, change
protocol finality, revoke a key, or establish historical confidentiality.

## Local reproduction

Use Python 3.10+ and the existing optional pinned provider, in a venv:

```sh
python -m pip install --only-binary=:all: -r requirements-pq.txt
python -m compiler check stdlib/pq.crust
python -m unittest -v test_pq_shield
python -m pq_shield
lean PqShield.lean
```

The last command requires the repository's pinned Lean toolchain. Audit the
printed axiom sets; merely generating or storing the source is not a proof.
The crypto tests require a working ML-DSA provider. They generate ephemeral
fixture keys in memory and never sign chain transactions.

The local deterministic policy matrix covers 192 combinations
(3 modes × 4 suites × 2^4 boolean inputs); the positive crypto matrix covers
32 combinations (4 chain profiles × 2 suites × 4 roles). Further cases check
mutations, wrong keys, missing signatures, provider failures, and wrong suite.
Raw signature sizes for the accepted suite choices are 2420 bytes for
ML-DSA-44 and 2484 bytes for the hybrid; enrolled public keys consume 1312
and 1344 bytes respectively. These are raw detached bytes, not native
transaction sizes, compute-unit measurements, or compressed representations.

## Next gates

1. Kernel-check the acceptance model and separately establish implementation
   correspondence. Keep Prover model suggestions untrusted until Lean checks.
2. Independently review the wire format and provider, test vectors, bounded
   parsing, enrollment rotation, revocation, freshness, and replay state.
3. Integrate actual key registry evidence only after chain-native verification
   and finality guarantees are established. Never infer native protection from
   a detached signature or publisher attestation.
4. Specify reviewed ML-KEM + authenticated encryption using a standard protocol,
   explicit key separation, and separate tests. No encryption fallback.
5. Benchmark exact byte sizes and verifier costs independently; investigate
   transport compression without weakening signatures or compressing secrets with
   attacker-controlled data. Do not claim compressed signatures are equivalent
   without independent canonical decode checks.
6. Stay offline until target-specific adapters, an independent runtime and
   model/executable correspondence tests are separately reviewed. No migration,
   deployment, chain signing, or transaction submission is part of this PR.

