"""The Crust client: one user-facing CLI over the compiler, the
prover and the receipt verifier.

    crust check   <file.crust>
    crust compile <file.crust> --chain <chain> --out-dir <dir>
    crust compile <file.crust> --target python|ir-json|sbpf-* --out <path>
    crust build   --list-targets
    crust build   <file.crust> --target sbpf --kernel <name> --out <path>
    crust prove   <spec.crust> [--out <receipt.json>]
    crust verify  <receipt.json>
    crust gate

Exit codes follow the conformance CLI conventions: 0 = ok / proved /
verified; 2 = invalid (compile error, malformed or mismatched
receipt, overclaiming receipt); 3 = unverifiable or failed (open
obligations, missing toolchain, IO errors). `prove` prints the
per-obligation truth and only ever prints VERIFIED when every
obligation was proved.
"""
