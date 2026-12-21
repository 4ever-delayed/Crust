<p align="center">
  <img src="../../docs/assets/crust-hero.svg" alt="Crust: .crust 명세가 Lean 4를 거쳐 sBPF v3, IDL, 클라이언트가 된다" width="100%">
</p>

<p align="center">
  <a href="../../README.md">English</a>
  · <a href="../../README.de.md">Deutsch</a>
  · <a href="../../GETTING_STARTED.md">Universal Quickstart</a>
  · <a href="README.es.md">Español</a>
  · <a href="README.fr.md">Français</a>
  · <a href="README.zh-CN.md">中文</a>
  · <a href="README.ja.md">日本語</a>
  · <a href="README.ko.md"><strong>한국어</strong></a>
</p>

> **Crust는 형식 검증된 Solana sBPF v3 툴체인입니다.** 명세를 한 번 작성하고 Lean 4로 증명한 뒤, sBPF v3 바이너리, Anchor/Codama IDL, Rust와 TypeScript 클라이언트를 생성합니다.

<p align="center">
  <a href="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/preview-check.yml/badge.svg" alt="Preview checks"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/x402-settlement.yml/badge.svg" alt="x402 settlement"></a>
  <a href="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml"><img src="https://github.com/Solizardking/Crust/actions/workflows/ctc1-developer-preview.yml/badge.svg" alt="CTC1 Rust developer preview"></a>
</p>

개발자 프리뷰입니다. 독점 소프트웨어이며, 공개되어 있다고 해서 라이선스가 부여되지는 않습니다. 코드를 실행하거나 기여하기 전에 [라이선스](../../LICENSE)를 읽으십시오.

증명이 확인하는 대상은 모델입니다. `crust bench` 결과는 합성 입력에 대한 로컬 측정입니다. 이 저장소는 프로그램을 배포하지 않습니다. 이 수치는 네트워크 수수료가 아니고, 감사 결과가 아니며, 공개 순위가 아닙니다.

영어 전문은 [README.md](../../README.md)입니다. 단순화된 기술 영어 안내는 [GETTING_STARTED.md](../../GETTING_STARTED.md)입니다. 문서 색인은 [docs/INDEX.md](../../docs/INDEX.md)입니다.

<p align="center">
  <img src="../../docs/assets/crust-pipeline.svg" alt="단계: 명세, 증명, 검증, sBPF v3, IDL, 클라이언트, 측정" width="100%">
</p>

## 시작하기

모든 명령은 저장소 루트에서 실행합니다. `./crust`와 `python3 -m crustcli`는 같은 프로그램입니다. 지갑도 RPC 엔드포인트도 필요하지 않습니다.

<a id="install"></a>

### 1. 설치

Python 3.10 이상을 사용합니다. LiteSVM용 [`native/requirements-replay.txt`](../../native/requirements-replay.txt)는 `solders==0.29.0`을 고정합니다. `./crust prove`에는 Lean 4.36.0이 필요합니다. [`lean-toolchain`](../../lean-toolchain)의 한 줄은 `leanprover/lean4:v4.36.0`입니다.

```bash
python3 -m pip install --only-binary=:all: -r native/requirements-replay.txt
```

<a id="prove"></a>

### 2. 증명

다음 명령은 x402 정산 명세를 증명하고 영수증을 씁니다.

```bash
./crust prove chains/demos/x402_settlement.crust --out /tmp/x402_settlement.receipt.json
./crust verify /tmp/x402_settlement.receipt.json
./crust verify chains/demos/receipts/x402_settlement.receipt.json
lean -DwarningAsError=true native/X402Settlement.lean
```

명세는 의무 19개를 선언합니다. `main`에 커밋된 영수증은 **19 / 19** 증명, 실패 0, 미시도 0입니다. 충실도 레이블은 `model-level`입니다. 검사기는 Lean 4.36.0입니다.

| 필드 | 값 |
| --- | --- |
| 스키마 | `crust/verification-receipt/v1` |
| 판정 | `proved` |
| 의무 | **19 / 19** proved, 0 failed, 0 not attempted |
| 충실도 | `model-level` |
| 검사기 | Lean 4.36.0 |
| 소스 SHA-256 | `de639764a48a77bac0f66f168a808c3cef8af6debffc37699ad793d0c09a7d0d` |

커밋된 파일은 [`chains/demos/receipts/x402_settlement.receipt.json`](../../chains/demos/receipts/x402_settlement.receipt.json)입니다.

<a id="verify"></a>

### 3. 검증

`verify`는 영수증에 포함된 소스를 다시 컴파일하고 커널을 다시 실행합니다. 종료 코드 0은 영수증 재검사가 통과했다는 뜻입니다. 이 명령은 프로그램을 배포하지 않습니다.

<a id="export"></a>

### 4. IDL과 클라이언트 내보내기

커밋된 픽스처 [`fixtures/rootbit-abi-1/v1/`](../../fixtures/rootbit-abi-1/v1/)를 사용합니다. 매니페스트는 [`manifest.rootbit-abi-1.json`](../../fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json)입니다. 같은 절차는 [`ABI-SUBSET.md`](../../fixtures/rootbit-abi-1/v1/ABI-SUBSET.md)에 있습니다.

```bash
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --check
./crust idl-import fixtures/rootbit-abi-1/v1/manifest.rootbit-abi-1.json --json > /tmp/vault.abi.json
./crust idl-export /tmp/vault.abi.json --format anchor > /tmp/vault.idl.json
./crust idl-export /tmp/vault.abi.json --format codama > /tmp/vault.codama.json
./crust client-gen /tmp/vault.abi.json --out-dir /tmp/vault-clients
```

| 명령 | 입력 | 출력 |
| --- | --- | --- |
| `idl-import --check` | `manifest.rootbit-abi-1.json` | 터미널의 검사. 새 파일은 없습니다. |
| `idl-import --json` | 같은 매니페스트 | 표준 출력의 `crust/anchor-abi/v1` 매니페스트 |
| `idl-export --format anchor` | `/tmp/vault.abi.json` | Anchor 0.30+ IDL JSON |
| `idl-export --format codama` | `/tmp/vault.abi.json` | Codama JSON |
| `client-gen --out-dir` | `/tmp/vault.abi.json` | `rust/`, `cpi/`(`#![no_std]`), `ts/` |

이 파일을 가져와도 `.crust` 골격은 쓰지 않습니다. 클라이언트는 명령 바이트와 계정 메타를 담습니다. 서명하지 않고, RPC를 열지 않으며, 트랜잭션을 보내지 않습니다.

같은 명령은 x402 ABI와 초안 AMM의 Anchor IDL도 받습니다.

```bash
./crust idl-import fixtures/anchor/draft_amm.idl.json --check
./crust idl-import fixtures/anchor/x402_settlement.idl.json --json > /tmp/x402.abi.json
./crust idl-export sdk/x402-settlement/abi.json --format anchor --out /tmp/x402_settlement.idl.json
./crust idl-export sdk/x402-settlement/abi.json --format codama --out /tmp/x402_settlement.codama.json
./crust client-gen sdk/x402-settlement/abi.json --out-dir /tmp/x402-clients
./crust client-gen fixtures/rootbit/decisions.abi.json --out-dir /tmp/decisions-clients
```

안내: [Anchor IDL](../../docs/anchor-idl.md), [클라이언트 생성](../../docs/client-gen.md), [측정](../../docs/crust-bench.md).

<a id="bench"></a>

### 5. 측정

먼저 1단계를 끝냅니다. 다음 명령은 초안 AMM을 컴파일하고, ELF를 프로파일하며, 두 데모를 LiteSVM에서 다시 실행합니다.

```bash
./crust compile native/examples/draft_amm.crust --target sbpf-draft-amm --out /tmp/draft_amm.so
./crust cu-report /tmp/draft_amm.so
./crust bench draft-amm
./crust bench schedule-b --json --out /tmp/schedule-b.bench.json
```

## `.crust` 명세

수락 술어와 보존 쌍은 [`chains/demos/x402_settlement.crust`](../../chains/demos/x402_settlement.crust)에 있습니다.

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

## Lean 4 증명

독립 모델은 [`native/X402Settlement.lean`](../../native/X402Settlement.lean)입니다. 정리는 26개이고 `sorry`는 없습니다. 다음 발췌는 검사된 수수료부터 `split_conserves`까지의 보존입니다.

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

파일 전체는 `lean -DwarningAsError=true native/X402Settlement.lean`으로 검사합니다. 이 모델은 생성된 ELF 바이트의 증명이 아닙니다.

## 대조가 끝난 측정

<p align="center">
  <img src="../../docs/assets/crust-benchmarks.svg" alt="풀 규모별 평균 CU: 여덟 규모 모두에서 Crust main이 Rootbit 3.5보다 낮고 패배는 없다" width="100%">
</p>

802회 스왑 영수증은 [`native/receipts/draft-amm-802.json`](../../native/receipts/draft-amm-802.json)입니다. 현재 `sbpf-draft-amm` 이미지에 대한 `cu-report`가 이 해시를 재현합니다.

| 항목 | 값 |
| --- | --- |
| 802회 스왑의 패배 | **0** |
| ELF | **4,744바이트**, 명령 570개, 스택 접근 0 |
| SHA-256 | `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c` |
| 초기화 | **37 CU** |
| 저장소 안 500K·100회 스왑 | 평균 **73.0 CU** |

| 풀(한쪽) | Crust #112 평균 | Rootbit 3.5 평균 | Crust main 평균 | W/T/L |
| --- | ---: | ---: | ---: | ---: |
| 500K | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 50M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 500M | 109.50 | 121.00 | **73.00** | 100/0/0 |
| 5B | 130.29 | 121.00 | **78.04** | 100/0/0 |
| 50B | 206.81 | 176.25 | **158.35** | 100/0/0 |
| 500B | 209.79 | 179.37 | **171.01** | 91/9/0 |
| 5T | 211.68 | 180.16 | **173.95** | 80/20/0 |

| 시작 Y | Crust #112 | Rootbit 3.5 | Crust main |
| --- | ---: | ---: | ---: |
| 4,294,967,295 (`2^32 − 1`) | 106 CU | 118 CU | **72 CU** |
| 4,294,967,296 (`2^32`) | 139 CU | 118 CU | **80 CU** |

X는 5,000,000,000에서 시작합니다. 입력량은 454,805,675입니다. 최소 출력량은 357,116,778입니다.

Crust CU는 로컬 solders 0.29.0입니다. Rootbit CU는 고정된 CSV의 `rootbit_cu` 열입니다(Rootbit v3.5 후보, LiteSVM 0.13.1). 이 재실행은 Rootbit ELF를 읽지 않습니다. W/T/L은 스왑마다 셉니다. 무승부는 CU가 같은 것이며 패배가 아닙니다. 802회 스왑은 모두 기대한 풀 상태와 일치했습니다.

| 데모 | ELF | 명령 수 | 수락 CU(평균 / 최소 / 최대) | 거부 CU(평균 / 최소 / 최대) | 통과 |
| --- | ---: | ---: | --- | --- | --- |
| `draft-amm` | 4,744 B | 570 | 72.6311 / 37 / 74 (103) | 46.25 / 28 / 63 (4) | yes |
| `schedule-b` | 1,648 B | 189 | 117.7368 / 115 / 141 (19) | 26.0 / 26 / 26 (1) | yes |

초안 AMM의 SHA-256은 `c30498e7d726846a1e931466e968a7621089cec0ffe44e4b5df8890a5612f56c`입니다. Schedule B의 SHA-256은 `96c4eb644fb3108c786cf516e5948ec1bf7e91d6c24b1d381386dab0d13d3d8b`입니다.

이 CU를 14개 금융 작업 묶음과 섞지 마십시오. 그 ELF는 별개입니다. 10,184 B, 평균 CU **154.4093**, Rootbit v2.5.0 평균 CU **237.2446**, 커밋 `e582f7d8cfd868076718add547b241a0d04b6fce`에서 **140,000**승, 무승부 0, 패배 0. 그 이후 Rootbit 빌드는 더 작습니다. 이 저장소는 그 이후 빌드에 대한 측정을 보고하지 않습니다. 초안 AMM 표는 v3.5 후보 CSV이며, 커널과 VM이 다릅니다.

재현: [benchmarks/draft-amm-802](../../benchmarks/draft-amm-802/README.md). 금융 묶음 영수증: [`native/receipts/finance-full-14-op.json`](../../native/receipts/finance-full-14-op.json).

| 측정 | 커밋된 결과 | 위치 |
| --- | --- | --- |
| CTC1 토큰 전송 대 Pinocchio 0.10.2 | **880 B**, 수락 CU **95** | [benchmarks/ctc1-pinocchio](../../benchmarks/ctc1-pinocchio/README.md) |
| 검사가 있는 5항 내적 | 명령 하한의 664 B ELF | [docs/dot-product-cu.md](../../docs/dot-product-cu.md) |

## 라이선스

Copyright © 2026 Solana Clawd. 모든 권리를 보유합니다.

이 공개 저장소는 독점 소프트웨어입니다. 공개된 아이디어와 피드백은 환영합니다. 소스의 사용, 수정, 배포는 [라이선스](../../LICENSE)를 따릅니다. 이 프리뷰는 라이브 어댑터, 트랜잭션 서명, 정산, 자산 보관, 체인 배포를 제공하지 않습니다. 민감한 사항은 [SECURITY.md](../../SECURITY.md)로 보고하십시오. 공동체 규범: [CODE_OF_CONDUCT.md](../../CODE_OF_CONDUCT.md). 기여 규칙: [CONTRIBUTING.md](../../CONTRIBUTING.md).

<p align="center"><strong>CRUST — 명세를 작성한다. 증거를 확인한다.</strong></p>
