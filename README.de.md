<p align="center">
  <img src="docs/assets/crust-hero.svg" alt="Crust: Eine .crust-Spec läuft durch Lean 4 in sBPF v3, eine IDL und erzeugte Clients" width="100%">
</p>

<p align="center">
  <a href="README.md">English</a>
  · <a href="README.de.md"><strong>Deutsch</strong></a>
  · <a href="GETTING_STARTED.md">Universal Quickstart</a>
  · <a href="docs/i18n/README.es.md">Español</a>
  · <a href="docs/i18n/README.fr.md">Français</a>
  · <a href="docs/i18n/README.zh-CN.md">中文</a>
  · <a href="docs/i18n/README.ja.md">日本語</a>
  · <a href="docs/i18n/README.ko.md">한국어</a>
</p>

> **Crust ist eine formal verifizierte Solana-sBPF-v3-Toolchain.** Sie schreiben die Programmspezifikation einmal, beweisen sie in Lean 4 und erzeugen daraus sBPF-v3-Binärdateien, Anchor- und Codama-IDLs sowie Clients in Rust und TypeScript.

<p align="center">
  <a href="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg" alt="Preview checks"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml/badge.svg" alt="x402 settlement"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml/badge.svg" alt="CTC1 Rust developer preview"></a>
</p>

<p align="center">
  <a href="#schnellstart">Schnellstart</a>
  · <a href="#specs">Spezifikationen</a>
  · <a href="#beweise">Beweise</a>
  · <a href="#benchmarks">Benchmarks</a>
  · <a href="#repo">Repository</a>
  · <a href="docs/INDEX.md">Dokumentation</a>
</p>

Entwicklervorschau. Proprietäre Software: öffentliche Sichtbarkeit ist keine Lizenzgewährung. Lesen Sie die [Lizenz](LICENSE), bevor Sie Code ausführen oder beitragen.

Beweise, Receipts und LiteSVM-Messungen sind getrennte Aussagen. Eine Kernel-Prüfung belegt das Modell, das sie benennt. Ein `crust bench`-Receipt ist ein lokaler Replay auf synthetischen Eingaben. Nichts in diesem Repository ist deployed. Keine dieser Zahlen ist eine Gebühr, ein Audit oder das Ergebnis einer Rangliste.

<p align="center">
  <img src="docs/assets/crust-pipeline.svg" alt="Toolchain-Stufen: Spec, Beweis, Prüfung, sBPF v3, IDL, Clients, Bench" width="100%">
</p>

<a id="schnellstart"></a>

## Crust für Solana-/SVM-Entwickler

`./crust` ist der Toolchain-Client in dieser Arbeitskopie. `python3 -m crustcli` ist derselbe Einstieg. Sie brauchen Python 3.10 oder neuer, aufgerufen im Wurzelverzeichnis des Repositorys. Lean-Befehle brauchen die festgelegte Toolchain Lean 4.36.0 ([`lean-toolchain`](lean-toolchain)). LiteSVM-Befehle brauchen solders 0.29.0.

Die kurze universelle Anleitung in vereinfachtem Englisch steht in [GETTING_STARTED.md](GETTING_STARTED.md). Dieselben fünf Schritte, hier auf Deutsch:

1. **Installieren.** Python 3.10+ im Wurzelverzeichnis. Für LiteSVM die festgelegte Solders-Version installieren. Für `prove` Lean 4.36.0.
2. **Beweisen.** `./crust prove` auf die x402-Settlement-Spec.
3. **Prüfen.** `./crust verify` auf den geschriebenen oder den hinterlegten Receipt.
4. **IDL und Clients exportieren.** `idl-import`, `idl-export` und `client-gen`. Die Fixture [`fixtures/rootbit-abi-1/v1/`](fixtures/rootbit-abi-1/v1/) steht Schritt für Schritt in [GETTING_STARTED.md](GETTING_STARTED.md#export).
5. **Benchmark.** `./crust bench draft-amm` und `./crust bench schedule-b`.

Für LiteSVM installieren Sie das festgeschriebene Paket:

```bash
python3 -m pip install --only-binary=:all: -r native/requirements-replay.txt
```

Beweisen Sie die x402-Settlement-Spec und prüfen Sie den hinterlegten Receipt erneut:

```bash
./crust prove chains/demos/x402_settlement.crust --out /tmp/x402_settlement.receipt.json
./crust verify /tmp/x402_settlement.receipt.json
./crust verify chains/demos/receipts/x402_settlement.receipt.json
lean -DwarningAsError=true native/X402Settlement.lean
```

Importieren Sie eine IDL, exportieren Sie Anchor 0.30+ und Codama und erzeugen Sie Clients. `client-gen` schreibt typisiertes Rust, einen `#![no_std]`-CPI-Helfer und TypeScript. Die Clients packen Instruction-Bytes und Account-Metas. Sie signieren nicht, öffnen kein RPC und reichen keine Transaktionen ein.

```bash
./crust idl-import fixtures/anchor/draft_amm.idl.json --check
./crust idl-import fixtures/anchor/x402_settlement.idl.json --json > /tmp/x402.abi.json
./crust idl-export sdk/x402-settlement/abi.json --format anchor --out /tmp/x402_settlement.idl.json
./crust idl-export sdk/x402-settlement/abi.json --format codama --out /tmp/x402_settlement.codama.json
./crust client-gen sdk/x402-settlement/abi.json --out-dir /tmp/x402-clients
./crust client-gen fixtures/rootbit/decisions.abi.json --out-dir /tmp/decisions-clients
```

Übersetzen Sie den Draft AMM, erstellen Sie ein Profil des ELF und spielen Sie beide Bench-Demos in LiteSVM erneut ab:

```bash
./crust compile native/examples/draft_amm.crust --target sbpf-draft-amm --out /tmp/draft_amm.so
./crust cu-report /tmp/draft_amm.so
./crust bench draft-amm
./crust bench schedule-b --json --out /tmp/schedule-b.bench.json
```

`idl-import` (Alias `anchor-skeleton`) nimmt eine Anchor-IDL an und schreibt ein Crust-Skelett sowie ein ABI-Manifest. `idl-export` liest `crust/anchor-abi/v1`, eine Anchor-IDL oder Rootbit `rootbit-abi-1`. Anleitungen: [Anchor-IDL](docs/anchor-idl.md), [Client-Erzeugung](docs/client-gen.md), [Bench](docs/crust-bench.md), [cu-report](docs/cu-report.md), [x402-Settlement](docs/x402-settlement.md), [Toolchain](docs/crust-toolchain.md).

<a id="specs"></a>

## Spezifikationen in `.crust`

Die x402-Spec formuliert die Zulassungsprädikate für das Anlegen eines Escrow, für Freigabe, Erstattung und exakte Zahlung. Obligationen sind Lean-Aussagen über diese Prädikate. Die Datei auf `main` ist [`chains/demos/x402_settlement.crust`](chains/demos/x402_settlement.crust). Sie deklariert 19 Obligationen. Die Helfer und das Erhaltungspaar:

```crust
// Crust chain spec: hardened x402 A2A escrow and exact-payment settlement.
//
// The helpers are the admission predicates for create / release / refund /
// record. Obligations are statements about those predicates in the Lean
// model emitted by `crust prove`. They are model-level: they do not prove
// a deployed program, a facilitator, or a live payment.
spec x402_settlement {
  chain solana;

  fn conserveSplit(recipient: u64, fee: u64, escrow: u64) -> bool {
    recipient + fee == escrow
  }

  fn admitRelease(pending: bool, callerIsSender: bool, callerIsArbiter: bool,
                  recipientOwnerOk: bool, nonceFresh: bool, beforeExpiry: bool) -> bool {
    pending && (callerIsSender || callerIsArbiter) && recipientOwnerOk && nonceFresh && beforeExpiry
  }

  fn admitRefund(pending: bool, expired: bool, refundToSender: bool) -> bool {
    pending && expired && refundToSender
  }

  fn exactBind(paid: u64, required: u64, mintOk: bool, payToOk: bool, nonceFresh: bool) -> bool {
    required > 0 && paid == required && mintOk && payToOk && nonceFresh
  }

  fn admitCreate(amount: u64, expiresAt: u64, now: u64, nonceFresh: bool) -> bool {
    amount > 0 && expiresAt > now && nonceFresh
  }

  obligation conservation_holds {
    statement: "∀ (recipient fee escrow : Nat), conserveSplit recipient fee escrow = true → recipient + fee = escrow";
    proof: "by intro recipient fee escrow h; simp [conserveSplit] at h; exact h";
  }

  obligation conservation_rejects_mismatch {
    statement: "∀ (recipient fee escrow : Nat), recipient + fee ≠ escrow → conserveSplit recipient fee escrow = false";
    proof: "by intro recipient fee escrow h; simp [conserveSplit, h]";
  }
```

USDC-Checkout hat dieselbe Form in kleinerem Maßstab, in [`chains/demos/usdc_checkout.crust`](chains/demos/usdc_checkout.crust):

```crust
spec usdc_checkout {
  chain solana;
  fn fulfill(finalized: bool, mintOk: bool, merchantOk: bool, referenceOk: bool,
             paid: u64, due: u64) -> bool {
    finalized && mintOk && merchantOk && referenceOk && due > 0 && paid == due
  }
  obligation wrong_mint_denied {
    statement: "∀ (f m r : Bool) (paid due : Nat), fulfill f false m r paid due = false";
    proof: "by intros; simp [fulfill]";
  }
  obligation quote_match {
    statement: "∀ (paid due : Nat), fulfill true true true true paid due = true → paid = due";
    proof: "by intro paid due h; simp [fulfill] at h; exact h.2";
  }
```

Dieselbe Datei nennt auch `one_usdc_fixture`, eine exakte Übereinstimmung von gezahlt und geschuldet.

Das Draft-AMM-Image entsteht aus [`native/examples/draft_amm.crust`](native/examples/draft_amm.crust). Die Swap-Semantik kommt aus dieser Quelle. ABI, Diskriminatoren und Fehlercodes bleiben im sBPF-Adapter fest. Die Gebühr ist die Eingabegebühr von 0.3 %, abgerundet durch `muldiv` in `net_in`, der nächsten Funktion in dieser Datei. Siehe [native/DRAFT-AMM.md](native/DRAFT-AMM.md).

```crust
// 0tx 24-byte pool and instruction ABI. Arithmetic failures map to 6002.
// The backend manages account shape, discriminators, and atomic writes.
fn init_error(kind: u64, x: u64, y: u64) -> u64 {
    if kind != 0 { 2013 } else { if x == 0 || y == 0 { 6001 } else { 0 } }
}
fn init_kind(x: u64, y: u64) -> u64 { 13577703138238765809 }
fn init_x(x: u64, y: u64) -> u64 { x }
fn init_y(x: u64, y: u64) -> u64 { y }
```

`net_in` ist die nächste Funktion in der Datei.

```crust
fn quote(reserve_in: u64, reserve_out: u64, amount: u64) -> u64 {
    let net = net_in(amount);
    muldiv(net, reserve_out, reserve_in + net)
}
fn swap_pre_error(kind: u64, amount: u64) -> u64 {
    if kind != 13577703138238765809 { 6002 } else { if amount == 0 { 6001 } else { 0 } }
}
fn swap_quote_error(q: u64, reserve_out: u64, minimum: u64) -> u64 {
    if q == 0 || q >= reserve_out { 6002 } else { if q < minimum { 6000 } else { 0 } }
}
fn next_in(reserve_in: u64, amount: u64) -> u64 { reserve_in + amount }
fn next_out(reserve_out: u64, q: u64) -> u64 { reserve_out - q }
```

Schedule B ist der Curve-v2-Gebührenkernel in [`native/examples/schedule_b.crust`](native/examples/schedule_b.crust). `test_schedule_b.py` prüft `floor(G * 100 / 10_000)`, `floor(G * 50 / 10_000)` und `protocol = total - creator`, einschließlich `G = 2^64 - 1`.

```crust
// lean.trading Curve v2 Schedule B fee kernel.
// total = floor(G * 100 / 10000), creator = floor(G * 50 / 10000),  // pragma: allowlist secret
// protocol = total - creator. Local fixture only. Do not deploy.
fn total(g: u64) -> u64 { muldiv(g, 100, 10000) }  // pragma: allowlist secret
fn creator(g: u64) -> u64 { muldiv(g, 50, 10000) }  // pragma: allowlist secret
fn protocol(g: u64) -> u64 { total(g) - creator(g) }
```

<a id="beweise"></a>

## Beweise in Lean 4

[`native/X402Settlement.lean`](native/X402Settlement.lean) ist eine eigenständige Zustandsmaschine: geprüfte `u64`-Schranken, ein Nonce-Register für den einmaligen Verbrauch und Übergänge, die bei einem Fehler ablehnen, für `createEscrow`, `releaseEscrow`, `refundEscrow` und `recordPayment`. Die Datei enthält 26 Theoreme und kein `sorry`. Sie prüft keine Signaturen, spricht mit keinem Facilitator und beschreibt kein deploytes Programm.

Erhaltung, von der geprüften Gebühr bis zur Freigabe:

```lean
/-- Checked fee: `amount * feeBps` must fit in `u64`, then floor-divide by 10_000. -/
def checkedFee (amount feeBps : Nat) : Option Nat :=
  if 0 < amount ∧ amount < U64_BOUND ∧ feeBps ≤ FEE_BPS_MAX ∧
      amount * feeBps < U64_BOUND then
    some ((amount * feeBps) / FEE_BPS_MAX)
  else none

/-- Split escrow into recipient proceeds and fee. Fails closed on overflow. -/
def split (amount feeBps : Nat) : Option (Nat × Nat) :=
  match checkedFee amount feeBps with
  | none => none
  | some fee =>
    if fee ≤ amount ∧ (amount - fee) + fee = amount then
      some (amount - fee, fee)
    else none

def createEscrow (sender recipient arbiter mint amount feeBps nonce signatureHash
    expiresAt now : Nat) (ledger : Ledger) : Option (Escrow × Ledger) :=
  if sender ≠ 0 ∧ recipient ≠ 0 ∧ mint ≠ 0 ∧ 0 < amount ∧ amount < U64_BOUND ∧
      feeBps ≤ FEE_BPS_MAX ∧ now < expiresAt ∧ unused ledger nonce signatureHash = true then
    some ({ sender, recipient, arbiter, mint, amount, feeBps, nonce, signatureHash,
            status := PENDING, expiresAt }, ledger)
  else none

def releaseEscrow (escrow : Escrow) (caller recipientOwner mint now : Nat)
    (ledger : Ledger) : Option (Escrow × Nat × Nat × Ledger) :=
  if escrow.status = PENDING ∧ now < escrow.expiresAt ∧
      (caller = escrow.sender ∨ caller = escrow.arbiter) ∧
      recipientOwner = escrow.recipient ∧ mint = escrow.mint ∧
      unused ledger escrow.nonce escrow.signatureHash = true then
    match split escrow.amount escrow.feeBps with
    | none => none
    | some (recipientAmount, feeAmount) =>
      some ({ escrow with status := RELEASED }, recipientAmount, feeAmount,
            consume ledger escrow.nonce escrow.signatureHash)
  else none

def refundEscrow (escrow : Escrow) (caller refundTo now : Nat) : Option Escrow :=
  if escrow.status = PENDING ∧ escrow.expiresAt ≤ now ∧
      refundTo = escrow.sender ∧ caller = escrow.sender then
    some { escrow with status := REFUNDED }
  else none

def recordPayment (payment : Payment) (ledger : Ledger) : Option Ledger :=
  if 0 < payment.required ∧ payment.paid = payment.required ∧
      payment.mint = payment.requiredMint ∧ payment.payTo = payment.requiredPayTo ∧
      unused ledger payment.nonce payment.signatureHash = true then
    some (consume ledger payment.nonce payment.signatureHash)
  else none

/-! ## Conservation -/

theorem fee_le_amount (amount feeBps fee : Nat)
    (h : checkedFee amount feeBps = some fee) : fee ≤ amount := by
  unfold checkedFee at h
  split at h
  · next hg =>
    cases h
    have hbps : feeBps ≤ FEE_BPS_MAX := hg.2.2.1
    have hdiv : (amount * feeBps) / FEE_BPS_MAX ≤ (amount * FEE_BPS_MAX) / FEE_BPS_MAX :=
      Nat.div_le_div_right (Nat.mul_le_mul_left amount hbps)
    have hsimp : (amount * FEE_BPS_MAX) / FEE_BPS_MAX = amount :=
      Nat.mul_div_cancel amount (by decide : 0 < FEE_BPS_MAX)
    exact Nat.le_trans hdiv (Nat.le_of_eq hsimp)
  · contradiction

theorem split_conserves (amount feeBps recipient fee : Nat)
    (h : split amount feeBps = some (recipient, fee)) :
    recipient + fee = amount ∧ fee ≤ amount := by
  unfold split at h
  cases hf : checkedFee amount feeBps with
  | none => simp [hf] at h
  | some fee' =>
    simp [hf] at h
    by_cases hg : fee' ≤ amount ∧ (amount - fee') + fee' = amount
    · simp [hg] at h
      rcases h with ⟨hr, hfee⟩
      subst hr hfee
      exact ⟨hg.2, fee_le_amount amount feeBps fee' hf⟩
    · simp [hg] at h

theorem release_conserves (escrow : Escrow) (caller recipientOwner mint now : Nat)
    (ledger : Ledger) (released : Escrow) (recipientAmount feeAmount : Nat)
    (ledger' : Ledger)
    (h : releaseEscrow escrow caller recipientOwner mint now ledger =
      some (released, recipientAmount, feeAmount, ledger')) :
    recipientAmount + feeAmount = escrow.amount := by
  unfold releaseEscrow at h
  split at h
  · cases hs : split escrow.amount escrow.feeBps with
    | none => simp [hs] at h
    | some pair =>
      simp [hs] at h
      rcases h with ⟨_, hr, hf, _⟩
      rw [← hr, ← hf]
      exact (split_conserves escrow.amount escrow.feeBps pair.1 pair.2 hs).1
  · contradiction
```

`crust prove` auf der `.crust`-Spec beweist ein anderes Artefakt: die 19 in der Spec eingebetteten Obligationen, geprüft von Lean 4.36.0. Der hinterlegte Receipt ist [`chains/demos/receipts/x402_settlement.receipt.json`](chains/demos/receipts/x402_settlement.receipt.json).

| Feld | Wert |
| --- | --- |
| Schema | `crust/verification-receipt/v1` |
| Urteil | `proved` |
| Obligationen | **19 / 19** proved, 0 failed, 0 not attempted |
| Stufe | `model-level` |
| Prüfer | Lean 4.36.0 |
| Axiomenmenge über alle 19 | `propext`, `Classical.choice`, `Quot.sound` |
| Quell-SHA-256 | `de639764a48a77bac0f66f168a808c3cef8af6debffc37699ad793d0c09a7d0d` |

Vier der 19 Beweise (`timeout_refund_allowed`, `authorized_release_allowed`, `arbiter_release_allowed`, `matching_payment_admitted`) führen eine leere Axiomenliste. Die übrigen fünfzehn verwenden nur die drei Axiome oben. `crust verify` kompiliert die eingebettete Quelle neu und führt den Kernel erneut aus.

Das Swap-Modell des Draft AMM ist getrennt: [`native/DraftAmm.lean`](native/DraftAmm.lean), geprüft mit `lean -DwarningAsError=true native/DraftAmm.lean`. Diese Datei ist das Modell der Swap-Invariante. Sie ist kein Beweis der erzeugten ELF-Bytes.

<a id="benchmarks"></a>

## Geprüfte Benchmarks

<p align="center">
  <img src="docs/assets/crust-benchmarks.svg" alt="Mittlere CU nach Pool-Größe: Crust main unter Rootbit 3.5 auf allen acht Größen, ohne Niederlage" width="100%">
</p>

Die Zahlen unten wurden gegen `main` geprüft, bevor sie hier standen.

- Aggregat der 802 Swaps, ELF-Größe und SHA-256 stehen im hinterlegten Receipt [`native/receipts/draft-amm-802.json`](native/receipts/draft-amm-802.json).
- `cu-report` auf dem aktuellen `sbpf-draft-amm`-Image (`compiler/sbpf_draft_amm.py` kompiliert [`native/examples/draft_amm.crust`](native/examples/draft_amm.crust)) reproduziert diesen Hash: **4,744 Bytes**, SHA-256 `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c`, **570 Instruktionen**, **0 Stack-Zugriffe** (`r10`-Spills), 0 Aufrufe, 34 Div-/Mod-Stellen, sBPF-Version 3.
- Init-CU und die Summe der 12 Swaps wurden auf demselben Image mit solders 0.29.0 LiteSVM neu gemessen, mit der festgeschriebenen [0sumTX-`pool-sizes.csv`](https://github.com/0sumTX/rootbit-amm-replay/blob/443a66affb037ba8a357e188c9227373f999d4f2/results/pool-sizes.csv) (SHA-256 `40485a1682336b670f146a7f7a2799d0cbf75b9a9ea56c514036e21c8bc1c869`) und demselben Init-/Swap-Pfad wie [`benchmarks/draft-amm-802/replay.py`](benchmarks/draft-amm-802/replay.py).

| Kennzahl | Gemessen |
| --- | --- |
| Niederlagen über 802 Swaps | **0** |
| 50B / 500B / 5T W/T/L gegen Rootbit 3.5 | **100/0/0**, **91/9/0**, **80/20/0** |
| ELF | **4,744 B**, 570 Instruktionen, 0 Stack-Zugriffe |
| SHA-256 | `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c` |
| Init | **37 CU** |
| 50B-Swaps 1, 3, 9, 13, 31, 41, 63, 69, 73, 89, 97, 99 | 168, 168, 169, 168, 169, 169, 168, 168, 168, 168, 168, 168 — **2,019 CU** |

Die Crust-CU stammen aus lokalem solders 0.29.0. Die Rootbit-CU stehen in der Spalte `rootbit_cu` dieser CSV (Rootbit-v3.5-Kandidat, Standard-Build, LiteSVM 0.13.1). Dieser Replay lädt kein Rootbit-ELF. W/T/L zählt pro Swap. Unentschieden bei 500B und 5T sind gleiche CU, keine Niederlagen. Alle 802 Swaps trafen den erwarteten Pool-Zustand (`swaps_passed: 802`, `all_pass: true`).

| Pool (je Seite) | Crust #112 Mittel | Rootbit 3.5 Mittel | Crust main Mittel | W/T/L |
| --- | ---: | ---: | ---: | ---: |
| 500K | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 50M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 500M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5B | 130.29 | 121.00 | **78.04** | 100/0/0 |
| 50B | 206.81 | 176.25 | **158.35** | 100/0/0 |
| 500B | 209.79 | 179.37 | **171.01** | 91/9/0 |
| 5T | 211.68 | 180.16 | **173.95** | 80/20/0 |

Grenz-Swaps aus demselben Receipt. X startet bei 5,000,000,000. Der Eingabebetrag ist 454,805,675. Der Mindestausgang ist 357,116,778.

| Start-Y | Crust #112 | Rootbit 3.5 | Crust main |
| --- | ---: | ---: | ---: |
| 4,294,967,295 (`2^32 − 1`) | 106 CU | 118 CU | **72 CU** |
| 4,294,967,296 (`2^32`) | 139 CU | 118 CU | **80 CU** |

Die Fixture mit 100 Swaps bei 500K im Repository meldet auf demselben ELF von 4,744 Bytes im Mittel **73.0 CU** ([`native/receipts/draft-amm-replay.json`](native/receipts/draft-amm-replay.json)). Den Lauf mit 802 Swaps reproduzieren Sie über [benchmarks/draft-amm-802](benchmarks/draft-amm-802/README.md). Statische Grafiken: [benchmarks/graphics/draft-amm](benchmarks/graphics/draft-amm/).

### `crust bench` auf diesem Baum

`./crust bench draft-amm` und `./crust bench schedule-b` spielen die aktuellen ELFs in solders 0.29.0 LiteSVM erneut ab und schreiben einen Receipt `crust/bench-receipt/v1`. Erneuter Lauf auf dieser Arbeitskopie (dieselben ELF-Hashes wie oben für Draft AMM):

| Demo | ELF | Instruktionen | Akzeptierte CU (Mittel / Min / Max) | Abgelehnte CU (Mittel / Min / Max) | Bestanden |
| --- | ---: | ---: | --- | --- | --- |
| `draft-amm` | 4,744 B | 570 | 72.6311 / 37 / 74 (103) | 46.25 / 28 / 63 (4) | yes |
| `schedule-b` | 1,648 B | 189 | 117.7368 / 115 / 141 (19) | 26.0 / 26 / 26 (1) | yes |

Draft-AMM-SHA-256 `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c`. Schedule-B-SHA-256 `96c4eb644fb3108c786cf516e5948ec1bf7e91d6c24b1d381386dab0d13d3d8b`. Der Draft-AMM-Bench verweist auf [`native/receipts/draft-amm-802.json`](native/receipts/draft-amm-802.json) als externen Receipt und führt Rootbit nicht erneut aus. Das akzeptierte Minimum von 37 CU ist der Init. Die Ablehnung bei Schedule B ist der Fall mit unbekanntem Diskriminator; die 19 akzeptierten Zeilen sind die Brutto-Fixtures in `native/schedule_b_replay.py`.

### Was in #124–#127 auf `main` liegt

| PR | Inhalt auf `main` |
| --- | --- |
| [#124](https://github.com/Solizardking/Crust/pull/124) | Draft-AMM-Codegen für sBPF v3: das Image von 4,744 B und 570 Instruktionen oben, 0 Stack-Zugriffe, 0 Niederlagen im Receipt der 802 Swaps |
| [#125](https://github.com/Solizardking/Crust/pull/125) | `idl-export` (Anchor 0.30+ und Codama), `client-gen` und `crust bench` |
| [#126](https://github.com/Solizardking/Crust/pull/126) | Brücke von `rootbit-abi-1` in diese Clients und sBPF-Peepholes in `crust rootbit-peep`, die Joins berücksichtigen |
| [#127](https://github.com/Solizardking/Crust/pull/127) | x402-Settlement-Spec, Lean-Modell, Receipt, ABI und erzeugte Clients |

`crust rootbit-peep` meldet oder wendet konservative Umschreibungen an, darunter einen Store/Reload, dessen Join-Ziel auf jeder eingehenden Kante denselben Slot-Halter hat. Wenn die Vorgänger voneinander abweichen, bleibt der Befund gehalten und listet die Vorgänger-PCs. Angewandte Umschreibungen setzen `proof_recheck_required`. Brücke und Peephole-Regeln stehen in [docs/rootbit-bridge.md](docs/rootbit-bridge.md).

<a id="repo"></a>

## Repository-Karte

<details>
<summary>SDK-Ausgaben, native Belege und Anleitungen</summary>

| Pfad | Was es ist |
| --- | --- |
| [`sdk/x402-settlement/`](sdk/x402-settlement/) | ABI, Anchor-IDL, Codama-Root und erzeugte Clients für die x402-Spec |
| [`sdk/x402-settlement/abi.json`](sdk/x402-settlement/abi.json) | Manifest `crust/anchor-abi/v1` |
| [`sdk/x402-settlement/x402_settlement.idl.json`](sdk/x402-settlement/x402_settlement.idl.json) | Anchor-0.30+-IDL. Die Programmadresse ist der Platzhalter des Systemprogramms |
| [`sdk/x402-settlement/x402_settlement.codama.json`](sdk/x402-settlement/x402_settlement.codama.json) | Codama-`rootNode` |
| [`sdk/x402-settlement/clients/rust/`](sdk/x402-settlement/clients/rust/) | Typisierter Rust-Client |
| [`sdk/x402-settlement/clients/cpi/`](sdk/x402-settlement/clients/cpi/) | `#![no_std]`-CPI-Helfer |
| [`sdk/x402-settlement/clients/ts/`](sdk/x402-settlement/clients/ts/) | TypeScript-Encoder (`u64` als `bigint`) |
| [`sdk/ctc1/`](sdk/ctc1/) | TypeScript-Client für den CTC1-Transfer |
| [`sdk/ctc1-rs/`](sdk/ctc1-rs/) | Rust-Client und LiteSVM-Fixtures für CTC1 |
| [`fixtures/anchor/`](fixtures/anchor/) | Anchor-Fixtures: Draft AMM, Schedule B, x402-Settlement |
| [`fixtures/rootbit/decisions.abi.json`](fixtures/rootbit/decisions.abi.json) | Finance-Fixture im Format Rootbit `rootbit-abi-1` |
| [`chains/demos/`](chains/demos/) | Chain-Specs, darunter x402-Settlement und USDC-Checkout |
| [`native/examples/`](native/examples/) | Quellen, aus denen die sBPF-Targets Images erzeugen, darunter Draft AMM und Schedule B |
| [`native/receipts/`](native/receipts/) | Hinterlegte LiteSVM-Receipts |
| [`docs/INDEX.md`](docs/INDEX.md) | Vollständiger Dokumentationsindex |
| [`CRUST.md`](CRUST.md) | Runbook für das Onboarding von Agenten |

Der Kopf des Rust-Clients, erzeugt und hinterlegt:

```rust
//! Typed client generated from crust/anchor-abi/v1.
//! Encoding matches the Anchor discriminator and Borsh layout.
//! This crate does not sign, talk to RPC, or deploy.

pub mod cpi;

pub use cpi::AccountMeta;

pub const PROGRAM_NAME: &str = "x402_settlement";

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Instruction {
    pub program_id: [u8; 32],
    pub accounts: Vec<AccountMeta>,
    pub data: Vec<u8>,
}
```

Das CPI-Crate beginnt mit `#![no_std]` in [`sdk/x402-settlement/clients/cpi/src/lib.rs`](sdk/x402-settlement/clients/cpi/src/lib.rs).

</details>

<details>
<summary>Weitere hinterlegte Messungen</summary>

Das sind getrennte Arbeitslasten. Mischen Sie ihre CU nicht mit der Draft-AMM-Tabelle.

| Messung | Hinterlegtes Ergebnis | Wo |
| --- | --- | --- |
| 14 Finance-Arbeitslasten, ein sBPF-ELF | 10,184 B gegen Rootbit v2.5.0 mit 10,248 B. Aggregierte mittlere CU **154.4093** gegen **237.2446**. **140,000** Siege, 0 Unentschieden, 0 Niederlagen, auf Rootbit-Commit `e582f7d8cfd868076718add547b241a0d04b6fce` | [`native/receipts/finance-full-14-op.json`](native/receipts/finance-full-14-op.json), [native/FINANCE-FULL.md](native/FINANCE-FULL.md) |
| CTC1-Token-Transfer gegen Pinocchio 0.10.2 | Festes Crust-Lowering **880 B**, akzeptierte CU **95** | [benchmarks/ctc1-pinocchio](benchmarks/ctc1-pinocchio/README.md) |
| Geprüftes Skalarprodukt mit 5 Termen | Lowering auf der Instruktionsuntergrenze, ELF von 664 B | [docs/dot-product-cu.md](docs/dot-product-cu.md) |
| Beweise über die ausgelieferten Bytes | Block Capacity, Vault Coverage und unbekannte Opcodes | [`verify/receipts/finance-proofs.json`](verify/receipts/finance-proofs.json) |
| Crust ML | CPU-Kernel auf derselben Maschine gegen die veröffentlichte Boros-Tabelle | [ml/README.md](ml/README.md) |

Rootbit v2.5.0 ist der Finance-Vergleich oben. Spätere Rootbit-Builds sind kleiner. Dieses Repository beansprucht keine Messung gegen diese späteren Builds. Die Draft-AMM-Tabelle ist die CSV des v3.5-Kandidaten, also ein anderer Kernel und eine andere VM.

</details>

<details>
<summary>Fünf Chain-Modelle und native Targets</summary>

Eine Sprache, ein eigenes Lean-Ausführungsmodell pro Chain. Die Modelle teilen keine Konsensannahmen. Chain-Specs erzeugen Pakete auf Modell-Ebene. Native Solana-Targets geben sBPF nur für die Quellformen aus, die sie annehmen.

| Was Sie heute schreiben | Start | Stärkstes Ergebnis heute |
| --- | --- | --- |
| Anchor / Pinocchio | [`chains/starter/spl_transfer.crust`](chains/starter/spl_transfer.crust) | Nativer sBPF-Transfer, 880 B bei 95 CU, dazu das feste Finance-Lowering |
| Bitcoin Script | [`chains/starter/bitcoin_payment.crust`](chains/starter/bitcoin_payment.crust) | Vom Kernel geprüfte Werterhaltung |
| Solidity / Vyper | [`chains/starter/eth_owned_counter.crust`](chains/starter/eth_owned_counter.crust) | Vom Kernel geprüftes Owner-Gate und Erhalt der Bilanz |
| Zcash | [`chains/starter/sapling_policy.crust`](chains/starter/sapling_policy.crust) | Gebühren- und Wertarithmetik, Gate für verbrauchte Notes |
| Cardano | [`chains/examples/cardano_spend.crust`](chains/examples/cardano_spend.crust) | Vom Kernel geprüftes eUTXO-Spend-Modell |

Native Targets auflisten:

```bash
./crust build --list-targets
./crust templates
```

Von einer anderen Chain kommend: [docs/COMING-FROM.md](docs/COMING-FROM.md). Omnichain-Routing, offline und auf Modell-Ebene: [docs/omnichain-messaging.md](docs/omnichain-messaging.md).

</details>

## CI-Workflows

<a id="ci-workflows"></a>

Badges zeigen das letzte GitHub-Actions-Ergebnis der jeweiligen Workflow-Datei. Pfadgefilterte Jobs bleiben untätig, bis eine passende Änderung eintrifft. Ein erfolgreicher Lauf deckt die Prüfungen ab, die dieser Workflow nennt.

| Workflow | Status |
| --- | --- |
| Vorschau-Prüfungen | [![Preview checks](https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml) |
| x402-Settlement | [![x402 settlement](https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml) |
| CTC1-Rust-Entwicklervorschau | [![CTC1 Rust developer preview](https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml) |
| Native Leistungsvorschau | [![Native performance preview](https://github.com/Solizardking/Crust/actions/workflows/native-performance.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/native-performance.yml) |
| Finance-Regression | [![Finance regression](https://github.com/Solizardking/Crust/actions/workflows/finance-regression.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/finance-regression.yml) |
| Solana-Bereitschaft | [![Solana readiness](https://github.com/Solizardking/Crust/actions/workflows/solana-readiness.yml/badge.svg)](https://github.com/Solizardking/Crust/actions/workflows/solana-readiness.yml) |

Die vollständige Workflow-Liste, einschließlich Agave-Canaries, Workbench, Release-Vorschau und reiner Dispatch-Jobs, steht in [docs/INDEX.md](docs/INDEX.md).

Die Offline-Suite lokal ausführen:

```bash
python3 -m unittest -q
python3 -m unittest discover -s conformance/tests -p 'check_*.py' -q
```

Bestandene Tests belegen die Fixture- und Konformitätsprüfungen, die sie nennen.

## Lizenz und Status

Copyright © 2026 Solana Clawd. Alle Rechte vorbehalten.

Dieses öffentliche Repository ist proprietär und keine Open-Source-Software. Öffentliche Ideen und Rückmeldungen sind willkommen. Nutzung, Änderung, Weitergabe des Quelltexts und Code-Beiträge bleiben an die [Lizenz](LICENSE) gebunden. Wo die Lizenz es verlangt, braucht es eine gesonderte schriftliche Genehmigung.

Diese Vorschau liefert keine Live-Adapter, keine Signatur von Transaktionen, kein Settlement, keine Verwahrung und kein Deployment auf einer Chain. Sensible Meldungen laufen über [SECURITY.md](SECURITY.md). Verhalten in der Community: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Beitragsregeln: [CONTRIBUTING.md](CONTRIBUTING.md).

<p align="center"><strong>CRUST — Die Spec schreiben. Die Evidenz prüfen.</strong></p>
