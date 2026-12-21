<p align="center">
  <img src="../../docs/assets/crust-hero.svg" alt="Crust: .crust 仕様が Lean 4 を通り sBPF v3、IDL、クライアントになる" width="100%">
</p>

<p align="center">
  <a href="../../README.md">English</a>
  · <a href="../../README.de.md">Deutsch</a>
  · <a href="../../GETTING_STARTED.md">Universal Quickstart</a>
  · <a href="README.es.md">Español</a>
  · <a href="README.fr.md">Français</a>
  · <a href="README.zh-CN.md">中文</a>
  · <a href="README.ja.md"><strong>日本語</strong></a>
  · <a href="README.ko.md">한국어</a>
</p>

> **Crust は、形式検証された Solana sBPF v3 ツールチェーンです。** 仕様を一度書き、Lean 4 で証明し、sBPF v3 バイナリ、Anchor / Codama IDL、Rust と TypeScript のクライアントを生成します。

<p align="center">
  <a href="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg" alt="Preview checks"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml/badge.svg" alt="x402 settlement"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml/badge.svg" alt="CTC1 Rust developer preview"></a>
</p>

開発者プレビューです。プロプライエタリなソフトウェアであり、公開されていることはライセンスの許諾ではありません。コードを実行または提案する前に[ライセンス](../../LICENSE)を読んでください。

証明が確認するのはモデルです。`crust bench` の結果は、合成入力に対するローカルな測定です。このリポジトリはプログラムをデプロイしません。これらの数値はネットワーク手数料ではなく、監査結果でも公開ランキングでもありません。

英語の全文は [README.md](../../README.md) です。平易な技術英語の手順は [GETTING_STARTED.md](../../GETTING_STARTED.md) です。文書索引は [docs/INDEX.md](../../docs/INDEX.md) です。

<p align="center">
  <img src="../../docs/assets/crust-pipeline.svg" alt="段階: 仕様、証明、検証、sBPF v3、IDL、クライアント、計測" width="100%">
</p>

## はじめに

コマンドはすべてリポジトリのルートで実行します。`./crust` と `python3 -m crustcli` は同じプログラムです。ウォレットも RPC エンドポイントも要りません。

<a id="install"></a>

### 1. インストール

Python 3.10 以降を使います。LiteSVM 用の [`native/requirements-replay.txt`](../../native/requirements-replay.txt) は `solders==0.29.0` を固定しています。`./crust prove` には Lean 4.36.0 が必要です。[`lean-toolchain`](../../lean-toolchain) の 1 行は `leanprover/lean4:v4.36.0` です。

```bash
python3 -m pip install --only-binary=:all: -r native/requirements-replay.txt
```

<a id="prove"></a>

### 2. 証明

次のコマンドは x402 決済仕様を証明し、レシートを書き出します。

```bash
./crust prove chains/demos/x402_settlement.crust --out /tmp/x402_settlement.receipt.json
./crust verify /tmp/x402_settlement.receipt.json
./crust verify chains/demos/receipts/x402_settlement.receipt.json
lean -DwarningAsError=true native/X402Settlement.lean
```

仕様は 19 個の義務を宣言しています。`main` にコミットされたレシートは **19 / 19** 証明、失敗 0、未試行 0 です。忠実度ラベルは `model-level` です。チェッカーは Lean 4.36.0 です。

| フィールド | 値 |
| --- | --- |
| スキーマ | `crust/verification-receipt/v1` |
| 判定 | `proved` |
| 義務 | **19 / 19** proved, 0 failed, 0 not attempted |
| 忠実度 | `model-level` |
| チェッカー | Lean 4.36.0 |
| ソース SHA-256 | `de639764a48a77bac0f66f168a808c3cef8af6debffc37699ad793d0c09a7d0d` |

コミット済みファイルは [`chains/demos/receipts/x402_settlement.receipt.json`](../../chains/demos/receipts/x402_settlement.receipt.json) です。

<a id="verify"></a>

### 3. 検証

`verify` はレシートに埋め込まれたソースを再コンパイルし、カーネルを再実行します。終了コード 0 は、レシートの再検査が通ったことを意味します。このコマンドはプログラムをデプロイしません。

<a id="export"></a>

### 4. IDL とクライアントを書き出す

コミット済みのフィクスチャ [`fixtures/rootbit-abi-1/v1/`](../../fixtures/rootbit-abi-1/v1/) を使います。マニフェストは [`manifest.rootbit-abi-1.json`](../../fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json) です。同じ手順は [`ABI-SUBSET.md`](../../fixtures/rootbit-abi-1/v1/ABI-SUBSET.md) にあります。

```bash
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --check
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --json > /tmp/vault.abi.json
./crust idl-export /tmp/vault.abi.json --format anchor > /tmp/vault.idl.json
./crust idl-export /tmp/vault.abi.json --format codama > /tmp/vault.codama.json
./crust client-gen /tmp/vault.abi.json --out-dir /tmp/vault-clients
```

| コマンド | 入力 | 出力 |
| --- | --- | --- |
| `idl-import --check` | `manifest.rootbit-abi-1.json` | 端末上の検査。新しいファイルは作られない。 |
| `idl-import --json` | 同じマニフェスト | 標準出力への `crust/anchor-abi/v1` マニフェスト |
| `idl-export --format anchor` | `/tmp/vault.abi.json` | Anchor 0.30+ の IDL JSON |
| `idl-export --format codama` | `/tmp/vault.abi.json` | Codama JSON |
| `client-gen --out-dir` | `/tmp/vault.abi.json` | `rust/`、`cpi/`（`#![no_std]`）、`ts/` |

このファイルの import は `.crust` の雛形を書きません。クライアントは命令バイトとアカウントメタを詰めます。署名せず、RPC を開かず、トランザクションを送りません。

同じコマンドは x402 の ABI とドラフト AMM の Anchor IDL も受け付けます。

```bash
./crust idl-import fixtures/anchor/draft_amm.idl.json --check
./crust idl-import fixtures/anchor/x402_settlement.idl.json --json > /tmp/x402.abi.json
./crust idl-export sdk/x402-settlement/abi.json --format anchor --out /tmp/x402_settlement.idl.json
./crust idl-export sdk/x402-settlement/abi.json --format codama --out /tmp/x402_settlement.codama.json
./crust client-gen sdk/x402-settlement/abi.json --out-dir /tmp/x402-clients
./crust client-gen fixtures/rootbit/decisions.abi.json --out-dir /tmp/decisions-clients
```

解説: [Anchor IDL](../../docs/anchor-idl.md)、[クライアント生成](../../docs/client-gen.md)、[計測](../../docs/crust-bench.md)。

<a id="bench"></a>

### 5. 計測

先に手順 1 を終えます。次のコマンドはドラフト AMM をコンパイルし、ELF をプロファイルし、二つのデモを LiteSVM で再実行します。

```bash
./crust compile native/examples/draft_amm.crust --target sbpf-draft-amm --out /tmp/draft_amm.so
./crust cu-report /tmp/draft_amm.so
./crust bench draft-amm
./crust bench schedule-b --json --out /tmp/schedule-b.bench.json
```

## `.crust` 仕様

受理の述語と保存の対は [`chains/demos/x402_settlement.crust`](../../chains/demos/x402_settlement.crust) にあります。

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

## Lean 4 の証明

独立したモデルは [`native/X402Settlement.lean`](../../native/X402Settlement.lean) です。定理は 26 個で、`sorry` はありません。次の抜粋は、検査済みの手数料から `split_conserves` までの保存です。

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

ファイル全体は `lean -DwarningAsError=true native/X402Settlement.lean` で検査します。このモデルは、出力された ELF バイトの証明ではありません。

## 照合済みの計測

<p align="center">
  <img src="../../docs/assets/crust-benchmarks.svg" alt="プール規模ごとの平均 CU: 8 規模すべてで Crust main が Rootbit 3.5 を下回り、敗北はゼロ" width="100%">
</p>

802 スワップのレシートは [`native/receipts/draft-amm-802.json`](../../native/receipts/draft-amm-802.json) です。現在の `sbpf-draft-amm` イメージに対する `cu-report` がこのハッシュを再現します。

| 項目 | 値 |
| --- | --- |
| 802 スワップの敗北 | **0** |
| ELF | **4,744 バイト**、570 命令、スタックアクセス 0 |
| SHA-256 | `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c` |
| 初期化 | **37 CU** |
| リポジトリ内の 500K・100 スワップ | 平均 **73.0 CU** |

| プール（片側） | Crust #112 平均 | Rootbit 3.5 平均 | Crust main 平均 | W/T/L |
| --- | ---: | ---: | ---: | ---: |
| 500K | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 50M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 500M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5B | 130.29 | 121.00 | **78.04** | 100/0/0 |
| 50B | 206.81 | 176.25 | **158.35** | 100/0/0 |
| 500B | 209.79 | 179.37 | **171.01** | 91/9/0 |
| 5T | 211.68 | 180.16 | **173.95** | 80/20/0 |

| 開始 Y | Crust #112 | Rootbit 3.5 | Crust main |
| --- | ---: | ---: | ---: |
| 4,294,967,295 (`2^32 − 1`) | 106 CU | 118 CU | **72 CU** |
| 4,294,967,296 (`2^32`) | 139 CU | 118 CU | **80 CU** |

X の開始値は 5,000,000,000 です。入力量は 454,805,675 です。最小出力量は 357,116,778 です。

Crust の CU はローカルの solders 0.29.0 です。Rootbit の CU は固定された CSV の `rootbit_cu` 列です（Rootbit v3.5 候補、LiteSVM 0.13.1）。この再実行は Rootbit の ELF を読み込みません。W/T/L はスワップごとの件数です。引き分けは CU が等しいことで、敗北ではありません。802 スワップはすべて期待したプール状態と一致しました。

| デモ | ELF | 命令数 | 受理 CU（平均 / 最小 / 最大） | 拒否 CU（平均 / 最小 / 最大） | 合格 |
| --- | ---: | ---: | --- | --- | --- |
| `draft-amm` | 4,744 B | 570 | 72.6311 / 37 / 74 (103) | 46.25 / 28 / 63 (4) | yes |
| `schedule-b` | 1,648 B | 189 | 117.7368 / 115 / 141 (19) | 26.0 / 26 / 26 (1) | yes |

ドラフト AMM の SHA-256 は `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c` です。Schedule B の SHA-256 は `96c4eb644fb3108c786cf516e5948ec1bf7e91d6c24b1d381386dab0d13d3d8b` です。

これらの CU を、14 種の金融ワークロード一式と混ぜないでください。あちらは別の ELF です。10,184 B、平均 CU **154.4093**、Rootbit v2.5.0 の平均 CU **237.2446**、コミット `e582f7d8cfd868076718add547b241a0d04b6fce` で **140,000** 勝、引き分け 0、敗北 0。それより新しい Rootbit のビルドはより小さいです。このリポジトリは、それらの新しいビルドに対する測定を報告しません。ドラフト AMM の表は v3.5 候補の CSV であり、カーネルも VM も別です。

再現手順: [benchmarks/draft-amm-802](../../benchmarks/draft-amm-802/README.md)。金融一式のレシート: [`native/receipts/finance-full-14-op.json`](../../native/receipts/finance-full-14-op.json)。

| 測定 | コミット済みの結果 | 場所 |
| --- | --- | --- |
| CTC1 トークン転送と Pinocchio 0.10.2 | **880 B**、受理 CU **95** | [benchmarks/ctc1-pinocchio](../../benchmarks/ctc1-pinocchio/README.md) |
| 検査付き 5 項ドット積 | 命令下限の 664 B ELF | [docs/dot-product-cu.md](../../docs/dot-product-cu.md) |

## ライセンス

Copyright © 2026 Solana Clawd. 無断転載を禁じます。

この公開リポジトリはプロプライエタリです。公開のアイデアとフィードバックは歓迎します。ソースの使用、改変、配布は[ライセンス](../../LICENSE)に従います。このプレビューは、ライブのアダプタ、トランザクション署名、決済、資産の保管、チェーン上のデプロイを提供しません。機微な事項は [SECURITY.md](../../SECURITY.md) から報告してください。コミュニティの振る舞い: [CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md)。貢献規則: [CONTRIBUTING.md](../../CONTRIBUTING.md)。

<p align="center"><strong>CRUST — 仕様を書く。証拠を確認する。</strong></p>
