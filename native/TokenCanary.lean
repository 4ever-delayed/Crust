import Lean

namespace Crust.Native.Token

-- Arithmetic model only; no ELF, ABI, account or VM semantics here.
def inverse (b r a n nb nr nn : Nat) : Prop :=
  a ≠ 0 ∧ a ≤ b ∧ b - a = nb ∧
  a ≤ nr ∧ nr - a = r ∧ nn ≠ 0 ∧ nn - 1 = n

def forward (max b r a n nb nr nn : Nat) : Prop :=
  0 < a ∧ a ≤ b ∧ r + a ≤ max ∧ n < max ∧
  nb = b - a ∧ nr = r + a ∧ nn = n + 1

theorem inverse_iff_forward (max b r a n nb nr nn : Nat)
    (hr : nr ≤ max) (hn : nn ≤ max) :
    inverse b r a n nb nr nn ↔ forward max b r a n nb nr nn := by
  unfold inverse forward
  omega

theorem conservation (b r a n nb nr nn : Nat)
    (h : inverse b r a n nb nr nn) : nb + nr = b + r := by
  unfold inverse at h
  omega

theorem nonce_increases (b r a n nb nr nn : Nat)
    (h : inverse b r a n nb nr nn) : n < nn := by
  unfold inverse at h
  omega

#print axioms inverse_iff_forward
#print axioms conservation
#print axioms nonce_increases

end Crust.Native.Token
