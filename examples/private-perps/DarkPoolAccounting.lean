-- Abstract accounting, not a proof about Rust, an ELF, or cryptography.
structure Pool where
  deposited : Nat
  withdrawn : Nat
  vault : Nat

def Backed (p : Pool) : Prop :=
  p.withdrawn ≤ p.deposited ∧ p.deposited - p.withdrawn ≤ p.vault

def deposit (p : Pool) (n : Nat) : Pool :=
  { p with deposited := p.deposited + n, vault := p.vault + n }

def withdraw (p : Pool) (n : Nat) : Pool :=
  if 0 < n ∧ n ≤ p.deposited - p.withdrawn ∧ n ≤ p.vault then
    { p with withdrawn := p.withdrawn + n, vault := p.vault - n }
  else p

theorem deposit_backed (p : Pool) (n : Nat) (h : Backed p) :
    Backed (deposit p n) := by
  simp only [Backed, deposit] at *
  omega

theorem withdraw_backed (p : Pool) (n : Nat) (h : Backed p) :
    Backed (withdraw p n) := by
  unfold withdraw
  split
  · simp only [Backed] at *
    omega
  · exact h

theorem withdraw_over_ledger_unchanged (p : Pool) (n : Nat)
    (h : p.deposited - p.withdrawn < n) : withdraw p n = p := by
  unfold withdraw
  split
  · omega
  · rfl

#print axioms deposit_backed
#print axioms withdraw_backed
#print axioms withdraw_over_ledger_unchanged
