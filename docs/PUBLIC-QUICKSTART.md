# Dionysus Studio: your first policy

Dionysus is a Solana-first, proof-oriented language. This developer preview
lets you edit a policy and inspect a repeatable simulation, without a wallet
or sending a transaction.

1. Open Solana Playground and keep the sample amount at 0.001 SOL.
2. Select the matching finalized fixture and run it. The simulation accepts it.
3. Select a different amount or the replay fixture and run again. Compare the
   decision with the first run.
4. Open Typed policy and Trace to see what the interpreter parsed and checked.
   Use Download result to keep the unsigned fixture result.

## What can I use from my chain?

- **Solana:** Run the offline EdgeNet policy lab. This does not deploy an sBPF program.
- **Bitcoin:** Review the planned confirmation-depth interface. The developer fixture
  does not inspect real UTXOs or validate Bitcoin headers.
- **Ethereum:** Review the finalized-evidence interface. No EVM execution or
  receipt-proof validation is included.
- **Zcash:** Review the transparent depth interface. Sapling and shielded
  verification are not included.

Dionysus Shield is an experimental detached ML-DSA-44 lab, separate from
the playground. It is not Solana TxV2 verification, a wallet, or a way to
authorize a payment. Studio does not currently run the Lean kernel or attach
a chain anchor. Fixture results describe the simulation, not consensus.
