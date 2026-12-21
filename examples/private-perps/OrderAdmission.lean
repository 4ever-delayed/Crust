-- Stateful order admission, abstract model only. Nat stands in for u64, with the u64 bound
-- checked explicitly on the notional; this is not a proof about Crust, its generated code,
-- Rust, an ELF, cryptography or authentication. The evidence flags are inputs, not checked.
-- Mirrors the rules and check order documented in admission.crust.

structure Cfg where
  market : Nat
  imrBps : Nat
  maxAge : Nat
  epoch : Nat

structure Intent where
  authority : Nat
  market : Nat
  nonce : Nat
  size : Nat
  price : Nat
  slot : Nat
  expires : Nat
  priceSlot : Nat
  epoch : Nat
  scopeAuthority : Nat
  scopeMarket : Nat
  envelopeOk : Bool
  collateralEvidence : Bool

structure State where
  collateral : Nat → Nat
  reserved : Nat → Nat
  used : Nat → Nat → Nat → Bool

def U64_MAX : Nat := 2 ^ 64 - 1

def notional (i : Intent) : Nat := i.size * i.price

/-- Initial margin, rounded up: ceil(notional * imrBps / 10000). -/
def margin (c : Cfg) (i : Intent) : Nat := (notional i * c.imrBps + 9999) / 10000

/-- The first failed check's code, in list order, or `none` when every check passes. -/
def firstFail : List (Bool × Nat) → Option Nat
  | [] => none
  | (ok, code) :: rest => if ok then firstFail rest else some code

/-- The admission checks in order, each with its refusal code (1..12). -/
def checks (c : Cfg) (s : State) (i : Intent) : List (Bool × Nat) :=
  [ (decide (i.size ≠ 0 ∧ i.price ≠ 0 ∧ 0 < c.imrBps ∧ c.imrBps ≤ 10000), 1)
  , (decide (s.reserved i.authority ≤ s.collateral i.authority), 2)
  , (i.envelopeOk, 3)
  , (decide (i.market = c.market), 4)
  , (decide (i.scopeAuthority = i.authority ∧ i.scopeMarket = i.market), 5)
  , (decide (i.epoch = c.epoch), 6)
  , (decide (i.slot ≤ i.expires), 7)
  , (decide (i.priceSlot ≤ i.slot ∧ i.slot - i.priceSlot ≤ c.maxAge), 8)
  , (i.collateralEvidence, 9)
  , (!s.used i.authority i.market i.nonce, 10)
  , (decide (notional i ≤ U64_MAX), 11)
  , (decide (margin c i ≤ s.collateral i.authority - s.reserved i.authority), 12) ]

/-- The first failed check as a refusal code, or `none` to accept. -/
def refusal (c : Cfg) (s : State) (i : Intent) : Option Nat := firstFail (checks c s i)

theorem firstFail_none (l : List (Bool × Nat)) (h : firstFail l = none) : ∀ p ∈ l, p.1 = true := by
  induction l with
  | nil => simp
  | cons hd tl ih =>
    obtain ⟨ok, code⟩ := hd
    cases ok with
    | false => simp [firstFail] at h
    | true =>
      intro p hp
      cases hp with
      | head => rfl
      | tail _ hm => exact ih (by simpa [firstFail] using h) p hm

theorem firstFail_some (l : List (Bool × Nat)) (k : Nat) (h : firstFail l = some k) : ∃ p ∈ l, p.2 = k := by
  induction l with
  | nil => simp [firstFail] at h
  | cons hd tl ih =>
    obtain ⟨ok, code⟩ := hd
    cases ok with
    | false => exact ⟨(false, code), List.Mem.head _, by simpa [firstFail] using h⟩
    | true =>
      obtain ⟨p, hp, he⟩ := ih (by simpa [firstFail] using h)
      exact ⟨p, List.Mem.tail _ hp, he⟩

/-- The accepted post-state: the margin is reserved and the nonce consumed together. -/
def admit (c : Cfg) (s : State) (i : Intent) : State :=
  { s with
    reserved := fun a => if a = i.authority then s.reserved a + margin c i else s.reserved a
    used := fun a m n => if a = i.authority ∧ m = i.market ∧ n = i.nonce then true else s.used a m n }

/-- One transition: (post-state, code), code 0 for an accepted request. -/
def step (c : Cfg) (s : State) (i : Intent) : State × Nat :=
  match refusal c s i with
  | some code => (s, code)
  | none => (admit c s i, 0)

def Backed (s : State) : Prop := ∀ a, s.reserved a ≤ s.collateral a

theorem refusal_code_pos (c : Cfg) (s : State) (i : Intent) (code : Nat)
    (h : refusal c s i = some code) : 0 < code := by
  obtain ⟨p, hp, he⟩ := firstFail_some _ code h
  simp only [checks, List.mem_cons, List.not_mem_nil, or_false] at hp
  rcases hp with rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl | rfl <;> (simp at he; omega)

/-- Rejection atomicity: a refused request leaves the full modeled state unchanged. -/
theorem refused_state_unchanged (c : Cfg) (s : State) (i : Intent) (code : Nat)
    (h : refusal c s i = some code) : step c s i = (s, code) ∧ 0 < code := by
  refine ⟨?_, refusal_code_pos c s i code h⟩
  unfold step
  rw [h]

theorem accepted_conditions (c : Cfg) (s : State) (i : Intent) (h : refusal c s i = none) :
    s.reserved i.authority ≤ s.collateral i.authority ∧
    s.used i.authority i.market i.nonce = false ∧
    notional i ≤ U64_MAX ∧
    margin c i ≤ s.collateral i.authority - s.reserved i.authority := by
  have all := firstFail_none _ h
  have get : ∀ b k, (b, k) ∈ checks c s i → b = true := fun b k m => all (b, k) m
  have h2 := get (decide (s.reserved i.authority ≤ s.collateral i.authority)) 2 (by simp [checks])
  have h10 := get (!s.used i.authority i.market i.nonce) 10 (by simp [checks])
  have h11 := get (decide (notional i ≤ U64_MAX)) 11 (by simp [checks])
  have h12 := get (decide (margin c i ≤ s.collateral i.authority - s.reserved i.authority)) 12 (by simp [checks])
  simp only [decide_eq_true_eq, Bool.not_eq_true'] at h2 h10 h11 h12
  exact ⟨h2, h10, h11, h12⟩

/-- Acceptance consumes exactly this (authority, market, nonce), which was unused before. -/
theorem accept_consumes_nonce (c : Cfg) (s : State) (i : Intent) (h : refusal c s i = none) :
    s.used i.authority i.market i.nonce = false ∧
    (step c s i).1.used i.authority i.market i.nonce = true ∧ (step c s i).2 = 0 := by
  refine ⟨(accepted_conditions c s i h).2.1, ?_, ?_⟩ <;> simp [step, h, admit]

/-- Other nonces, including the same nonce under another authority or market, are untouched. -/
theorem accept_other_nonces (c : Cfg) (s : State) (i : Intent) (h : refusal c s i = none)
    (a m n : Nat) (ne : ¬(a = i.authority ∧ m = i.market ∧ n = i.nonce)) :
    (step c s i).1.used a m n = s.used a m n := by
  simp only [step, h, admit]
  exact ite_eq_right_iff.mpr (fun h => absurd h ne)

/-- A consumed nonce can never be accepted again under the same authority and market. -/
theorem used_nonce_refused (c : Cfg) (s : State) (i : Intent)
    (h : s.used i.authority i.market i.nonce = true) : refusal c s i ≠ none := by
  intro hn
  have := (accepted_conditions c s i hn).2.1
  rw [h] at this
  exact Bool.noConfusion this

theorem accepted_replay_refused (c : Cfg) (s : State) (i : Intent) (h : refusal c s i = none) :
    refusal c (step c s i).1 i ≠ none :=
  used_nonce_refused c _ i (accept_consumes_nonce c s i h).2.1

/-- Acceptance reserves exactly the rounded-up margin on this authority and nothing else. -/
theorem accept_reserves_margin (c : Cfg) (s : State) (i : Intent) (h : refusal c s i = none) (a : Nat) :
    (step c s i).1.reserved a = (if a = i.authority then s.reserved a + margin c i else s.reserved a) ∧
    (step c s i).1.collateral a = s.collateral a := by
  simp [step, h, admit]

/-- The reserved margin covers the exact requirement: margin * 10000 ≥ notional * imrBps. -/
theorem margin_covers (c : Cfg) (i : Intent) : notional i * c.imrBps ≤ margin c i * 10000 := by
  unfold margin
  omega

/-- With imrBps ≤ 10000 the margin never exceeds the notional, so it fits wherever the notional does. -/
theorem margin_le_notional (c : Cfg) (i : Intent) (hb : c.imrBps ≤ 10000) : margin c i ≤ notional i := by
  unfold margin
  have := Nat.mul_le_mul_left (notional i) hb
  omega

/-- Backing: every account's reservation stays within its collateral, accepted or not. -/
theorem step_backed (c : Cfg) (s : State) (i : Intent) (hb : Backed s) : Backed (step c s i).1 := by
  intro a
  cases hr : refusal c s i with
  | some code => simp [step, hr]; exact hb a
  | none =>
    have hc := accepted_conditions c s i hr
    simp only [step, hr, admit]
    split
    · subst_vars; omega
    · exact hb a

#print axioms refused_state_unchanged
#print axioms accept_consumes_nonce
#print axioms accept_other_nonces
#print axioms used_nonce_refused
#print axioms accepted_replay_refused
#print axioms accept_reserves_margin
#print axioms margin_covers
#print axioms margin_le_notional
#print axioms step_backed
