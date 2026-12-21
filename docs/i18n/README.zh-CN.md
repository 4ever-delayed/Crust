<p align="center">
  <img src="../../docs/assets/crust-hero.svg" alt="Crust：.crust 规格经 Lean 4 生成 sBPF v3、IDL 与客户端" width="100%">
</p>

<p align="center">
  <a href="../../README.md">English</a>
  · <a href="../../README.de.md">Deutsch</a>
  · <a href="../../GETTING_STARTED.md">Universal Quickstart</a>
  · <a href="README.es.md">Español</a>
  · <a href="README.fr.md">Français</a>
  · <a href="README.zh-CN.md"><strong>中文</strong></a>
  · <a href="README.ja.md">日本語</a>
  · <a href="README.ko.md">한국어</a>
</p>

> **Crust 是一条经过形式化验证的 Solana sBPF v3 工具链。** 规格写一次，用 Lean 4 证明，再生成 sBPF v3 二进制、Anchor/Codama IDL，以及 Rust 与 TypeScript 客户端。

<p align="center">
  <a href="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg" alt="Preview checks"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml/badge.svg" alt="x402 settlement"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml/badge.svg" alt="CTC1 Rust developer preview"></a>
</p>

开发者预览。专有软件：仓库公开可见并不授予许可。运行或贡献代码之前，请阅读[许可](../../LICENSE)。

证明检查的是模型。`crust bench` 的结果是在合成输入上的本地测量。本仓库没有部署任何程序。这些数字不是网络手续费，不是审计结论，也不是公开排名。

完整英文说明见 [README.md](../../README.md)。简化技术英语入门见 [GETTING_STARTED.md](../../GETTING_STARTED.md)。文档索引见 [docs/INDEX.md](../../docs/INDEX.md)。

<p align="center">
  <img src="../../docs/assets/crust-pipeline.svg" alt="工具链阶段：规格、证明、验证、sBPF v3、IDL、客户端、基准" width="100%">
</p>

## 入门

每条命令都在仓库根目录执行。`./crust` 与 `python3 -m crustcli` 是同一个程序。不需要钱包，也不需要 RPC 端点。

<a id="install"></a>

### 1. 安装

使用 Python 3.10 或更高版本。LiteSVM 依赖由 [`native/requirements-replay.txt`](../../native/requirements-replay.txt) 固定为 `solders==0.29.0`。运行 `./crust prove` 需要 Lean 4.36.0。[`lean-toolchain`](../../lean-toolchain) 中的一行是 `leanprover/lean4:v4.36.0`。

```bash
python3 -m pip install --only-binary=:all: -r native/requirements-replay.txt
```

<a id="prove"></a>

### 2. 证明

下面的命令证明 x402 结算规格，并写出收据：

```bash
./crust prove chains/demos/x402_settlement.crust --out /tmp/x402_settlement.receipt.json
./crust verify /tmp/x402_settlement.receipt.json
./crust verify chains/demos/receipts/x402_settlement.receipt.json
lean -DwarningAsError=true native/X402Settlement.lean
```

该规格声明 19 条证明义务。`main` 上已提交的收据为 **19 / 19** 已证明，0 失败，0 未尝试。保真度标签是 `model-level`。检查器是 Lean 4.36.0。

| 字段 | 值 |
| --- | --- |
| 模式 | `crust/verification-receipt/v1` |
| 结论 | `proved` |
| 证明义务 | **19 / 19** proved, 0 failed, 0 not attempted |
| 保真度 | `model-level` |
| 检查器 | Lean 4.36.0 |
| 源文件 SHA-256 | `de639764a48a77bac0f66f168a808c3cef8af6debffc37699ad793d0c09a7d0d` |

已提交文件：[`chains/demos/receipts/x402_settlement.receipt.json`](../../chains/demos/receipts/x402_settlement.receipt.json)。

<a id="verify"></a>

### 3. 验证

`verify` 会重新编译收据中嵌入的源码，并再次运行内核。退出码 0 表示收据通过检查。该命令不会部署程序。

<a id="export"></a>

### 4. 导出 IDL 与客户端

使用已提交的测试夹具目录 [`fixtures/rootbit-abi-1/v1/`](../../fixtures/rootbit-abi-1/v1/)。清单文件是 [`manifest.rootbit-abi-1.json`](../../fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json)。同样的步骤写在 [`ABI-SUBSET.md`](../../fixtures/rootbit-abi-1/v1/ABI-SUBSET.md)。

```bash
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --check
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --json > /tmp/vault.abi.json
./crust idl-export /tmp/vault.abi.json --format anchor > /tmp/vault.idl.json
./crust idl-export /tmp/vault.abi.json --format codama > /tmp/vault.codama.json
./crust client-gen /tmp/vault.abi.json --out-dir /tmp/vault-clients
```

| 命令 | 输入 | 输出 |
| --- | --- | --- |
| `idl-import --check` | `manifest.rootbit-abi-1.json` | 终端上的检查结果。不写新文件。 |
| `idl-import --json` | 同一份清单 | 标准输出上的 `crust/anchor-abi/v1` 清单 |
| `idl-export --format anchor` | `/tmp/vault.abi.json` | Anchor 0.30+ IDL JSON |
| `idl-export --format codama` | `/tmp/vault.abi.json` | Codama JSON |
| `client-gen --out-dir` | `/tmp/vault.abi.json` | `rust/`、`cpi/`（`#![no_std]`）与 `ts/` |

导入该文件不会写出 `.crust` 骨架。客户端只打包指令字节和账户元数据。它们不签名、不打开 RPC、也不提交交易。

同一组命令也接受 x402 ABI 与草稿 AMM 的 Anchor IDL：

```bash
./crust idl-import fixtures/anchor/draft_amm.idl.json --check
./crust idl-import fixtures/anchor/x402_settlement.idl.json --json > /tmp/x402.abi.json
./crust idl-export sdk/x402-settlement/abi.json --format anchor --out /tmp/x402_settlement.idl.json
./crust idl-export sdk/x402-settlement/abi.json --format codama --out /tmp/x402_settlement.codama.json
./crust client-gen sdk/x402-settlement/abi.json --out-dir /tmp/x402-clients
./crust client-gen fixtures/rootbit/decisions.abi.json --out-dir /tmp/decisions-clients
```

说明：[Anchor IDL](../../docs/anchor-idl.md)、[客户端生成](../../docs/client-gen.md)、[基准](../../docs/crust-bench.md)。

<a id="bench"></a>

### 5. 基准

先完成第 1 步。下面的命令编译草稿 AMM，分析 ELF，并在 LiteSVM 中重放两个演示：

```bash
./crust compile native/examples/draft_amm.crust --target sbpf-draft-amm --out /tmp/draft_amm.so
./crust cu-report /tmp/draft_amm.so
./crust bench draft-amm
./crust bench schedule-b --json --out /tmp/schedule-b.bench.json
```

## `.crust` 规格

准入谓词与守恒对写在 [`chains/demos/x402_settlement.crust`](../../chains/demos/x402_settlement.crust)：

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

## Lean 4 证明

独立模型是 [`native/X402Settlement.lean`](../../native/X402Settlement.lean)：26 条定理，没有 `sorry`。下面的摘录是守恒证明，从经过检查的费用划分直到 `split_conserves`：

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

用 `lean -DwarningAsError=true native/X402Settlement.lean` 检查完整文件。该模型并不证明生成出的 ELF 字节。

## 已核对的基准

<p align="center">
  <img src="../../docs/assets/crust-benchmarks.svg" alt="按池规模的平均 CU：八种规模上 Crust main 都低于 Rootbit 3.5，且没有失利" width="100%">
</p>

802 次交换的收据是 [`native/receipts/draft-amm-802.json`](../../native/receipts/draft-amm-802.json)。对当前 `sbpf-draft-amm` 镜像运行 `cu-report` 会复现这个哈希。

| 项目 | 数值 |
| --- | --- |
| 802 次交换中的失利 | **0** |
| ELF | **4,744 字节**，570 条指令，0 次栈访问 |
| SHA-256 | `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c` |
| 初始化 | **37 CU** |
| 仓库内 500K、100 次交换夹具 | 平均 **73.0 CU** |

| 池（每侧） | Crust #112 平均 | Rootbit 3.5 平均 | Crust main 平均 | W/T/L |
| --- | ---: | ---: | ---: | ---: |
| 500K | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 50M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 500M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5B | 130.29 | 121.00 | **78.04** | 100/0/0 |
| 50B | 206.81 | 176.25 | **158.35** | 100/0/0 |
| 500B | 209.79 | 179.37 | **171.01** | 91/9/0 |
| 5T | 211.68 | 180.16 | **173.95** | 80/20/0 |

| 起始 Y | Crust #112 | Rootbit 3.5 | Crust main |
| --- | ---: | ---: | ---: |
| 4,294,967,295 (`2^32 − 1`) | 106 CU | 118 CU | **72 CU** |
| 4,294,967,296 (`2^32`) | 139 CU | 118 CU | **80 CU** |

X 从 5,000,000,000 开始。输入数量是 454,805,675。最小输出是 357,116,778。

Crust 的 CU 来自本地 solders 0.29.0。Rootbit 的 CU 是已固定 CSV 的 `rootbit_cu` 列（Rootbit v3.5 候选，LiteSVM 0.13.1）。这次重放不加载 Rootbit ELF。W/T/L 按每次交换计数。平局是 CU 相等，不是失利。802 次交换都与预期池状态一致。

| 演示 | ELF | 指令数 | 接受 CU（平均 / 最小 / 最大） | 拒绝 CU（平均 / 最小 / 最大） | 通过 |
| --- | ---: | ---: | --- | --- | --- |
| `draft-amm` | 4,744 B | 570 | 72.6311 / 37 / 74 (103) | 46.25 / 28 / 63 (4) | yes |
| `schedule-b` | 1,648 B | 189 | 117.7368 / 115 / 141 (19) | 26.0 / 26 / 26 (1) | yes |

草稿 AMM 的 SHA-256 是 `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c`。Schedule B 的 SHA-256 是 `96c4eb644fb3108c786cf516e5948ec1bf7e91d6c24b1d381386dab0d13d3d8b`。

不要把这些 CU 与 14 项金融负载套件混在一起。那是另一个 ELF：10,184 B，平均 CU **154.4093**，对照 Rootbit v2.5.0 的平均 CU **237.2446**，在提交 `e582f7d8cfd868076718add547b241a0d04b6fce` 上 **140,000** 胜、0 平、0 负。更晚的 Rootbit 构建更小。本仓库没有报告针对那些更晚构建的测量。草稿 AMM 表来自 v3.5 候选 CSV，内核和虚拟机都不同。

复现步骤：[benchmarks/draft-amm-802](../../benchmarks/draft-amm-802/README.md)。金融套件收据：[`native/receipts/finance-full-14-op.json`](../../native/receipts/finance-full-14-op.json)。

| 测量 | 已提交结果 | 位置 |
| --- | --- | --- |
| CTC1 代币转账对照 Pinocchio 0.10.2 | **880 B**，接受 CU **95** | [benchmarks/ctc1-pinocchio](../../benchmarks/ctc1-pinocchio/README.md) |
| 带检查的 5 项点积 | 664 B ELF，位于指令下界 | [docs/dot-product-cu.md](../../docs/dot-product-cu.md) |

## 许可

Copyright © 2026 Solana Clawd. 保留所有权利。

这个公开仓库是专有软件。公开的想法和反馈欢迎提交。源码的使用、修改和分发仍受[许可](../../LICENSE)约束。本预览不提供在线适配器、交易签名、结算、托管或链上部署。敏感问题请通过 [SECURITY.md](../../SECURITY.md) 报告。社区行为：[CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md)。贡献规则：[CONTRIBUTING.md](../../CONTRIBUTING.md)。

<p align="center"><strong>CRUST — 写下规格。核对证据。</strong></p>
