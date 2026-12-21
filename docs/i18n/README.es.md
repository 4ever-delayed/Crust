<p align="center">
  <img src="../../docs/assets/crust-hero.svg" alt="Crust: una especificación .crust pasa por Lean 4 y produce sBPF v3, una IDL y clientes" width="100%">
</p>

<p align="center">
  <a href="../../README.md">English</a>
  · <a href="../../README.de.md">Deutsch</a>
  · <a href="../../GETTING_STARTED.md">Universal Quickstart</a>
  · <a href="README.es.md"><strong>Español</strong></a>
  · <a href="README.fr.md">Français</a>
  · <a href="README.zh-CN.md">中文</a>
  · <a href="README.ja.md">日本語</a>
  · <a href="README.ko.md">한국어</a>
</p>

> **Crust es una cadena de herramientas Solana sBPF v3 verificada formalmente.** Escriba la especificación una vez, demuéstrela en Lean 4 y genere binarios sBPF v3, IDL de Anchor o Codama y clientes en Rust y TypeScript.

<p align="center">
  <a href="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg" alt="Preview checks"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml/badge.svg" alt="x402 settlement"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml/badge.svg" alt="CTC1 Rust developer preview"></a>
</p>

Vista previa para desarrolladores. Software propietario: la visibilidad pública no concede una licencia. Lea la [licencia](../../LICENSE) antes de ejecutar código o de contribuir.

Una demostración comprueba un modelo. Un resultado de `crust bench` es una medición local con entradas sintéticas. Este repositorio no despliega programas. Estas cifras no son comisiones de red, no son una auditoría y no son una clasificación pública.

El texto completo en inglés está en [README.md](../../README.md). La guía en inglés simplificado está en [GETTING_STARTED.md](../../GETTING_STARTED.md). El índice de la documentación está en [docs/INDEX.md](../../docs/INDEX.md).

<p align="center">
  <img src="../../docs/assets/crust-pipeline.svg" alt="Etapas: especificación, demostración, verificación, sBPF v3, IDL, clientes y medición" width="100%">
</p>

## Puesta en marcha

Ejecute cada comando desde la raíz del repositorio. `./crust` y `python3 -m crustcli` arrancan el mismo programa. No hace falta una cartera ni un punto de acceso RPC.

<a id="instalar"></a>

### 1. Instalar

Use Python 3.10 o posterior. Para LiteSVM, [`native/requirements-replay.txt`](../../native/requirements-replay.txt) fija `solders==0.29.0`. Para `./crust prove`, instale Lean 4.36.0. La línea de [`lean-toolchain`](../../lean-toolchain) es `leanprover/lean4:v4.36.0`.

```bash
python3 -m pip install --only-binary=:all: -r native/requirements-replay.txt
```

<a id="demostrar"></a>

### 2. Demostrar

Este comando demuestra la especificación de liquidación x402 y escribe un recibo:

```bash
./crust prove chains/demos/x402_settlement.crust --out /tmp/x402_settlement.receipt.json
./crust verify /tmp/x402_settlement.receipt.json
./crust verify chains/demos/receipts/x402_settlement.receipt.json
lean -DwarningAsError=true native/X402Settlement.lean
```

La especificación declara 19 obligaciones. El recibo guardado en `main` informa **19 / 19** demostradas, 0 fallidas y 0 sin intentar. La etiqueta de fidelidad es `model-level`. El comprobador es Lean 4.36.0.

| Campo | Valor |
| --- | --- |
| Esquema | `crust/verification-receipt/v1` |
| Veredicto | `proved` |
| Obligaciones | **19 / 19** proved, 0 failed, 0 not attempted |
| Fidelidad | `model-level` |
| Comprobador | Lean 4.36.0 |
| SHA-256 de la fuente | `de639764a48a77bac0f66f168a808c3cef8af6debffc37699ad793d0c09a7d0d` |

El archivo guardado es [`chains/demos/receipts/x402_settlement.receipt.json`](../../chains/demos/receipts/x402_settlement.receipt.json).

<a id="verificar"></a>

### 3. Verificar

`verify` vuelve a compilar la fuente incrustada en el recibo y ejecuta el kernel otra vez. El código de salida 0 significa que el recibo quedó comprobado. El comando no despliega un programa.

<a id="exportar"></a>

### 4. Exportar IDL y clientes

Use la fixture comprometida en [`fixtures/rootbit-abi-1/v1/`](../../fixtures/rootbit-abi-1/v1/). El manifiesto es [`manifest.rootbit-abi-1.json`](../../fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json). Los mismos pasos están en [`ABI-SUBSET.md`](../../fixtures/rootbit-abi-1/v1/ABI-SUBSET.md).

```bash
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --check
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --json > /tmp/vault.abi.json
./crust idl-export /tmp/vault.abi.json --format anchor > /tmp/vault.idl.json
./crust idl-export /tmp/vault.abi.json --format codama > /tmp/vault.codama.json
./crust client-gen /tmp/vault.abi.json --out-dir /tmp/vault-clients
```

| Comando | Entrada | Salida |
| --- | --- | --- |
| `idl-import --check` | `manifest.rootbit-abi-1.json` | Una comprobación en la terminal. Ningún archivo nuevo. |
| `idl-import --json` | El mismo manifiesto | Un manifiesto `crust/anchor-abi/v1` en la salida estándar |
| `idl-export --format anchor` | `/tmp/vault.abi.json` | IDL JSON de Anchor 0.30+ |
| `idl-export --format codama` | `/tmp/vault.abi.json` | JSON de Codama |
| `client-gen --out-dir` | `/tmp/vault.abi.json` | `rust/`, `cpi/` (`#![no_std]`) y `ts/` |

La importación de este archivo no escribe un esqueleto `.crust`. Los clientes empaquetan bytes de instrucción y metadatos de cuentas. No firman, no abren RPC y no envían transacciones.

Los mismos comandos aceptan la ABI de x402 y la IDL Anchor del draft AMM:

```bash
./crust idl-import fixtures/anchor/draft_amm.idl.json --check
./crust idl-import fixtures/anchor/x402_settlement.idl.json --json > /tmp/x402.abi.json
./crust idl-export sdk/x402-settlement/abi.json --format anchor --out /tmp/x402_settlement.idl.json
./crust idl-export sdk/x402-settlement/abi.json --format codama --out /tmp/x402_settlement.codama.json
./crust client-gen sdk/x402-settlement/abi.json --out-dir /tmp/x402-clients
./crust client-gen fixtures/rootbit/decisions.abi.json --out-dir /tmp/decisions-clients
```

Guías: [IDL de Anchor](../../docs/anchor-idl.md), [generación de clientes](../../docs/client-gen.md), [medición](../../docs/crust-bench.md).

<a id="medir"></a>

### 5. Medir

Complete el paso 1 antes. Estos comandos compilan el draft AMM, perfilan el ELF y repiten las dos demos en LiteSVM:

```bash
./crust compile native/examples/draft_amm.crust --target sbpf-draft-amm --out /tmp/draft_amm.so
./crust cu-report /tmp/draft_amm.so
./crust bench draft-amm
./crust bench schedule-b --json --out /tmp/schedule-b.bench.json
```

## Especificación `.crust`

Los predicados de admisión y el par de conservación están en [`chains/demos/x402_settlement.crust`](../../chains/demos/x402_settlement.crust):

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

## Prueba en Lean 4

El modelo autónomo es [`native/X402Settlement.lean`](../../native/X402Settlement.lean): 26 teoremas y ningún `sorry`. Este extracto es la conservación, desde la comisión comprobada hasta `split_conserves`:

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
```

Compruebe el archivo completo con `lean -DwarningAsError=true native/X402Settlement.lean`. Ese modelo no demuestra los bytes del ELF emitido.

## Mediciones verificadas

<p align="center">
  <img src="../../docs/assets/crust-benchmarks.svg" alt="CU media por tamaño de pool: Crust main por debajo de Rootbit 3.5 en los ocho tamaños, sin derrotas" width="100%">
</p>

El recibo de 802 intercambios es [`native/receipts/draft-amm-802.json`](../../native/receipts/draft-amm-802.json). `cu-report` sobre la imagen actual `sbpf-draft-amm` reproduce este hash.

| Dato | Valor |
| --- | --- |
| Derrotas en 802 intercambios | **0** |
| ELF | **4,744 bytes**, 570 instrucciones, 0 accesos a la pila |
| SHA-256 | `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c` |
| Inicialización | **37 CU** |
| Fixture interna de 100 intercambios a 500K | media **73.0 CU** |

| Pool (cada lado) | Media Crust #112 | Media Rootbit 3.5 | Media Crust main | W/T/L |
| --- | ---: | ---: | ---: | ---: |
| 500K | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 50M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 500M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5B | 130.29 | 121.00 | **78.04** | 100/0/0 |
| 50B | 206.81 | 176.25 | **158.35** | 100/0/0 |
| 500B | 209.79 | 179.37 | **171.01** | 91/9/0 |
| 5T | 211.68 | 180.16 | **173.95** | 80/20/0 |

| Y inicial | Crust #112 | Rootbit 3.5 | Crust main |
| --- | ---: | ---: | ---: |
| 4,294,967,295 (`2^32 − 1`) | 106 CU | 118 CU | **72 CU** |
| 4,294,967,296 (`2^32`) | 139 CU | 118 CU | **80 CU** |

X empieza en 5,000,000,000. La cantidad de entrada es 454,805,675. La salida mínima es 357,116,778.

Las CU de Crust salen de solders 0.29.0 local. Las CU de Rootbit son la columna `rootbit_cu` del CSV fijado (candidato Rootbit v3.5, LiteSVM 0.13.1). Esta repetición no carga un ELF de Rootbit. W/T/L cuenta cada intercambio. Un empate es la misma CU, no una derrota. Los 802 intercambios coincidieron con el estado esperado del pool.

| Demo | ELF | Instrucciones | CU aceptadas (media / mín / máx) | CU rechazadas (media / mín / máx) | Pasa |
| --- | ---: | ---: | --- | --- | --- |
| `draft-amm` | 4,744 B | 570 | 72.6311 / 37 / 74 (103) | 46.25 / 28 / 63 (4) | yes |
| `schedule-b` | 1,648 B | 189 | 117.7368 / 115 / 141 (19) | 26.0 / 26 / 26 (1) | yes |

SHA-256 del draft AMM: `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c`. SHA-256 de Schedule B: `96c4eb644fb3108c786cf516e5948ec1bf7e91d6c24b1d381386dab0d13d3d8b`.

No mezcle estas CU con la suite de 14 cargas financieras. Ese ELF es otro: 10,184 B, CU media **154.4093** frente a la CU media **237.2446** de Rootbit v2.5.0, con **140,000** victorias, 0 empates y 0 derrotas, en el commit `e582f7d8cfd868076718add547b241a0d04b6fce`. Los builds posteriores de Rootbit son más pequeños. Este repositorio no informa una medición contra esos builds posteriores. La tabla del AMM es el CSV del candidato v3.5: otro kernel y otra VM.

Receta: [benchmarks/draft-amm-802](../../benchmarks/draft-amm-802/README.md). Recibo de la suite financiera: [`native/receipts/finance-full-14-op.json`](../../native/receipts/finance-full-14-op.json).

| Medición | Resultado guardado | Dónde |
| --- | --- | --- |
| Transferencia de token CTC1 frente a Pinocchio 0.10.2 | **880 B**, CU de aceptación **95** | [benchmarks/ctc1-pinocchio](../../benchmarks/ctc1-pinocchio/README.md) |
| Producto escalar comprobado de 5 términos | ELF de 664 B en el suelo de instrucciones | [docs/dot-product-cu.md](../../docs/dot-product-cu.md) |

## Licencia

Copyright © 2026 Solana Clawd. Todos los derechos reservados.

Este repositorio público es propietario. Las ideas públicas son bienvenidas. El uso, la modificación y la distribución del código siguen sujetos a la [licencia](../../LICENSE). Esta vista previa no ofrece adaptadores en vivo, firma de transacciones, liquidación, custodia ni despliegue en una red. Informe asuntos sensibles por [SECURITY.md](../../SECURITY.md). Conducta: [CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md). Contribución: [CONTRIBUTING.md](../../CONTRIBUTING.md).

<p align="center"><strong>CRUST — Escriba la especificación. Compruebe la evidencia.</strong></p>
