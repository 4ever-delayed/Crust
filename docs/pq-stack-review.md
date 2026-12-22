# PQ stack: questions for an independent reviewer

Status: **no independent review has been done.** The reviewer must be someone who did not
write the code or its evidence. Records stay `local_checked` until then; only the reviewer's
own signed-off result can make one `independently_reviewed`.

Start from [`evidence/records/pq-stack-link.json`](../evidence/records/pq-stack-link.json) and the
note's [`SOUNDNESS.md`](../examples/crypto-notes/svm-hybrid-pq-authorization/SOUNDNESS.md).

## Assumptions

1. A3 trusts a verifier program that does not exist yet. What must it prove about the digest, the key and who may write the verdict account? Can a verdict be stale, reused or overwritten?
2. Do A1 and A2 hold for the exact message bytes, and for one FIPS 204 parameter set and context string?
3. Is the sBPF and Clock model behind the Z3 result faithful for this program?

## Authorization boundaries

4. After the cutover the gate accepts a PQ verdict without an Ed25519 signature. Is that right for every consumer, and who can set or move the cutover?
5. The gate has no nonce or expiry. Which layer must supply them, and what breaks if it does not?
6. The gate cannot read the deployed registry's records. A future adapter must check the owner, the PDA, the 120-byte layout and an opening proof. Which of these can be skipped by mistake?
7. The registry can be changed by its Ed25519 authority. What does that leave protected once Ed25519 is broken?
8. Upgradeable programs: which claims survive an upgrade of the registry or the verifier?

## Key isolation

9. Are all keys and program ids in the fixtures unusable outside tests, and can a build with them be deployed by accident?
10. Does any script, workflow or agent path reach a real key, or sign, send or deploy?

## Rules

Read-only on every public network. Synthetic keys only. No one will ask for a key or seed
phrase. Report a vulnerability privately to the owner first. Say what was not covered.
