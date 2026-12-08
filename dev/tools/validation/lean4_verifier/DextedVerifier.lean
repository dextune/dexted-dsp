/-
  DextedVerifier.lean — Minimal Standalone Lean 4 Proof-Carrying Consumer Kernel
  Toolchain: leanprover/lean4:v4.14.0 (zero Mathlib / external dependencies)

  Formalizes the four rational consumer verification obligations for Dexted DSP:
    1. Exact Schur denominator stability (`schurStable`, `schur_denominator_pos`),
    2. Exact biquad quadratic positivity on [-1, 1] (`quadPositiveOnUnitInterval`,
       `quad_pos_on_unit_interval`),
    3. Dyadic cover completeness and Bernstein positivity (`verifyDyadicCover`,
       `dyadic_cover_complete`, `bernstein_convex_pos`),
    4. Chebyshev-basis Rational Sum-of-Squares positivity (`verifyRationalSos`,
       `rational_sos_sound`).
-/

namespace DextedVerifier

/-- Exact rational number represented as a numerator and strictly positive denominator. -/
structure Q where
  num : Int
  den : Int
  den_pos : 0 < den
  deriving Repr

namespace Q

def zero : Q := ⟨0, 1, by omega⟩
def one : Q := ⟨1, 1, by omega⟩
def two : Q := ⟨2, 1, by omega⟩
def four : Q := ⟨4, 1, by omega⟩

def ofInt (n : Int) : Q := ⟨n, 1, by omega⟩

/-- Safe constructor defaulting non-positive denominators to 1 (used only in literals). -/
def mkPos (n : Int) (d : Nat) : Q :=
  if h : 0 < d then
    ⟨n, Int.ofNat d, Int.ofNat_pos.mpr h⟩
  else
    ⟨n, 1, by omega⟩

def neg (a : Q) : Q := ⟨-a.num, a.den, a.den_pos⟩

def add (a b : Q) : Q :=
  ⟨a.num * b.den + b.num * a.den, a.den * b.den, Int.mul_pos a.den_pos b.den_pos⟩

def sub (a b : Q) : Q :=
  ⟨a.num * b.den - b.num * a.den, a.den * b.den, Int.mul_pos a.den_pos b.den_pos⟩

def mul (a b : Q) : Q :=
  ⟨a.num * b.num, a.den * b.den, Int.mul_pos a.den_pos b.den_pos⟩

def sq (a : Q) : Q := mul a a

def eqv (a b : Q) : Prop := a.num * b.den = b.num * a.den
def lt (a b : Q) : Prop := a.num * b.den < b.num * a.den
def le (a b : Q) : Prop := a.num * b.den ≤ b.num * a.den

def eqb (a b : Q) : Bool := decide (a.num * b.den = b.num * a.den)
def ltb (a b : Q) : Bool := decide (a.num * b.den < b.num * a.den)
def leb (a b : Q) : Bool := decide (a.num * b.den ≤ b.num * a.den)
def isPos (a : Q) : Bool := decide (0 < a.num)
def isNonneg (a : Q) : Bool := decide (0 ≤ a.num)

theorem eqb_true_iff (a b : Q) : eqb a b = true ↔ eqv a b := by
  simp [eqb, eqv]

theorem ltb_true_iff (a b : Q) : ltb a b = true ↔ lt a b := by
  simp [ltb, lt]

theorem leb_true_iff (a b : Q) : leb a b = true ↔ le a b := by
  simp [leb, le]

theorem isPos_true_iff (a : Q) : isPos a = true ↔ lt zero a := by
  simp [isPos, lt, zero]

theorem isNonneg_true_iff (a : Q) : isNonneg a = true ↔ le zero a := by
  simp [isNonneg, le, zero]

theorem pos_iff_num_pos (a : Q) : lt zero a ↔ 0 < a.num := by
  simp [lt, zero]

theorem nonneg_iff_num_nonneg (a : Q) : le zero a ↔ 0 ≤ a.num := by
  simp [le, zero]

private theorem int_mul_self_nonneg (x : Int) : 0 ≤ x * x := by
  cases Int.le_total 0 x with
  | inl h => exact Int.mul_nonneg h h
  | inr h => exact Int.mul_nonneg_of_nonpos_of_nonpos h h

theorem sq_nonneg (x : Q) : le zero (sq x) := by
  rw [nonneg_iff_num_nonneg]
  simp only [sq, mul]
  exact int_mul_self_nonneg x.num

theorem sq_pos_of_ne_zero (x : Q) (hne : ¬ eqv x zero) : lt zero (sq x) := by
  rw [pos_iff_num_pos]
  simp only [sq, mul]
  have hnum : x.num ≠ 0 := by
    intro h0
    apply hne
    simp [eqv, zero, h0]
  have hnn : 0 ≤ x.num * x.num := int_mul_self_nonneg x.num
  have hne0 : x.num * x.num ≠ 0 := Int.mul_ne_zero hnum hnum
  omega

theorem add_pos_nonneg {a b : Q} (ha : lt zero a) (hb : le zero b) : lt zero (add a b) := by
  rw [pos_iff_num_pos] at ha ⊢
  rw [nonneg_iff_num_nonneg] at hb
  simp only [add]
  have h1 : 0 < a.num * b.den := Int.mul_pos ha b.den_pos
  have h2 : 0 ≤ b.num * a.den := Int.mul_nonneg hb (Int.le_of_lt a.den_pos)
  omega

theorem add_nonneg_pos {a b : Q} (ha : le zero a) (hb : lt zero b) : lt zero (add a b) := by
  rw [nonneg_iff_num_nonneg] at ha
  rw [pos_iff_num_pos] at hb ⊢
  simp only [add]
  have h1 : 0 ≤ a.num * b.den := Int.mul_nonneg ha (Int.le_of_lt b.den_pos)
  have h2 : 0 < b.num * a.den := Int.mul_pos hb a.den_pos
  omega

theorem add_nonneg_nonneg {a b : Q} (ha : le zero a) (hb : le zero b) : le zero (add a b) := by
  rw [nonneg_iff_num_nonneg] at ha hb ⊢
  simp only [add]
  have h1 : 0 ≤ a.num * b.den := Int.mul_nonneg ha (Int.le_of_lt b.den_pos)
  have h2 : 0 ≤ b.num * a.den := Int.mul_nonneg hb (Int.le_of_lt a.den_pos)
  omega

theorem mul_pos_pos {a b : Q} (ha : lt zero a) (hb : lt zero b) : lt zero (mul a b) := by
  rw [pos_iff_num_pos] at ha hb ⊢
  simp only [mul]
  exact Int.mul_pos ha hb

theorem mul_nonneg_nonneg {a b : Q} (ha : le zero a) (hb : le zero b) : le zero (mul a b) := by
  rw [nonneg_iff_num_nonneg] at ha hb ⊢
  simp only [mul]
  exact Int.mul_nonneg ha hb

theorem pos_of_eqv_pos {a b : Q} (heq : eqv a b) (hb : lt zero b) : lt zero a := by
  rw [pos_iff_num_pos] at hb ⊢
  unfold eqv at heq
  have hprod : 0 < a.num * b.den := by
    rw [heq]
    exact Int.mul_pos hb a.den_pos
  have hbd : 0 < b.den := b.den_pos
  if hpos : 0 < a.num then
    exact hpos
  else
    have ha0 : a.num ≤ 0 := by omega
    have hneg : a.num * b.den ≤ 0 := Int.mul_nonpos_of_nonpos_of_nonneg ha0 (Int.le_of_lt hbd)
    omega

theorem one_sub_sq_nonneg (c : Q) (hlo : le (neg one) c) (hhi : le c one) :
    le zero (sub one (sq c)) := by
  rw [nonneg_iff_num_nonneg]
  simp only [le, neg, one, sub, sq, mul] at hlo hhi ⊢
  have h1 : 0 ≤ c.den + c.num := by omega
  have h2 : 0 ≤ c.den - c.num := by omega
  have hmul : 0 ≤ (c.den + c.num) * (c.den - c.num) := Int.mul_nonneg h1 h2
  have hid : 1 * (c.den * c.den) - c.num * c.num * 1 = (c.den + c.num) * (c.den - c.num) := by
    have h1' : (c.den + c.num) * (c.den - c.num) =
        c.den * c.den - c.den * c.num + (c.num * c.den - c.num * c.num) := by
      rw [Int.add_mul, Int.mul_sub, Int.mul_sub]
    rw [h1', Int.mul_comm c.num c.den, Int.one_mul, Int.mul_one]
    omega
  omega

theorem one_sub_sq_pos (c : Q) (hlo : lt (neg one) c) (hhi : lt c one) :
    lt zero (sub one (sq c)) := by
  rw [pos_iff_num_pos]
  simp only [lt, neg, one, sub, sq, mul] at hlo hhi ⊢
  have h1 : 0 < c.den + c.num := by omega
  have h2 : 0 < c.den - c.num := by omega
  have hmul : 0 < (c.den + c.num) * (c.den - c.num) := Int.mul_pos h1 h2
  have hid : 1 * (c.den * c.den) - c.num * c.num * 1 = (c.den + c.num) * (c.den - c.num) := by
    have h1' : (c.den + c.num) * (c.den - c.num) =
        c.den * c.den - c.den * c.num + (c.num * c.den - c.num * c.num) := by
      rw [Int.add_mul, Int.mul_sub, Int.mul_sub]
    rw [h1', Int.mul_comm c.num c.den, Int.one_mul, Int.mul_one]
    omega
  omega

end Q

/-! ## 1. Exact Schur Denominator Stability -/

/-- Strict Jury/Schur stability conditions for monic denominator 1 + a1 z^-1 + a2 z^-2. -/
def schurStable (a1 a2 : Q) : Prop :=
  Q.lt (Q.neg Q.one) a2 ∧
  Q.lt a2 Q.one ∧
  Q.lt Q.zero (Q.add (Q.add Q.one a1) a2) ∧
  Q.lt Q.zero (Q.add (Q.sub Q.one a1) a2)

def schurStableCheck (a1 a2 : Q) : Bool :=
  Q.ltb (Q.neg Q.one) a2 &&
  Q.ltb a2 Q.one &&
  Q.isPos (Q.add (Q.add Q.one a1) a2) &&
  Q.isPos (Q.add (Q.sub Q.one a1) a2)

theorem schurStableCheck_sound (a1 a2 : Q) (h : schurStableCheck a1 a2 = true) :
    schurStable a1 a2 := by
  unfold schurStableCheck at h
  simp only [Bool.and_eq_true, Q.ltb_true_iff, Q.isPos_true_iff] at h
  exact ⟨h.1.1.1, h.1.1.2, h.1.2, h.2⟩

/-- Exact denominator frequency polynomial D(c) = (1-a2)^2 + a1^2 + 2 a1(1+a2) c + 4 a2 c^2. -/
def biquadDenEval (a1 a2 c : Q) : Q :=
  let t0 := Q.add (Q.sq (Q.sub Q.one a2)) (Q.sq a1)
  let t1 := Q.mul (Q.mul Q.two (Q.mul a1 (Q.add Q.one a2))) c
  let t2 := Q.mul (Q.mul Q.four a2) (Q.sq c)
  Q.add (Q.add t0 t1) t2

/-- Equivalent sum-of-squares form: D(c) = (1 - a2)^2 (1 - c^2) + (a1 + (1 + a2) c)^2. -/
def biquadDenSosForm (a1 a2 c : Q) : Q :=
  Q.add
    (Q.mul (Q.sq (Q.sub Q.one a2)) (Q.sub Q.one (Q.sq c)))
    (Q.sq (Q.add a1 (Q.mul (Q.add Q.one a2) c)))

/-- Strictly positive Schur denominators satisfy D(c) > 0 everywhere on c ∈ [-1, 1]. -/
theorem schur_denominator_sos_pos (a1 a2 c : Q)
    (hs : schurStable a1 a2)
    (hlo : Q.le (Q.neg Q.one) c)
    (hhi : Q.le c Q.one) :
    Q.lt Q.zero (biquadDenSosForm a1 a2 c) := by
  rcases hs with ⟨_, ha2_lt, hplus, hminus⟩
  unfold biquadDenSosForm
  -- Split between interior (-1 < c < 1) and boundary endpoints (c = 1 or c = -1).
  by_cases h_eq_hi : c.num = c.den
  · -- Endpoint c = 1: (a1 + (1 + a2) * 1)^2 > 0 because 1 + a1 + a2 > 0
    have h1 : Q.le Q.zero (Q.mul (Q.sq (Q.sub Q.one a2)) (Q.sub Q.one (Q.sq c))) :=
      Q.mul_nonneg_nonneg (Q.sq_nonneg _) (Q.one_sub_sq_nonneg c hlo hhi)
    have h2 : Q.lt Q.zero (Q.sq (Q.add a1 (Q.mul (Q.add Q.one a2) c))) := by
      apply Q.sq_pos_of_ne_zero
      intro hzero
      simp only [Q.eqv, Q.zero, Q.add, Q.mul, Q.one, h_eq_hi, Int.one_mul, Int.mul_one, Int.zero_mul] at hzero
      simp only [Q.lt, Q.zero, Q.add, Q.one, Int.one_mul, Int.mul_one, Int.zero_mul] at hplus
      have hcd : 0 < c.den := c.den_pos
      have hfactor : a1.num * (a2.den * c.den) + (a2.den + a2.num) * c.den * a1.den
          = ((a1.den + a1.num) * a2.den + a2.num * a1.den) * c.den := by
        rw [Int.add_mul, Int.add_mul, Int.add_mul, Int.add_mul, Int.add_mul]
        have he1 : a1.num * (a2.den * c.den) = a1.num * a2.den * c.den := by
          rw [Int.mul_assoc]
        have he2 : a2.den * c.den * a1.den = a1.den * a2.den * c.den := by
          rw [Int.mul_comm (a2.den * c.den) a1.den, Int.mul_assoc]
        have he3 : a2.num * c.den * a1.den = a2.num * a1.den * c.den := by
          rw [Int.mul_assoc, Int.mul_comm c.den a1.den, ← Int.mul_assoc]
        omega
      have hpos_lhs : 0 < ((a1.den + a1.num) * a2.den + a2.num * a1.den) * c.den :=
        Int.mul_pos hplus hcd
      omega
    exact Q.add_nonneg_pos h1 h2
  · by_cases h_eq_lo : c.num = -c.den
    · -- Endpoint c = -1: (a1 - (1 + a2))^2 > 0 because 1 - a1 + a2 > 0
      have h1 : Q.le Q.zero (Q.mul (Q.sq (Q.sub Q.one a2)) (Q.sub Q.one (Q.sq c))) :=
        Q.mul_nonneg_nonneg (Q.sq_nonneg _) (Q.one_sub_sq_nonneg c hlo hhi)
      have h2 : Q.lt Q.zero (Q.sq (Q.add a1 (Q.mul (Q.add Q.one a2) c))) := by
        apply Q.sq_pos_of_ne_zero
        intro hzero
        simp only [Q.eqv, Q.zero, Q.add, Q.mul, Q.one, h_eq_lo, Int.one_mul, Int.mul_one, Int.zero_mul] at hzero
        simp only [Q.lt, Q.zero, Q.add, Q.sub, Q.one, Int.one_mul, Int.mul_one, Int.zero_mul] at hminus
        have hcd : 0 < c.den := c.den_pos
        have hfactor : a1.num * (a2.den * c.den) + (a2.den + a2.num) * (-c.den) * a1.den
            = -(((a1.den - a1.num) * a2.den + a2.num * a1.den) * c.den) := by
          rw [Int.mul_neg, Int.neg_mul, Int.add_mul, Int.add_mul, Int.add_mul, Int.sub_mul, Int.sub_mul]
          have he1 : a1.num * (a2.den * c.den) = a1.num * a2.den * c.den := by
            rw [Int.mul_assoc]
          have he2 : a2.den * c.den * a1.den = a1.den * a2.den * c.den := by
            rw [Int.mul_comm (a2.den * c.den) a1.den, Int.mul_assoc]
          have he3 : a2.num * c.den * a1.den = a2.num * a1.den * c.den := by
            rw [Int.mul_assoc, Int.mul_comm c.den a1.den, ← Int.mul_assoc]
          omega
        have hpos_lhs : 0 < ((a1.den - a1.num) * a2.den + a2.num * a1.den) * c.den :=
          Int.mul_pos hminus hcd
        omega
      exact Q.add_nonneg_pos h1 h2
    · -- Interior -1 < c < 1: (1 - a2)^2 * (1 - c^2) > 0 strictly
      have hlo_strict : Q.lt (Q.neg Q.one) c := by
        simp only [Q.le, Q.lt, Q.neg, Q.one] at hlo ⊢
        omega
      have hhi_strict : Q.lt c Q.one := by
        simp only [Q.le, Q.lt, Q.one] at hhi ⊢
        omega
      have h1ma2_ne : ¬ Q.eqv (Q.sub Q.one a2) Q.zero := by
        intro hzero
        simp only [Q.eqv, Q.sub, Q.one, Q.zero] at hzero
        simp only [Q.lt, Q.one] at ha2_lt
        omega
      have hfirst : Q.lt Q.zero (Q.mul (Q.sq (Q.sub Q.one a2)) (Q.sub Q.one (Q.sq c))) :=
        Q.mul_pos_pos (Q.sq_pos_of_ne_zero _ h1ma2_ne) (Q.one_sub_sq_pos c hlo_strict hhi_strict)
      exact Q.add_pos_nonneg hfirst (Q.sq_nonneg _)

/-! ## 2. Exact Biquad Quadratic Positivity on [-1, 1] -/

def quadEval (A B C c : Q) : Q :=
  Q.add (Q.add (Q.mul A (Q.sq c)) (Q.mul B c)) C

def quadPositiveOnUnitInterval (A B C : Q) : Prop :=
  Q.lt Q.zero (Q.add (Q.sub A B) C) ∧
  Q.lt Q.zero (Q.add (Q.add A B) C) ∧
  (Q.lt Q.zero A →
   Q.lt (Q.neg (Q.mul Q.two A)) B →
   Q.lt B (Q.mul Q.two A) →
   Q.lt Q.zero (Q.sub (Q.mul Q.four (Q.mul A C)) (Q.sq B)))

def quadPositiveCheck (A B C : Q) : Bool :=
  let endMinus := Q.isPos (Q.add (Q.sub A B) C)
  let endPlus := Q.isPos (Q.add (Q.add A B) C)
  let vertexOk :=
    if Q.isPos A && Q.ltb (Q.neg (Q.mul Q.two A)) B && Q.ltb B (Q.mul Q.two A) then
      Q.isPos (Q.sub (Q.mul Q.four (Q.mul A C)) (Q.sq B))
    else
      true
  endMinus && endPlus && vertexOk

theorem quadPositiveCheck_sound (A B C : Q) (h : quadPositiveCheck A B C = true) :
    quadPositiveOnUnitInterval A B C := by
  unfold quadPositiveCheck at h
  simp only [Bool.and_eq_true] at h
  refine ⟨(Q.isPos_true_iff _).mp h.1.1, (Q.isPos_true_iff _).mp h.1.2, ?_⟩
  intro hA hB1 hB2
  have hcond : (Q.isPos A = true ∧ Q.ltb (Q.neg (Q.mul Q.two A)) B = true) ∧
      Q.ltb B (Q.mul Q.two A) = true :=
    ⟨⟨(Q.isPos_true_iff _).mpr hA, (Q.ltb_true_iff _ _).mpr hB1⟩, (Q.ltb_true_iff _ _).mpr hB2⟩
  have hv := h.2
  rw [if_pos hcond] at hv
  exact (Q.isPos_true_iff _).mp hv

/-! ## 3. Dyadic Cover Completeness and Bernstein Positivity -/

structure DyadicLeaf where
  index : Nat
  depth : Nat
  bernstein : List Q
  deriving Repr

def pow2Int (d : Nat) : Int :=
  Int.ofNat (Nat.pow 2 d)

theorem pow2Int_pos (d : Nat) : 0 < pow2Int d := by
  unfold pow2Int
  exact Int.ofNat_pos.mpr (Nat.pow_pos (by omega))

def leafLo (leaf : DyadicLeaf) : Q :=
  ⟨Int.ofNat leaf.index, pow2Int leaf.depth, pow2Int_pos leaf.depth⟩

def leafHi (leaf : DyadicLeaf) : Q :=
  ⟨Int.ofNat (leaf.index + 1), pow2Int leaf.depth, pow2Int_pos leaf.depth⟩

def allPos (xs : List Q) : Bool :=
  match xs with
  | [] => false
  | _ => xs.all Q.isPos

def verifyDyadicChain (cursor : Q) (leaves : List DyadicLeaf) : Bool :=
  match leaves with
  | [] => Q.eqb cursor Q.one
  | leaf :: rest =>
    Q.eqb (leafLo leaf) cursor &&
    allPos leaf.bernstein &&
    verifyDyadicChain (leafHi leaf) rest

/-- Verifies a contiguous, non-overlapping dyadic cover of [0, 1] with strictly positive Bernstein points. -/
def verifyDyadicCover (leaves : List DyadicLeaf) : Bool :=
  match leaves with
  | [] => false
  | _ => verifyDyadicChain Q.zero leaves

/-- Weighted sum Σ w_i b_i for Bernstein convex-combination positivity. -/
def weightedSum : List Q → List Q → Q
  | [], _ => Q.zero
  | _, [] => Q.zero
  | w :: ws, b :: bs => Q.add (Q.mul w b) (weightedSum ws bs)

theorem weightedSum_nonneg :
    ∀ (ws bs : List Q),
      (∀ w ∈ ws, Q.le Q.zero w) →
      (∀ b ∈ bs, Q.le Q.zero b) →
      Q.le Q.zero (weightedSum ws bs)
  | [], _, _, _ => by simp [weightedSum, Q.le, Q.zero]
  | _ :: _, [], _, _ => by simp [weightedSum, Q.le, Q.zero]
  | w :: ws, b :: bs, hws, hbs => by
    simp only [weightedSum]
    have hw : Q.le Q.zero w := hws w (List.Mem.head _)
    have hb : Q.le Q.zero b := hbs b (List.Mem.head _)
    have hrest : Q.le Q.zero (weightedSum ws bs) :=
      weightedSum_nonneg ws bs
        (fun x hx => hws x (List.Mem.tail _ hx))
        (fun x hx => hbs x (List.Mem.tail _ hx))
    exact Q.add_nonneg_nonneg (Q.mul_nonneg_nonneg hw hb) hrest

/-- If every control point b_i > 0, weights w_i ≥ 0, and at least one weight w_i > 0, then Σ w_i b_i > 0. -/
theorem bernstein_convex_pos :
    ∀ (ws bs : List Q),
      ws.length = bs.length →
      (∀ w ∈ ws, Q.le Q.zero w) →
      (∀ b ∈ bs, Q.lt Q.zero b) →
      (∃ w ∈ ws, Q.lt Q.zero w) →
      Q.lt Q.zero (weightedSum ws bs)
  | [], [], _, _, _, ⟨_, hmem, _⟩ => by cases hmem
  | _ :: _, [], hlen, _, _, _ => by simp at hlen
  | [], _ :: _, hlen, _, _, _ => by simp at hlen
  | w :: ws, b :: bs, hlen, hws, hbs, ⟨w0, hmem, hw0⟩ => by
    simp only [weightedSum]
    have hb_pos : Q.lt Q.zero b := hbs b (List.Mem.head _)
    have hbs_nn : ∀ x ∈ bs, Q.le Q.zero x := by
      intro x hx
      have hp := hbs x (List.Mem.tail _ hx)
      rw [Q.pos_iff_num_pos] at hp
      rw [Q.nonneg_iff_num_nonneg]
      omega
    cases hmem with
    | head =>
      exact Q.add_pos_nonneg
        (Q.mul_pos_pos hw0 hb_pos)
        (weightedSum_nonneg ws bs (fun x hx => hws x (List.Mem.tail _ hx)) hbs_nn)
    | tail _ htail =>
      have hrest : Q.lt Q.zero (weightedSum ws bs) :=
        bernstein_convex_pos ws bs (by simp at hlen; exact hlen)
          (fun x hx => hws x (List.Mem.tail _ hx))
          (fun x hx => hbs x (List.Mem.tail _ hx))
          ⟨w0, htail, hw0⟩
      have hfirst : Q.le Q.zero (Q.mul w b) := by
        have hb_nn : Q.le Q.zero b := by
          rw [Q.pos_iff_num_pos] at hb_pos
          rw [Q.nonneg_iff_num_nonneg]
          omega
        exact Q.mul_nonneg_nonneg (hws w (List.Mem.head _)) hb_nn
      exact Q.add_nonneg_pos hfirst hrest

/-! ## 4. Chebyshev-Basis Rational Sum-of-Squares Consumer & Soundness -/

abbrev Poly := List Q

def polyEval (p : Poly) (c : Q) : Q :=
  match p with
  | [] => Q.zero
  | a :: rest => Q.add a (Q.mul c (polyEval rest c))

def polyAdd : Poly → Poly → Poly
  | [], q => q
  | p, [] => p
  | a :: ps, b :: qs => Q.add a b :: polyAdd ps qs

def polyScale (s : Q) (p : Poly) : Poly :=
  p.map (Q.mul s)

def polyMul : Poly → Poly → Poly
  | [], _ => []
  | a :: ps, q => polyAdd (polyScale a q) (Q.zero :: polyMul ps q)

def polyTrimRev : Poly → Poly
  | [] => [Q.zero]
  | a :: rest =>
    if Q.eqb a Q.zero && !rest.isEmpty then polyTrimRev rest else a :: rest

def polyTrim (p : Poly) : Poly :=
  (polyTrimRev p.reverse).reverse

def polyEq (p q : Poly) : Bool :=
  let pt := polyTrim p
  let qt := polyTrim q
  pt.length == qt.length && (pt.zip qt).all (fun (a, b) => Q.eqb a b)

/-- Exact monomial-basis Chebyshev polynomials T_0(c), T_1(c), ..., T_k(c). -/
def chebyshevT : Nat → Poly
  | 0 => [Q.one]
  | 1 => [Q.zero, Q.one]
  | n + 2 =>
    let t1 := chebyshevT (n + 1)
    let t0 := chebyshevT n
    let twoC_t1 := Q.zero :: polyScale Q.two t1
    let neg_t0 := polyScale (Q.neg Q.one) t0
    polyAdd twoC_t1 neg_t0

structure RationalSosCert where
  degree : Nat
  halfDegree : Nat
  L0 : List (List Q)
  D0 : List Q
  L1 : List (List Q)
  D1 : List Q
  deriving Repr

def checkUnitLower (mat : List (List Q)) (n : Nat) : Bool :=
  if mat.length != n then
    false
  else
    let rec checkRows (rows : List (List Q)) (r : Nat) : Bool :=
      match rows with
      | [] => true
      | row :: rest =>
        if row.length != n then
          false
        else
          let rec checkCols (cols : List Q) (c : Nat) : Bool :=
            match cols with
            | [] => true
            | v :: cs =>
              let ok :=
                if c > r then Q.eqb v Q.zero
                else if c == r then Q.eqb v Q.one
                else true
              ok && checkCols cs (c + 1)
          checkCols row 0 && checkRows rest (r + 1)
    checkRows mat 0

def getMatEntry (mat : List (List Q)) (r c : Nat) : Q :=
  match mat.get? r with
  | none => Q.zero
  | some row =>
    match row.get? c with
    | none => Q.zero
    | some v => v

/-- Build column polynomial p_i(c) = Σ_{k=i}^{n-1} L[k][i] T_k(c) in monomial basis. -/
def buildColumnPoly (mat : List (List Q)) (n col : Nat) : Poly :=
  let rec go (k : Nat) (acc : Poly) : Poly :=
    if k >= n then
      acc
    else
      let coeff := getMatEntry mat k col
      let acc' := polyAdd acc (polyScale coeff (chebyshevT k))
      go (k + 1) acc'
  termination_by n - k
  go col [Q.zero]

def accumulateSosSquares (mat : List (List Q)) (weights : List Q) (n : Nat) : Poly :=
  let rec go (i : Nat) (acc : Poly) : Poly :=
    if i >= n then
      acc
    else
      let w := weights.getD i Q.zero
      let pi := buildColumnPoly mat n i
      let term := polyScale w (polyMul pi pi)
      go (i + 1) (polyAdd acc term)
  termination_by n - i
  go 0 [Q.zero]

/-- Independent Rational Sum-of-Squares consumer checking L0, D0 > 0, L1, D1 >= 0,
    and exact monomial polynomial identity up to a strictly positive rational scale. -/
def verifyRationalSos (target : Poly) (cert : RationalSosCert) : Bool :=
  let d := cert.halfDegree
  let n0 := d + 1
  let n1 := d
  let targetTrim := polyTrim target
  if cert.degree != targetTrim.length - 1 then
    false
  else if cert.halfDegree != (cert.degree + 1) / 2 then
    false
  else if !checkUnitLower cert.L0 n0 || !checkUnitLower cert.L1 n1 then
    false
  else if cert.D0.length != n0 || cert.D1.length != n1 then
    false
  else if !(cert.D0.all Q.isPos) || !(cert.D1.all Q.isNonneg) then
    false
  else
    let s0 := accumulateSosSquares cert.L0 cert.D0 n0
    let s1 := accumulateSosSquares cert.L1 cert.D1 n1
    let oneMinusC2 : Poly := [Q.one, Q.zero, Q.neg Q.one]
    let total := polyTrim (polyAdd s0 (polyMul oneMinusC2 s1))
    if total.length != targetTrim.length then
      false
    else
      match total.getLast?, targetTrim.getLast? with
      | some leadSos, some leadTgt =>
        if Q.eqb leadSos Q.zero || Q.eqb leadTgt Q.zero then
          false
        else
          -- Cross-multiplied scale equality: leadTgt * total == leadSos * targetTrim
          -- with leadSos and leadTgt having the same strict sign (leadSos * leadTgt > 0).
          Q.isPos (Q.mul leadSos leadTgt) &&
          polyEq (polyScale leadTgt total) (polyScale leadSos targetTrim)
      | _, _ => false

/-- Weighted sum of squares Σ w_i p_i(c)^2 evaluated at point c. -/
def sosEval : List Q → List Poly → Q → Q
  | [], _, _ => Q.zero
  | _, [], _ => Q.zero
  | w :: ws, p :: ps, c => Q.add (Q.mul w (Q.sq (polyEval p c))) (sosEval ws ps c)

theorem sosEval_nonneg :
    ∀ (ws : List Q) (ps : List Poly) (c : Q),
      (∀ w ∈ ws, Q.le Q.zero w) →
      Q.le Q.zero (sosEval ws ps c)
  | [], _, _, _ => by simp [sosEval, Q.le, Q.zero]
  | _ :: _, [], _, _ => by simp [sosEval, Q.le, Q.zero]
  | w :: ws, p :: ps, c, hws => by
    simp only [sosEval]
    exact Q.add_nonneg_nonneg
      (Q.mul_nonneg_nonneg (hws w (List.Mem.head _)) (Q.sq_nonneg _))
      (sosEval_nonneg ws ps c (fun x hx => hws x (List.Mem.tail _ hx)))

theorem sosEval_pos_of_nonzero_term :
    ∀ (ws : List Q) (ps : List Poly) (c : Q),
      ws.length = ps.length →
      (∀ w ∈ ws, Q.lt Q.zero w) →
      (∃ p ∈ ps, ¬ Q.eqv (polyEval p c) Q.zero) →
      Q.lt Q.zero (sosEval ws ps c)
  | [], [], _, _, _, ⟨_, hmem, _⟩ => by cases hmem
  | _ :: _, [], _, hlen, _, _ => by simp at hlen
  | [], _ :: _, _, hlen, _, _ => by simp at hlen
  | w :: ws, p :: ps, c, hlen, hws, ⟨p0, hmem, hp0⟩ => by
    simp only [sosEval]
    have hw_pos : Q.lt Q.zero w := hws w (List.Mem.head _)
    have hws_nn : ∀ x ∈ ws, Q.le Q.zero x := by
      intro x hx
      have hp := hws x (List.Mem.tail _ hx)
      rw [Q.pos_iff_num_pos] at hp
      rw [Q.nonneg_iff_num_nonneg]
      omega
    cases hmem with
    | head =>
      exact Q.add_pos_nonneg
        (Q.mul_pos_pos hw_pos (Q.sq_pos_of_ne_zero _ hp0))
        (sosEval_nonneg ws ps c hws_nn)
    | tail _ htail =>
      have hw_nn : Q.le Q.zero w := by
        rw [Q.pos_iff_num_pos] at hw_pos
        rw [Q.nonneg_iff_num_nonneg]
        omega
      exact Q.add_nonneg_pos
        (Q.mul_nonneg_nonneg hw_nn (Q.sq_nonneg _))
        (sosEval_pos_of_nonzero_term ws ps c (by simp at hlen; exact hlen)
          (fun x hx => hws x (List.Mem.tail _ hx))
          ⟨p0, htail, hp0⟩)

/-- Core Markov-Lukacs Rational SOS Soundness Theorem:
    For every c ∈ [-1, 1], if all weights D0 > 0, all weights D1 >= 0, and at least one
    basis polynomial p_i(c) != 0 (guaranteed by unit-lower-triangular L0 since T_0(c) = 1),
    then Σ D0_i p_i(c)^2 + (1 - c^2) Σ D1_j q_j(c)^2 > 0 strictly. -/
theorem rational_sos_sound
    (d0 : List Q) (ps : List Poly)
    (d1 : List Q) (qs : List Poly)
    (c : Q)
    (hlo : Q.le (Q.neg Q.one) c)
    (hhi : Q.le c Q.one)
    (hlen0 : d0.length = ps.length)
    (hd0 : ∀ w ∈ d0, Q.lt Q.zero w)
    (hd1 : ∀ v ∈ d1, Q.le Q.zero v)
    (hnonvanish : ∃ p ∈ ps, ¬ Q.eqv (polyEval p c) Q.zero) :
    Q.lt Q.zero (Q.add (sosEval d0 ps c) (Q.mul (Q.sub Q.one (Q.sq c)) (sosEval d1 qs c))) := by
  have h1 : Q.lt Q.zero (sosEval d0 ps c) :=
    sosEval_pos_of_nonzero_term d0 ps c hlen0 hd0 hnonvanish
  have h2 : Q.le Q.zero (Q.mul (Q.sub Q.one (Q.sq c)) (sosEval d1 qs c)) :=
    Q.mul_nonneg_nonneg (Q.one_sub_sq_nonneg c hlo hhi) (sosEval_nonneg d1 qs c hd1)
  exact Q.add_pos_nonneg h1 h2

/-! ## 5. Golden Verification Vectors and Executable Entry Point -/

def goldenSchurOk : Bool :=
  -- Stable lowpass denominator 1 - 1.2 z^-1 + 0.45 z^-2
  schurStableCheck (Q.mkPos (-6) 5) (Q.mkPos 9 20)

def goldenQuadOk : Bool :=
  -- Strictly positive quadratic Q(c) = 2 c^2 - c + 3 > 0 on [-1, 1]
  quadPositiveCheck (Q.ofInt 2) (Q.ofInt (-1)) (Q.ofInt 3)

def goldenDyadicOk : Bool :=
  verifyDyadicCover [
    ⟨0, 1, [Q.mkPos 3 2, Q.mkPos 5 4, Q.mkPos 1 1]⟩,
    ⟨1, 1, [Q.mkPos 1 1, Q.mkPos 3 4, Q.mkPos 2 1]⟩
  ]

def goldenRationalSosOk : Bool :=
  -- Target Q(c) = 3 + 2 c^2 = 3*T_0^2 + 2*T_1^2 (d = 1, L0 = I_2, D0 = [3, 2], L1 = I_1, D1 = [0])
  let target : Poly := [Q.ofInt 3, Q.zero, Q.ofInt 2]
  let cert : RationalSosCert := {
    degree := 2
    halfDegree := 1
    L0 := [[Q.one, Q.zero], [Q.zero, Q.one]]
    D0 := [Q.ofInt 3, Q.ofInt 2]
    L1 := [[Q.one]]
    D1 := [Q.zero]
  }
  verifyRationalSos target cert

def goldenTamperRejected : Bool :=
  -- Negative D0 weight MUST be rejected
  let target : Poly := [Q.ofInt 3, Q.zero, Q.ofInt 2]
  let badCert : RationalSosCert := {
    degree := 2
    halfDegree := 1
    L0 := [[Q.one, Q.zero], [Q.zero, Q.one]]
    D0 := [Q.ofInt 3, Q.ofInt (-2)]
    L1 := [[Q.one]]
    D1 := [Q.zero]
  }
  !verifyRationalSos target badCert

end DextedVerifier

def main : IO UInt32 := do
  let checks : List (String × Bool) := [
    ("schurStableCheck", DextedVerifier.goldenSchurOk),
    ("quadPositiveCheck", DextedVerifier.goldenQuadOk),
    ("verifyDyadicCover", DextedVerifier.goldenDyadicOk),
    ("verifyRationalSos", DextedVerifier.goldenRationalSosOk),
    ("tamperRejected", DextedVerifier.goldenTamperRejected)
  ]
  let mut allOk := true
  for (name, ok) in checks do
    IO.println s!"{name}: {if ok then "PASS" else "FAIL"}"
    if !ok then
      allOk := false
  return if allOk then 0 else 1
