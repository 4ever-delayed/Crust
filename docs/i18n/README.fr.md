<p align="center">
  <img src="../../docs/assets/crust-hero.svg" alt="Crust : une spécification .crust passe par Lean 4 vers sBPF v3, une IDL et des clients" width="100%">
</p>

<p align="center">
  <a href="../../README.md">English</a>
  · <a href="../../README.de.md">Deutsch</a>
  · <a href="../../GETTING_STARTED.md">Universal Quickstart</a>
  · <a href="README.es.md">Español</a>
  · <a href="README.fr.md"><strong>Français</strong></a>
  · <a href="README.zh-CN.md">中文</a>
  · <a href="README.ja.md">日本語</a>
  · <a href="README.ko.md">한국어</a>
</p>

> **Crust est une chaîne d'outils Solana sBPF v3 vérifiée formellement.** Écrivez la spécification une fois, prouvez-la dans Lean 4, puis produisez des binaires sBPF v3, des IDL Anchor ou Codama et des clients Rust et TypeScript.

<p align="center">
  <a href="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg" alt="Preview checks"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml/badge.svg" alt="x402 settlement"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml/badge.svg" alt="CTC1 Rust developer preview"></a>
</p>

Version préliminaire pour les développeurs. Logiciel propriétaire : la visibilité publique n'accorde pas de licence. Lisez la [licence](../../LICENSE) avant d'exécuter du code ou d'en proposer.

Une preuve contrôle un modèle. Un résultat de `crust bench` est une mesure locale sur des entrées synthétiques. Ce dépôt ne déploie aucun programme. Ces chiffres ne sont pas des frais de réseau, ni un audit, ni un classement public.

Le texte complet en anglais est [README.md](../../README.md). Le guide en anglais simplifié est [GETTING_STARTED.md](../../GETTING_STARTED.md). L'index documentaire est [docs/INDEX.md](../../docs/INDEX.md).

<p align="center">
  <img src="../../docs/assets/crust-pipeline.svg" alt="Étapes : spécification, preuve, vérification, sBPF v3, IDL, clients, mesure" width="100%">
</p>

## Démarrage

Lancez chaque commande depuis la racine du dépôt. `./crust` et `python3 -m crustcli` démarrent le même programme. Aucun portefeuille ni point d'accès RPC n'est nécessaire.

<a id="installer"></a>

### 1. Installer

Utilisez Python 3.10 ou plus récent. Pour LiteSVM, [`native/requirements-replay.txt`](../../native/requirements-replay.txt) fixe `solders==0.29.0`. Pour `./crust prove`, installez Lean 4.36.0. La ligne de [`lean-toolchain`](../../lean-toolchain) est `leanprover/lean4:v4.36.0`.

```bash
python3 -m pip install --only-binary=:all: -r native/requirements-replay.txt
```

<a id="prouver"></a>

### 2. Prouver

Cette commande prouve la spécification de règlement x402 et écrit un reçu :

```bash
./crust prove chains/demos/x402_settlement.crust --out /tmp/x402_settlement.receipt.json
./crust verify /tmp/x402_settlement.receipt.json
./crust verify chains/demos/receipts/x402_settlement.receipt.json
lean -DwarningAsError=true native/X402Settlement.lean
```

La spécification déclare 19 obligations. Le reçu enregistré sur `main` indique **19 / 19** prouvées, 0 en échec et 0 non tentées. L'étiquette de fidélité est `model-level`. Le vérificateur est Lean 4.36.0.

| Champ | Valeur |
| --- | --- |
| Schéma | `crust/verification-receipt/v1` |
| Verdict | `proved` |
| Obligations | **19 / 19** proved, 0 failed, 0 not attempted |
| Fidélité | `model-level` |
| Vérificateur | Lean 4.36.0 |
| SHA-256 de la source | `de639764a48a77bac0f66f168a808c3cef8af6debffc37699ad793d0c09a7d0d` |

Le fichier enregistré est [`chains/demos/receipts/x402_settlement.receipt.json`](../../chains/demos/receipts/x402_settlement.receipt.json).

<a id="verifier"></a>

### 3. Vérifier

`verify` recompile la source intégrée au reçu et relance le noyau. Le code de sortie 0 signifie que le reçu est accepté. La commande ne déploie pas de programme.

<a id="exporter"></a>

### 4. Exporter l'IDL et les clients

Utilisez la fixture enregistrée dans [`fixtures/rootbit-abi-1/v1/`](../../fixtures/rootbit-abi-1/v1/). Le manifeste est [`manifest.rootbit-abi-1.json`](../../fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json). Les mêmes étapes sont dans [`ABI-SUBSET.md`](../../fixtures/rootbit-abi-1/v1/ABI-SUBSET.md).

```bash
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --check
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --json > /tmp/vault.abi.json
./crust idl-export /tmp/vault.abi.json --format anchor > /tmp/vault.idl.json
./crust idl-export /tmp/vault.abi.json --format codama > /tmp/vault.codama.json
./crust client-gen /tmp/vault.abi.json --out-dir /tmp/vault-clients
```

| Commande | Entrée | Sortie |
| --- | --- | --- |
| `idl-import --check` | `manifest.rootbit-abi-1.json` | Un contrôle dans le terminal. Aucun fichier nouveau. |
| `idl-import --json` | Le même manifeste | Un manifeste `crust/anchor-abi/v1` sur la sortie standard |
| `idl-export --format anchor` | `/tmp/vault.abi.json` | IDL JSON Anchor 0.30+ |
| `idl-export --format codama` | `/tmp/vault.abi.json` | JSON Codama |
| `client-gen --out-dir` | `/tmp/vault.abi.json` | `rust/`, `cpi/` (`#![no_std]`) et `ts/` |

L'import de ce fichier n'écrit pas de squelette `.crust`. Les clients empaquettent les octets d'instruction et les métadonnées de comptes. Ils ne signent pas, n'ouvrent pas de RPC et n'envoient pas de transaction.

Les mêmes commandes acceptent l'ABI x402 et l'IDL Anchor de l'AMM :

```bash
./crust idl-import fixtures/anchor/draft_amm.idl.json --check
./crust idl-import fixtures/anchor/x402_settlement.idl.json --json > /tmp/x402.abi.json
./crust idl-export sdk/x402-settlement/abi.json --format anchor --out /tmp/x402_settlement.idl.json
./crust idl-export sdk/x402-settlement/abi.json --format codama --out /tmp/x402_settlement.codama.json
./crust client-gen sdk/x402-settlement/abi.json --out-dir /tmp/x402-clients
./crust client-gen fixtures/rootbit/decisions.abi.json --out-dir /tmp/decisions-clients
```

Guides : [IDL Anchor](../../docs/anchor-idl.md), [génération de clients](../../docs/client-gen.md), [mesure](../../docs/crust-bench.md).

<a id="mesurer"></a>

### 5. Mesurer

Faites d'abord l'étape 1. Ces commandes compilent l'AMM, profilent l'ELF et rejouent les deux démos dans LiteSVM :

```bash
./crust compile native/examples/draft_amm.crust --target sbpf-draft-amm --out /tmp/draft_amm.so
./crust cu-report /tmp/draft_amm.so
./crust bench draft-amm
./crust bench schedule-b --json --out /tmp/schedule-b.bench.json
```

## Spécification `.crust`

Les prédicats d'admission et la paire de conservation sont dans [`chains/demos/x402_settlement.crust`](../../chains/demos/x402_settlement.crust) :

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

## Preuve Lean 4

Le modèle autonome est [`native/X402Settlement.lean`](../../native/X402Settlement.lean) : 26 théorèmes et aucun `sorry`. Cet extrait est la conservation, des frais contrôlés jusqu'à `split_conserves` :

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

Vérifiez le fichier complet avec `lean -DwarningAsError=true native/X402Settlement.lean`. Ce modèle ne prouve pas les octets de l'ELF émis.

## Mesures vérifiées

<p align="center">
  <img src="../../docs/assets/crust-benchmarks.svg" alt="CU moyenne par taille de pool : Crust main sous Rootbit 3.5 sur les huit tailles, sans défaite" width="100%">
</p>

Le reçu des 802 échanges est [`native/receipts/draft-amm-802.json`](../../native/receipts/draft-amm-802.json). `cu-report` sur l'image `sbpf-draft-amm` actuelle reproduit cette empreinte.

| Donnée | Valeur |
| --- | --- |
| Défaites sur 802 échanges | **0** |
| ELF | **4,744 octets**, 570 instructions, 0 accès à la pile |
| SHA-256 | `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c` |
| Initialisation | **37 CU** |
| Fixture interne de 100 échanges à 500K | moyenne **73.0 CU** |

| Pool (chaque côté) | Moyenne Crust #112 | Moyenne Rootbit 3.5 | Moyenne Crust main | W/T/L |
| --- | ---: | ---: | ---: | ---: |
| 500K | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 50M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 500M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5B | 130.29 | 121.00 | **78.04** | 100/0/0 |
| 50B | 206.81 | 176.25 | **158.35** | 100/0/0 |
| 500B | 209.79 | 179.37 | **171.01** | 91/9/0 |
| 5T | 211.68 | 180.16 | **173.95** | 80/20/0 |

| Y de départ | Crust #112 | Rootbit 3.5 | Crust main |
| --- | ---: | ---: | ---: |
| 4,294,967,295 (`2^32 − 1`) | 106 CU | 118 CU | **72 CU** |
| 4,294,967,296 (`2^32`) | 139 CU | 118 CU | **80 CU** |

X commence à 5,000,000,000. Le montant en entrée est 454,805,675. La sortie minimale est 357,116,778.

Les CU Crust viennent de solders 0.29.0 en local. Les CU Rootbit sont la colonne `rootbit_cu` du CSV épinglé (candidat Rootbit v3.5, LiteSVM 0.13.1). Ce rejeu ne charge pas d'ELF Rootbit. W/T/L compte chaque échange. Une égalité est la même CU, pas une défaite. Les 802 échanges ont retrouvé l'état de pool attendu.

| Démo | ELF | Instructions | CU acceptées (moyenne / min / max) | CU refusées (moyenne / min / max) | Réussi |
| --- | ---: | ---: | --- | --- | --- |
| `draft-amm` | 4,744 B | 570 | 72.6311 / 37 / 74 (103) | 46.25 / 28 / 63 (4) | yes |
| `schedule-b` | 1,648 B | 189 | 117.7368 / 115 / 141 (19) | 26.0 / 26 / 26 (1) | yes |

SHA-256 de l'AMM : `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c`. SHA-256 de Schedule B : `96c4eb644fb3108c786cf516e5948ec1bf7e91d6c24b1d381386dab0d13d3d8b`.

Ne mélangez pas ces CU avec la suite des 14 charges financières. Cet ELF est distinct : 10,184 octets, CU moyenne **154.4093** contre la CU moyenne **237.2446** de Rootbit v2.5.0, avec **140,000** victoires, 0 égalités et 0 défaites, sur le commit `e582f7d8cfd868076718add547b241a0d04b6fce`. Les builds Rootbit plus récents sont plus petits. Ce dépôt ne publie pas de mesure contre ces builds plus récents. Le tableau de l'AMM est le CSV du candidat v3.5 : un autre noyau et une autre VM.

Recette : [benchmarks/draft-amm-802](../../benchmarks/draft-amm-802/README.md). Reçu de la suite financière : [`native/receipts/finance-full-14-op.json`](../../native/receipts/finance-full-14-op.json).

| Mesure | Résultat enregistré | Où |
| --- | --- | --- |
| Transfert de jeton CTC1 face à Pinocchio 0.10.2 | **880 octets**, CU d'acceptation **95** | [benchmarks/ctc1-pinocchio](../../benchmarks/ctc1-pinocchio/README.md) |
| Produit scalaire contrôlé à 5 termes | ELF de 664 octets au plancher d'instructions | [docs/dot-product-cu.md](../../docs/dot-product-cu.md) |

## Licence

Copyright © 2026 Solana Clawd. Tous droits réservés.

Ce dépôt public est propriétaire. Les idées publiques sont les bienvenues. L'usage, la modification et la distribution du code restent soumis à la [licence](../../LICENSE). Cette version préliminaire ne fournit ni adaptateur en direct, ni signature de transaction, ni règlement, ni conservation d'actifs, ni déploiement sur un réseau. Signalez un sujet sensible via [SECURITY.md](../../SECURITY.md). Conduite : [CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md). Contribution : [CONTRIBUTING.md](../../CONTRIBUTING.md).

<p align="center"><strong>CRUST — Écrivez la spécification. Contrôlez les éléments de preuve.</strong></p>
