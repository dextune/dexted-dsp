/-
  DextedVerifier.lean — Minimal Standalone Lean 4 Proof-Carrying Consumer Kernel
  Toolchain: leanprover/lean4:v4.14.0 (zero Mathlib / external dependencies)

  Formalizes the four rational consumer verification obligations for Dexted DSP:
    1. Exact Schur denominator stability (`schurStable`, `schurStable_den_pos`),
    2. Exact biquad quadratic positivity on [-1, 1] (`quadPositiveOnUnitInterval`,
       `quadPositiveCheck_eval_pos`),
    3. Dyadic cover completeness and Bernstein positivity (`verifyDyadicCover`,
       `verifyDyadicTiling`, `bernstein_convex_pos`),
    4. Chebyshev-basis Rational Sum-of-Squares positivity (`verifyRationalSos`,
       `verifyRationalSos_sound`).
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

theorem int_mul_self_nonneg (x : Int) : 0 ≤ x * x := by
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

theorem pos_of_mul_pos_left {a b : Q} (ha : lt zero a) (hab : lt zero (mul a b)) : lt zero b := by
  rw [pos_iff_num_pos] at ha hab ⊢
  simp only [mul] at hab
  if hb : 0 < b.num then
    exact hb
  else
    have hb0 : b.num ≤ 0 := by omega
    have hneg : a.num * b.num ≤ 0 := Int.mul_nonpos_of_nonneg_of_nonpos (Int.le_of_lt ha) hb0
    omega

theorem eqv_refl (a : Q) : eqv a a := rfl

theorem eqv_symm {a b : Q} (h : eqv a b) : eqv b a := h.symm

theorem eqv_trans {a b c : Q} (hab : eqv a b) (hbc : eqv b c) : eqv a c := by
  unfold eqv at hab hbc ⊢
  have h1 : a.num * c.den * b.den = c.num * a.den * b.den := by
    calc a.num * c.den * b.den
        = (a.num * b.den) * c.den := by rw [Int.mul_assoc, Int.mul_comm c.den b.den, ← Int.mul_assoc]
      _ = (b.num * a.den) * c.den := by rw [hab]
      _ = (b.num * c.den) * a.den := by rw [Int.mul_assoc, Int.mul_comm a.den c.den, ← Int.mul_assoc]
      _ = (c.num * b.den) * a.den := by rw [hbc]
      _ = c.num * a.den * b.den := by rw [Int.mul_assoc, Int.mul_comm b.den a.den, ← Int.mul_assoc]
  have hbd : b.den ≠ 0 := by have := b.den_pos; omega
  exact Int.eq_of_mul_eq_mul_right hbd h1

theorem add_congr {a b c d : Q} (h1 : eqv a b) (h2 : eqv c d) : eqv (add a c) (add b d) := by
  unfold eqv at h1 h2 ⊢
  simp only [add]
  rw [Int.add_mul, Int.add_mul]
  have t1 : a.num * c.den * (b.den * d.den) = b.num * d.den * (a.den * c.den) := by
    calc a.num * c.den * (b.den * d.den)
        = (a.num * b.den) * (c.den * d.den) := by
          rw [Int.mul_assoc, ← Int.mul_assoc c.den b.den d.den, Int.mul_comm c.den b.den,
              Int.mul_assoc b.den c.den d.den, ← Int.mul_assoc]
      _ = (b.num * a.den) * (c.den * d.den) := by rw [h1]
      _ = b.num * d.den * (a.den * c.den) := by
          rw [Int.mul_assoc, Int.mul_comm c.den d.den, ← Int.mul_assoc a.den d.den c.den,
              Int.mul_comm a.den d.den, Int.mul_assoc d.den a.den c.den, ← Int.mul_assoc]
  have t2 : c.num * a.den * (b.den * d.den) = d.num * b.den * (a.den * c.den) := by
    calc c.num * a.den * (b.den * d.den)
        = (c.num * d.den) * (a.den * b.den) := by
          rw [Int.mul_assoc, Int.mul_comm b.den d.den, ← Int.mul_assoc a.den d.den b.den,
              Int.mul_comm a.den d.den, Int.mul_assoc d.den a.den b.den, ← Int.mul_assoc]
      _ = (d.num * c.den) * (a.den * b.den) := by rw [h2]
      _ = d.num * b.den * (a.den * c.den) := by
          rw [Int.mul_assoc, Int.mul_comm a.den b.den, ← Int.mul_assoc c.den b.den a.den,
              Int.mul_comm c.den b.den, Int.mul_assoc b.den c.den a.den, Int.mul_comm c.den a.den,
              ← Int.mul_assoc]
  rw [t1, t2]

theorem mul_congr {a b c d : Q} (h1 : eqv a b) (h2 : eqv c d) : eqv (mul a c) (mul b d) := by
  unfold eqv at h1 h2 ⊢
  simp only [mul]
  calc a.num * c.num * (b.den * d.den)
      = (a.num * b.den) * (c.num * d.den) := by
        rw [Int.mul_assoc, ← Int.mul_assoc c.num b.den d.den, Int.mul_comm c.num b.den,
            Int.mul_assoc b.den c.num d.den, ← Int.mul_assoc]
    _ = (b.num * a.den) * (d.num * c.den) := by rw [h1, h2]
    _ = b.num * d.num * (a.den * c.den) := by
        rw [Int.mul_assoc, ← Int.mul_assoc a.den d.num c.den, Int.mul_comm a.den d.num,
            Int.mul_assoc d.num a.den c.den, ← Int.mul_assoc]

theorem add_comm (a b : Q) : eqv (add a b) (add b a) := by
  unfold eqv; simp only [add]
  rw [Int.add_comm (a.num * b.den), Int.mul_comm a.den b.den]

theorem add_assoc (a b c : Q) : eqv (add (add a b) c) (add a (add b c)) := by
  unfold eqv; simp only [add]
  simp only [Int.add_mul]
  have h1 : a.num * b.den * c.den * (a.den * (b.den * c.den)) =
      a.num * (b.den * c.den) * (a.den * b.den * c.den) := by ac_rfl
  have h2 : b.num * a.den * c.den * (a.den * (b.den * c.den)) =
      b.num * c.den * a.den * (a.den * b.den * c.den) := by ac_rfl
  have h3 : c.num * (a.den * b.den) * (a.den * (b.den * c.den)) =
      c.num * b.den * a.den * (a.den * b.den * c.den) := by ac_rfl
  rw [h1, h2, h3, Int.add_assoc]

theorem add_zero (a : Q) : eqv (add a zero) a := by
  unfold eqv; simp [add, zero]

theorem zero_add (a : Q) : eqv (add zero a) a := by
  unfold eqv; simp [add, zero]

theorem mul_comm (a b : Q) : eqv (mul a b) (mul b a) := by
  unfold eqv; simp only [mul]
  rw [Int.mul_comm a.num b.num, Int.mul_comm a.den b.den]

theorem mul_assoc (a b c : Q) : eqv (mul (mul a b) c) (mul a (mul b c)) := by
  unfold eqv; simp only [mul]
  rw [Int.mul_assoc a.num b.num c.num, Int.mul_assoc a.den b.den c.den]

theorem mul_one (a : Q) : eqv (mul a one) a := by
  unfold eqv; simp [mul, one]

theorem one_mul (a : Q) : eqv (mul one a) a := by
  unfold eqv; simp [mul, one]

theorem mul_zero (a : Q) : eqv (mul a zero) zero := by
  unfold eqv; simp [mul, zero]

theorem zero_mul (a : Q) : eqv (mul zero a) zero := by
  unfold eqv; simp [mul, zero]

theorem mul_add (a b c : Q) : eqv (mul a (add b c)) (add (mul a b) (mul a c)) := by
  unfold eqv; simp only [mul, add]
  rw [Int.mul_add, Int.add_mul, Int.add_mul]
  have h1 : a.num * (b.num * c.den) * (a.den * b.den * (a.den * c.den)) =
      a.num * b.num * (a.den * c.den) * (a.den * (b.den * c.den)) := by
    calc a.num * (b.num * c.den) * (a.den * b.den * (a.den * c.den))
        = (a.num * b.num * c.den) * (a.den * b.den * (a.den * c.den)) := by rw [← Int.mul_assoc a.num b.num c.den]
      _ = (a.num * b.num) * (c.den * (a.den * b.den * (a.den * c.den))) := by rw [Int.mul_assoc]
      _ = (a.num * b.num) * ((a.den * c.den) * (a.den * (b.den * c.den))) := by
          congr 1
          calc c.den * (a.den * b.den * (a.den * c.den))
              = (a.den * c.den) * (c.den * (a.den * b.den)) := by
                rw [Int.mul_comm c.den (a.den * b.den * (a.den * c.den)), Int.mul_assoc,
                    Int.mul_comm (a.den * b.den) ((a.den * c.den) * c.den),
                    Int.mul_assoc (a.den * c.den) c.den (a.den * b.den)]
            _ = (a.den * c.den) * (a.den * (b.den * c.den)) := by
                congr 1
                rw [Int.mul_comm c.den (a.den * b.den), Int.mul_assoc]
      _ = a.num * b.num * (a.den * c.den) * (a.den * (b.den * c.den)) := by rw [← Int.mul_assoc]
  have h2 : a.num * (c.num * b.den) * (a.den * b.den * (a.den * c.den)) =
      a.num * c.num * (a.den * b.den) * (a.den * (b.den * c.den)) := by
    calc a.num * (c.num * b.den) * (a.den * b.den * (a.den * c.den))
        = (a.num * c.num * b.den) * (a.den * b.den * (a.den * c.den)) := by rw [← Int.mul_assoc a.num c.num b.den]
      _ = (a.num * c.num) * (b.den * (a.den * b.den * (a.den * c.den))) := by rw [Int.mul_assoc]
      _ = (a.num * c.num) * ((a.den * b.den) * (a.den * (b.den * c.den))) := by
          congr 1
          calc b.den * (a.den * b.den * (a.den * c.den))
              = (a.den * b.den) * (b.den * (a.den * c.den)) := by
                rw [← Int.mul_assoc b.den (a.den * b.den) (a.den * c.den),
                    Int.mul_comm b.den (a.den * b.den), Int.mul_assoc]
            _ = (a.den * b.den) * (a.den * (b.den * c.den)) := by
                congr 1
                rw [← Int.mul_assoc, Int.mul_comm b.den a.den, Int.mul_assoc]
      _ = a.num * c.num * (a.den * b.den) * (a.den * (b.den * c.den)) := by rw [← Int.mul_assoc]
  rw [h1, h2]

theorem add_mul (a b c : Q) : eqv (mul (add a b) c) (add (mul a c) (mul b c)) := by
  exact eqv_trans (mul_comm (add a b) c)
    (eqv_trans (mul_add c a b) (add_congr (mul_comm c a) (mul_comm c b)))

theorem sub_def_nonneg_of_le {a b : Q} (h : le a b) : le zero (sub b a) := by
  rw [nonneg_iff_num_nonneg]; unfold le at h; simp only [sub]; omega

theorem eqv_zero_of_eqv {a b : Q} (hab : eqv a b) (hb : eqv b zero) : eqv a zero :=
  eqv_trans hab hb

theorem ne_zero_of_eqv {a b : Q} (hab : eqv a b) (hb : ¬ eqv b zero) : ¬ eqv a zero := by
  intro ha; exact hb (eqv_trans (eqv_symm hab) ha)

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

set_option maxHeartbeats 3000000 in
/-- The frequency polynomial and the sum-of-squares form represent the same rational. -/
theorem biquadDenEval_eq_sosForm (a1 a2 c : Q) :
    Q.eqv (biquadDenEval a1 a2 c) (biquadDenSosForm a1 a2 c) := by
  simp only [biquadDenEval, biquadDenSosForm, Q.eqv, Q.add, Q.sub, Q.mul, Q.sq,
    Q.one, Q.two, Q.four, Int.sub_eq_add_neg, Int.add_mul, Int.mul_add, Int.neg_mul,
    Int.mul_neg, Int.neg_neg, Int.one_mul, Int.mul_one]
  simp only [Int.mul_assoc, Int.mul_comm, Int.mul_left_comm, Int.mul_neg]
  simp only [show (4 : Int) = 2 + 2 by decide, show (2 : Int) = 1 + 1 by decide, Int.mul_add, Int.mul_one]
  omega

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

/-- Strict positivity for the actual cosine frequency polynomial. -/
theorem schurStable_den_pos (a1 a2 c : Q)
    (hs : schurStable a1 a2) (hlo : Q.le (Q.neg Q.one) c) (hhi : Q.le c Q.one) :
    Q.lt Q.zero (biquadDenEval a1 a2 c) :=
  Q.pos_of_eqv_pos (biquadDenEval_eq_sosForm a1 a2 c) (schur_denominator_sos_pos a1 a2 c hs hlo hhi)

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

private theorem int_quad_pos (a b k x d : Int)
    (hd : 0 < d) (hlo : -d ≤ x) (hhi : x ≤ d)
    (hm : 0 < a - b + k) (hp : 0 < a + b + k)
    (hv : 0 < a → -2 * a < b → b < 2 * a → 0 < 4 * a * k - b * b) :
    0 < a * (x * x) + b * (x * d) + k * (d * d) := by
  have hd_nn : 0 ≤ d := Int.le_of_lt hd
  have hdx_lo : 0 ≤ d + x := by omega
  have hdx_hi : 0 ≤ d - x := by omega
  have hd2_pos : 0 < d * d := Int.mul_pos hd hd
  if ha : 0 < a then
    if hb1 : -2 * a < b then
      if hb2 : b < 2 * a then
        have hdisc : 0 < 4 * a * k - b * b := hv ha hb1 hb2
        have hsq : 0 ≤ (2 * a * x + b * d) * (2 * a * x + b * d) :=
          Q.int_mul_self_nonneg (2 * a * x + b * d)
        have hd2_disc : 0 < d * d * (4 * a * k - b * b) := Int.mul_pos hd2_pos hdisc
        have hid : 4 * a * (a * (x * x) + b * (x * d) + k * (d * d)) =
            (2 * a * x + b * d) * (2 * a * x + b * d) + d * d * (4 * a * k - b * b) := by
          rw [Int.mul_add, Int.mul_add, Int.add_mul, Int.mul_add, Int.mul_add, Int.mul_sub]
          have h42 : (4 : Int) = 2 * 2 := rfl
          have t1 : 4 * a * (a * (x * x)) = 2 * a * x * (2 * a * x) := by
            rw [h42]; ac_rfl
          have t2a : 2 * a * x * (b * d) = 2 * (a * b * x * d) := by ac_rfl
          have t2b : b * d * (2 * a * x) = 2 * (a * b * x * d) := by ac_rfl
          have t2c : 4 * a * (b * (x * d)) = 4 * (a * b * x * d) := by ac_rfl
          have t3 : 4 * a * (k * (d * d)) = d * d * (4 * a * k) := by ac_rfl
          have t4 : b * d * (b * d) = d * d * (b * b) := by ac_rfl
          omega
        have h4a : 0 < 4 * a := by omega
        have hprod : 0 < 4 * a * (a * (x * x) + b * (x * d) + k * (d * d)) := by omega
        if hres : 0 < a * (x * x) + b * (x * d) + k * (d * d) then
          exact hres
        else
          have hle0 : a * (x * x) + b * (x * d) + k * (d * d) ≤ 0 := by omega
          have hnp : 4 * a * (a * (x * x) + b * (x * d) + k * (d * d)) ≤ 0 :=
            Int.mul_nonpos_of_nonneg_of_nonpos (Int.le_of_lt h4a) hle0
          omega
      else
        -- Case b >= 2a: a x^2 + b x d + k d^2 = d^2(a - b + k) + (d + x)(a(x - d) + b d)
        have hbge : 2 * a ≤ b := by omega
        have h1 : 0 < d * d * (a - b + k) := Int.mul_pos hd2_pos hm
        have hterm : 0 ≤ a * (x - d) + b * d := by
          have hax : a * (-2 * d) ≤ a * (x - d) := Int.mul_le_mul_of_nonneg_left (by omega) (Int.le_of_lt ha)
          have hbd : (2 * a) * d ≤ b * d := Int.mul_le_mul_of_nonneg_right hbge hd_nn
          have hmul : a * (-2 * d) = -((2 * a) * d) := by
            have : a * (-2 * d) = -(a * (2 * d)) := by rw [Int.neg_mul, Int.mul_neg]
            rw [this]; congr 1; ac_rfl
          omega
        have h2 : 0 ≤ (d + x) * (a * (x - d) + b * d) := Int.mul_nonneg hdx_lo hterm
        have hid : a * (x * x) + b * (x * d) + k * (d * d) =
            d * d * (a - b + k) + (d + x) * (a * (x - d) + b * d) := by
          rw [Int.mul_add, Int.mul_sub, Int.add_mul, Int.mul_add, Int.mul_add,
              Int.mul_sub, Int.mul_sub, Int.mul_sub]
          have e1 : d * d * a = a * (d * d) := by ac_rfl
          have e2 : d * d * b = d * (b * d) := by ac_rfl
          have e3 : d * d * k = k * (d * d) := by ac_rfl
          have e4 : d * (a * x) = x * (a * d) := by ac_rfl
          have e5 : d * (a * d) = a * (d * d) := by ac_rfl
          have e6 : x * (a * x) = a * (x * x) := by ac_rfl
          have e7 : x * (b * d) = b * (x * d) := by ac_rfl
          omega
        omega
    else
      -- Case b <= -2a: a x^2 + b x d + k d^2 = d^2(a + b + k) + (d - x)(-a(x + d) - b d)
      have hble : b ≤ -2 * a := by omega
      have h1 : 0 < d * d * (a + b + k) := Int.mul_pos hd2_pos hp
      have hterm : 0 ≤ (-a) * (x + d) - b * d := by
        have hax : a * (x + d) ≤ a * (2 * d) := Int.mul_le_mul_of_nonneg_left (by omega) (Int.le_of_lt ha)
        have hbd : b * d ≤ (-2 * a) * d := Int.mul_le_mul_of_nonneg_right hble hd_nn
        have hmul1 : a * (2 * d) = (2 * a) * d := by ac_rfl
        have hmul2 : (-2 * a) * d = -((2 * a) * d) := by
          rw [Int.neg_mul, Int.neg_mul]
        rw [Int.neg_mul]
        omega
      have h2 : 0 ≤ (d - x) * ((-a) * (x + d) - b * d) := Int.mul_nonneg hdx_hi hterm
      have hid : a * (x * x) + b * (x * d) + k * (d * d) =
          d * d * (a + b + k) + (d - x) * ((-a) * (x + d) - b * d) := by
        rw [Int.mul_add, Int.mul_add, Int.sub_mul, Int.mul_sub, Int.mul_sub,
            Int.neg_mul, Int.mul_add, Int.mul_neg, Int.mul_neg, Int.mul_add, Int.mul_add]
        have e1 : d * d * a = a * (d * d) := by ac_rfl
        have e2 : d * d * b = d * (b * d) := by ac_rfl
        have e3 : d * d * k = k * (d * d) := by ac_rfl
        have e4 : d * (a * x) = x * (a * d) := by ac_rfl
        have e5 : d * (a * d) = a * (d * d) := by ac_rfl
        have e6 : x * (a * x) = a * (x * x) := by ac_rfl
        have e7 : x * (b * d) = b * (x * d) := by ac_rfl
        omega
      omega
  else
    -- Case a <= 0: 2(a x^2 + b x d + k d^2) = d(d - x)(a - b + k) + d(d + x)(a + b + k) + (-2a)(d^2 - x^2)
    have ha0 : 0 ≤ -2 * a := by omega
    have hdiff : 0 ≤ d * d - x * x := by
      have hm0 : 0 ≤ (d + x) * (d - x) := Int.mul_nonneg hdx_lo hdx_hi
      have hfac : (d + x) * (d - x) = d * d - x * x := by
        rw [Int.add_mul, Int.mul_sub, Int.mul_sub, Int.mul_comm x d]; omega
      omega
    have h3 : 0 ≤ (-2 * a) * (d * d - x * x) := Int.mul_nonneg ha0 hdiff
    have h12 : 0 < d * (d - x) * (a - b + k) + d * (d + x) * (a + b + k) := by
      if hpos1 : 0 < d - x then
        have p1 : 0 < d * (d - x) * (a - b + k) := Int.mul_pos (Int.mul_pos hd hpos1) hm
        have p2 : 0 ≤ d * (d + x) * (a + b + k) :=
          Int.mul_nonneg (Int.mul_nonneg hd_nn hdx_lo) (Int.le_of_lt hp)
        omega
      else
        have hpos2 : 0 < d + x := by omega
        have p1 : 0 ≤ d * (d - x) * (a - b + k) :=
          Int.mul_nonneg (Int.mul_nonneg hd_nn hdx_hi) (Int.le_of_lt hm)
        have p2 : 0 < d * (d + x) * (a + b + k) := Int.mul_pos (Int.mul_pos hd hpos2) hp
        omega
    have hid : 2 * (a * (x * x) + b * (x * d) + k * (d * d)) =
        d * (d - x) * (a - b + k) + d * (d + x) * (a + b + k) + (-2 * a) * (d * d - x * x) := by
      simp only [Int.mul_add, Int.mul_sub, Int.add_mul, Int.sub_mul, Int.neg_mul]
      have e1 : d * d * a = a * (d * d) := by ac_rfl
      have e2 : d * x * a = a * (x * d) := by ac_rfl
      have e3 : d * d * b = b * (d * d) := by ac_rfl
      have e4 : d * x * b = b * (x * d) := by ac_rfl
      have e5 : d * d * k = k * (d * d) := by ac_rfl
      have e6 : d * x * k = k * (x * d) := by ac_rfl
      have e7 : 2 * a * (d * d) = 2 * (a * (d * d)) := by ac_rfl
      have e8 : 2 * a * (x * x) = 2 * (a * (x * x)) := by ac_rfl
      omega
    omega

/-- End-to-End Biquad Quadratic Soundness Theorem:
    Whenever `quadPositiveCheck A B C = true`, the quadratic `A c^2 + B c + C` is
    strictly positive at EVERY rational point `c ∈ [-1, 1]`. -/
theorem quadPositiveCheck_eval_pos (A B C c : Q)
    (h : quadPositiveCheck A B C = true)
    (hlo : Q.le (Q.neg Q.one) c)
    (hhi : Q.le c Q.one) :
    Q.lt Q.zero (quadEval A B C c) := by
  have ⟨hminus, hplus, hvert⟩ := quadPositiveCheck_sound A B C h
  have hda : 0 < A.den := A.den_pos
  have hdb : 0 < B.den := B.den_pos
  have hdk : 0 < C.den := C.den_pos
  have hdx : 0 < c.den := c.den_pos
  have hlo' : -c.den ≤ c.num := by
    simp only [Q.le, Q.neg, Q.one, Int.neg_mul, Int.one_mul, Int.mul_one] at hlo; omega
  have hhi' : c.num ≤ c.den := by
    simp only [Q.le, Q.one, Int.mul_one] at hhi; omega
  let a := A.num * B.den * C.den
  let b := B.num * A.den * C.den
  let k := C.num * A.den * B.den
  have hm : 0 < a - b + k := by
    simp only [Q.lt, Q.zero, Q.add, Q.sub, Int.zero_mul, Int.mul_one] at hminus
    show 0 < A.num * B.den * C.den - B.num * A.den * C.den + C.num * A.den * B.den
    rw [Int.sub_mul] at hminus
    have : C.num * (A.den * B.den) = C.num * A.den * B.den := (Int.mul_assoc C.num A.den B.den).symm
    omega
  have hp : 0 < a + b + k := by
    simp only [Q.lt, Q.zero, Q.add, Int.zero_mul, Int.mul_one] at hplus
    show 0 < A.num * B.den * C.den + B.num * A.den * C.den + C.num * A.den * B.den
    rw [Int.add_mul] at hplus
    have : C.num * (A.den * B.den) = C.num * A.den * B.den := (Int.mul_assoc C.num A.den B.den).symm
    omega
  have hv : 0 < a → -2 * a < b → b < 2 * a → 0 < 4 * a * k - b * b := by
    intro ha hb1 hb2
    have hA : Q.lt Q.zero A := by
      rw [Q.pos_iff_num_pos]
      have hbd : 0 < B.den * C.den := Int.mul_pos hdb hdk
      if hpos : 0 < A.num then exact hpos
      else
        have hnp : A.num * (B.den * C.den) ≤ 0 :=
          Int.mul_nonpos_of_nonpos_of_nonneg (by omega) (Int.le_of_lt hbd)
        have ha_eq : a = A.num * (B.den * C.den) := Int.mul_assoc A.num B.den C.den
        omega
    have hB1 : Q.lt (Q.neg (Q.mul Q.two A)) B := by
      simp only [Q.lt, Q.neg, Q.mul, Q.two, Int.one_mul, Int.neg_mul]
      if hlt : -(2 * A.num * B.den) < B.num * A.den then
        exact hlt
      else
        have hge : B.num * A.den * C.den ≤ -(2 * A.num * B.den) * C.den :=
          Int.mul_le_mul_of_nonneg_right (by omega) (Int.le_of_lt hdk)
        have he1 : -(2 * A.num * B.den) * C.den = -2 * a := by
          rw [Int.neg_mul, Int.neg_mul]; congr 1; simp only [a]; ac_rfl
        have he2 : B.num * A.den * C.den = b := rfl
        omega
    have hB2 : Q.lt B (Q.mul Q.two A) := by
      simp only [Q.lt, Q.mul, Q.two, Int.one_mul]
      if hlt : B.num * A.den < 2 * A.num * B.den then exact hlt
      else
        have hge : (2 * A.num * B.den) * C.den ≤ (B.num * A.den) * C.den :=
          Int.mul_le_mul_of_nonneg_right (by omega) (Int.le_of_lt hdk)
        have he : (2 * A.num * B.den) * C.den = 2 * a := by simp only [a]; ac_rfl
        omega
    have hd_q := hvert hA hB1 hB2
    simp only [Q.lt, Q.zero, Q.sub, Q.mul, Q.four, Q.sq, Int.zero_mul, Int.one_mul, Int.mul_one] at hd_q
    have hscale : 0 < (4 * (A.num * C.num) * (B.den * B.den) - B.num * B.num * (A.den * C.den)) * (A.den * C.den) :=
      Int.mul_pos hd_q (Int.mul_pos hda hdk)
    have hrew : (4 * (A.num * C.num) * (B.den * B.den) - B.num * B.num * (A.den * C.den)) * (A.den * C.den) =
        4 * a * k - b * b := by
      rw [Int.sub_mul]
      have t1 : 4 * (A.num * C.num) * (B.den * B.den) * (A.den * C.den) = 4 * a * k := by
        simp only [a, k]; ac_rfl
      have t2 : B.num * B.num * (A.den * C.den) * (A.den * C.den) = b * b := by
        simp only [b]; ac_rfl
      rw [t1, t2]
    omega
  have hint : 0 < a * (c.num * c.num) + b * (c.num * c.den) + k * (c.den * c.den) :=
    int_quad_pos a b k c.num c.den hdx hlo' hhi' hm hp hv
  have hscaled : 0 < (a * (c.num * c.num) + b * (c.num * c.den) + k * (c.den * c.den)) * c.den :=
    Int.mul_pos hint hdx
  rw [Q.pos_iff_num_pos]
  simp only [quadEval, Q.add, Q.mul, Q.sq]
  have hnum_eq :
      (A.num * (c.num * c.num) * (B.den * c.den) + B.num * c.num * (A.den * (c.den * c.den))) * C.den +
        C.num * (A.den * (c.den * c.den) * (B.den * c.den)) =
      (a * (c.num * c.num) + b * (c.num * c.den) + k * (c.den * c.den)) * c.den := by
    rw [Int.add_mul, Int.add_mul, Int.add_mul]
    simp only [a, b, k]
    have t1 : A.num * (c.num * c.num) * (B.den * c.den) * C.den =
        A.num * B.den * C.den * (c.num * c.num) * c.den := by ac_rfl
    have t2 : B.num * c.num * (A.den * (c.den * c.den)) * C.den =
        B.num * A.den * C.den * (c.num * c.den) * c.den := by ac_rfl
    have t3 : C.num * (A.den * (c.den * c.den) * (B.den * c.den)) =
        C.num * A.den * B.den * (c.den * c.den) * c.den := by ac_rfl
    rw [t1, t2, t3]
  omega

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

/-- A live cascade vector can check the cover coordinates without any witness values. -/
def verifyDyadicTilingFrom (cursor : Q) : List (Nat × Nat) → Bool
  | [] => Q.eqb cursor Q.one
  | (index, depth) :: rest =>
    let denominator := pow2Int depth
    Q.eqb ⟨Int.ofNat index, denominator, pow2Int_pos depth⟩ cursor &&
    verifyDyadicTilingFrom ⟨Int.ofNat (index + 1), denominator, pow2Int_pos depth⟩ rest

def verifyDyadicTiling (coordinates : List (Nat × Nat)) : Bool :=
  !coordinates.isEmpty && verifyDyadicTilingFrom Q.zero coordinates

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

def checkUnitLowerCols (r : Nat) : List Q → Nat → Bool
  | [], _ => true
  | v :: cs, c =>
    let ok :=
      if c > r then Q.eqb v Q.zero
      else if c == r then Q.eqb v Q.one
      else true
    ok && checkUnitLowerCols r cs (c + 1)

def checkUnitLowerRows (n : Nat) : List (List Q) → Nat → Bool
  | [], _ => true
  | row :: rest, r =>
    if row.length != n then
      false
    else
      checkUnitLowerCols r row 0 && checkUnitLowerRows n rest (r + 1)

def checkUnitLower (mat : List (List Q)) (n : Nat) : Bool :=
  if mat.length != n then
    false
  else
    checkUnitLowerRows n mat 0

def getMatEntry (mat : List (List Q)) (r c : Nat) : Q :=
  match mat.get? r with
  | none => Q.zero
  | some row =>
    match row.get? c with
    | none => Q.zero
    | some v => v

def buildColumnPolyGo (mat : List (List Q)) (n col k : Nat) (acc : Poly) : Poly :=
  if k >= n then
    acc
  else
    let coeff := getMatEntry mat k col
    let acc' := polyAdd acc (polyScale coeff (chebyshevT k))
    buildColumnPolyGo mat n col (k + 1) acc'
termination_by n - k

/-- Build column polynomial p_i(c) = Σ_{k=i}^{n-1} L[k][i] T_k(c) in monomial basis. -/
def buildColumnPoly (mat : List (List Q)) (n col : Nat) : Poly :=
  buildColumnPolyGo mat n col col [Q.zero]

def accumulateSosSquaresGo (mat : List (List Q)) (weights : List Q) (n i : Nat) (acc : Poly) : Poly :=
  if i >= n then
    acc
  else
    let w := weights.getD i Q.zero
    let pi := buildColumnPoly mat n i
    let term := polyScale w (polyMul pi pi)
    accumulateSosSquaresGo mat weights n (i + 1) (polyAdd acc term)
termination_by n - i

def accumulateSosSquares (mat : List (List Q)) (weights : List Q) (n : Nat) : Poly :=
  accumulateSosSquaresGo mat weights n 0 [Q.zero]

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

/-! ### 4b. End-to-End Bridge: `verifyRationalSos target cert = true → ∀ c ∈ [-1, 1], target(c) > 0` -/

theorem polyEval_polyAdd : ∀ (p q : Poly) (c : Q),
    Q.eqv (polyEval (polyAdd p q) c) (Q.add (polyEval p c) (polyEval q c))
  | [], q, c => by
    simp only [polyAdd, polyEval]
    exact Q.eqv_symm (Q.zero_add (polyEval q c))
  | a :: ps, [], c => by
    simp only [polyAdd, polyEval]
    exact Q.eqv_symm (Q.add_zero _)
  | a :: ps, b :: qs, c => by
    simp only [polyAdd, polyEval]
    have ih := polyEval_polyAdd ps qs c
    have hmul := Q.eqv_trans (Q.mul_congr (Q.eqv_refl c) ih) (Q.mul_add c (polyEval ps c) (polyEval qs c))
    have h1 := Q.add_congr (Q.eqv_refl (Q.add a b)) hmul
    -- (a + b) + (x + y) = (a + x) + (b + y)
    have hrearr : ∀ (u v x y : Q),
        Q.eqv (Q.add (Q.add u v) (Q.add x y)) (Q.add (Q.add u x) (Q.add v y)) := by
      intro u v x y
      exact Q.eqv_trans (Q.add_assoc u v (Q.add x y))
        (Q.eqv_trans
          (Q.add_congr (Q.eqv_refl u)
            (Q.eqv_trans (Q.eqv_symm (Q.add_assoc v x y))
              (Q.eqv_trans (Q.add_congr (Q.add_comm v x) (Q.eqv_refl y)) (Q.add_assoc x v y))))
          (Q.eqv_symm (Q.add_assoc u x (Q.add v y))))
    exact Q.eqv_trans h1 (hrearr a b (Q.mul c (polyEval ps c)) (Q.mul c (polyEval qs c)))

theorem polyEval_polyScale (s : Q) : ∀ (p : Poly) (c : Q),
    Q.eqv (polyEval (polyScale s p) c) (Q.mul s (polyEval p c))
  | [], c => by
    simp only [polyScale, List.map, polyEval]
    exact Q.eqv_symm (Q.mul_zero s)
  | a :: ps, c => by
    simp only [polyScale, List.map, polyEval]
    have ih := polyEval_polyScale s ps c
    have hmul : Q.eqv (Q.mul c (polyEval (polyScale s ps) c)) (Q.mul s (Q.mul c (polyEval ps c))) :=
      Q.eqv_trans (Q.mul_congr (Q.eqv_refl c) ih)
        (Q.eqv_trans (Q.eqv_symm (Q.mul_assoc c s (polyEval ps c)))
          (Q.eqv_trans (Q.mul_congr (Q.mul_comm c s) (Q.eqv_refl _)) (Q.mul_assoc s c (polyEval ps c))))
    exact Q.eqv_trans (Q.add_congr (Q.eqv_refl (Q.mul s a)) hmul)
      (Q.eqv_symm (Q.mul_add s a (Q.mul c (polyEval ps c))))

theorem polyEval_polyMul : ∀ (p q : Poly) (c : Q),
    Q.eqv (polyEval (polyMul p q) c) (Q.mul (polyEval p c) (polyEval q c))
  | [], q, c => by
    simp only [polyMul, polyEval]
    exact Q.eqv_symm (Q.zero_mul (polyEval q c))
  | a :: ps, q, c => by
    simp only [polyMul]
    have hadd := polyEval_polyAdd (polyScale a q) (Q.zero :: polyMul ps q) c
    have hsc := polyEval_polyScale a q c
    have ih := polyEval_polyMul ps q c
    have htail : Q.eqv (polyEval (Q.zero :: polyMul ps q) c)
        (Q.mul (Q.mul c (polyEval ps c)) (polyEval q c)) := by
      simp only [polyEval]
      exact Q.eqv_trans (Q.zero_add _)
        (Q.eqv_trans (Q.mul_congr (Q.eqv_refl c) ih)
          (Q.eqv_symm (Q.mul_assoc c (polyEval ps c) (polyEval q c))))
    have hsum := Q.eqv_trans hadd (Q.add_congr hsc htail)
    have hrhs := Q.add_mul a (Q.mul c (polyEval ps c)) (polyEval q c)
    simp only [polyEval]
    exact Q.eqv_trans hsum (Q.eqv_symm hrhs)

theorem polyEval_append_zero (z c : Q) (hz : Q.eqv z Q.zero) :
    ∀ (p : Poly), Q.eqv (polyEval (p ++ [z]) c) (polyEval p c)
  | [] => by
    simp only [List.nil_append, polyEval]
    exact Q.eqv_trans (Q.add_congr hz (Q.mul_zero c)) (Q.zero_add Q.zero)
  | a :: ps => by
    simp only [List.cons_append, polyEval]
    exact Q.add_congr (Q.eqv_refl a) (Q.mul_congr (Q.eqv_refl c) (polyEval_append_zero z c hz ps))

theorem polyEval_polyTrimRev (c : Q) :
    ∀ (p : Poly), Q.eqv (polyEval (polyTrimRev p).reverse c) (polyEval p.reverse c)
  | [] => by
    simp only [polyTrimRev, List.reverse_nil, List.reverse_cons, List.nil_append, polyEval]
    exact Q.eqv_trans (Q.add_congr (Q.eqv_refl Q.zero) (Q.mul_zero c)) (Q.zero_add Q.zero)
  | a :: rest => by
    simp only [polyTrimRev]
    by_cases hcond : (Q.eqb a Q.zero && !rest.isEmpty) = true
    · rw [if_pos hcond]
      simp only [Bool.and_eq_true] at hcond
      have ha0 : Q.eqv a Q.zero := (Q.eqb_true_iff _ _).mp hcond.1
      have ih := polyEval_polyTrimRev c rest
      rw [List.reverse_cons]
      exact Q.eqv_trans ih (Q.eqv_symm (polyEval_append_zero a c ha0 rest.reverse))
    · have hfalse : (Q.eqb a Q.zero && !rest.isEmpty) = false := by
        cases h : (Q.eqb a Q.zero && !rest.isEmpty) with
        | true => exact absurd h hcond
        | false => rfl
      rw [if_neg (by simp [hfalse])]
      exact Q.eqv_refl _

theorem polyEval_polyTrim (p : Poly) (c : Q) : Q.eqv (polyEval (polyTrim p) c) (polyEval p c) := by
  unfold polyTrim
  have h := polyEval_polyTrimRev c p.reverse
  rw [List.reverse_reverse] at h
  exact h

theorem polyEval_of_zip_eqb (c : Q) :
    ∀ (p q : Poly), p.length = q.length →
      ((p.zip q).all (fun (a, b) => Q.eqb a b) = true) →
      Q.eqv (polyEval p c) (polyEval q c)
  | [], [], _, _ => Q.eqv_refl Q.zero
  | _ :: _, [], hlen, _ => by simp at hlen
  | [], _ :: _, hlen, _ => by simp at hlen
  | a :: ps, b :: qs, hlen, hall => by
    simp only [List.zip_cons_cons, List.all_cons, Bool.and_eq_true] at hall
    simp only [polyEval]
    have hab : Q.eqv a b := (Q.eqb_true_iff a b).mp hall.1
    have ih := polyEval_of_zip_eqb c ps qs (by simp at hlen; exact hlen) hall.2
    exact Q.add_congr hab (Q.mul_congr (Q.eqv_refl c) ih)

theorem polyEval_of_polyEq (p q : Poly) (c : Q) (h : polyEq p q = true) :
    Q.eqv (polyEval p c) (polyEval q c) := by
  unfold polyEq at h
  simp only [Bool.and_eq_true, beq_iff_eq] at h
  have htrim := polyEval_of_zip_eqb c (polyTrim p) (polyTrim q) h.1 h.2
  exact Q.eqv_trans (Q.eqv_symm (polyEval_polyTrim p c))
    (Q.eqv_trans htrim (polyEval_polyTrim q c))

theorem polyEval_oneMinusC2 (c : Q) :
    Q.eqv (polyEval [Q.one, Q.zero, Q.neg Q.one] c) (Q.sub Q.one (Q.sq c)) := by
  unfold Q.eqv
  simp only [polyEval, Q.add, Q.mul, Q.sub, Q.sq, Q.neg, Q.one, Q.zero,
             Int.zero_mul, Int.mul_zero, Int.one_mul, Int.mul_one,
             Int.add_zero, Int.zero_add, Int.neg_mul, Int.mul_neg,
             Int.add_mul, Int.sub_mul]
  have t1 : c.den * (c.den * c.den) * (c.den * c.den) = c.den * c.den * (c.den * (c.den * c.den)) := by ac_rfl
  have t2 : c.num * (c.num * c.den) * (c.den * c.den) = c.num * c.num * (c.den * (c.den * c.den)) := by ac_rfl
  omega

theorem checkUnitLowerCols_diag (r : Nat) :
    ∀ (row : List Q) (c : Nat),
      checkUnitLowerCols r row c = true →
      c ≤ r →
      r - c < row.length →
      ∃ v, row.get? (r - c) = some v ∧ Q.eqv v Q.one
  | [], _, _, _, hlt => by simp at hlt
  | v :: cs, c, hok, hle, hlt => by
    simp only [checkUnitLowerCols, Bool.and_eq_true] at hok
    by_cases heq : c = r
    · subst heq
      have hsub : c - c = 0 := Nat.sub_self c
      rw [hsub]
      refine ⟨v, rfl, ?_⟩
      have hgt : ¬ (c > c) := Nat.lt_irrefl c
      have hcond := hok.1
      rw [if_neg hgt, if_pos (by simp)] at hcond
      exact (Q.eqb_true_iff v Q.one).mp hcond
    · have hlt_cr : c < r := Nat.lt_of_le_of_ne hle heq
      have hsub_pos : r - c = (r - (c + 1)) + 1 := by omega
      rw [hsub_pos]
      have hlt' : r - (c + 1) < cs.length := by simp at hlt; omega
      exact checkUnitLowerCols_diag r cs (c + 1) hok.2 (by omega) hlt'

theorem checkUnitLowerRows_diag (n : Nat) :
    ∀ (rows : List (List Q)) (r k : Nat),
      checkUnitLowerRows n rows r = true →
      r ≤ k →
      k - r < rows.length →
      k < n →
      ∃ row, rows.get? (k - r) = some row ∧ ∃ v, row.get? k = some v ∧ Q.eqv v Q.one
  | [], _, _, _, _, hlt, _ => by simp at hlt
  | row :: rest, r, k, hok, hle, hlt, hkn => by
    simp only [checkUnitLowerRows] at hok
    by_cases hlen : (row.length != n) = true
    · rw [if_pos hlen] at hok; cases hok
    · have hlen_eq : row.length = n := by
        cases h : (row.length == n) with
        | true => exact beq_iff_eq.mp h
        | false =>
          have : (row.length != n) = true := by simp [bne, h]
          exact absurd this hlen
      rw [if_neg hlen] at hok
      simp only [Bool.and_eq_true] at hok
      by_cases heq : r = k
      · subst heq
        have hsub : r - r = 0 := Nat.sub_self r
        rw [hsub]
        have hdiag := checkUnitLowerCols_diag r row 0 hok.1 (Nat.zero_le r) (by omega)
        simp only [Nat.sub_zero] at hdiag
        exact ⟨row, rfl, hdiag⟩
      · have hsub_pos : k - r = (k - (r + 1)) + 1 := by omega
        rw [hsub_pos]
        have hlt' : k - (r + 1) < rest.length := by simp at hlt; omega
        exact checkUnitLowerRows_diag n rest (r + 1) k hok.2 (by omega) hlt' hkn

theorem checkUnitLower_diag_one (mat : List (List Q)) (n k : Nat)
    (h : checkUnitLower mat n = true) (hk : k < n) :
    Q.eqv (getMatEntry mat k k) Q.one := by
  unfold checkUnitLower at h
  by_cases hlen : (mat.length != n) = true
  · rw [if_pos hlen] at h; cases h
  · have hlen_eq : mat.length = n := by
      cases he : (mat.length == n) with
      | true => exact beq_iff_eq.mp he
      | false =>
        have : (mat.length != n) = true := by simp [bne, he]
        exact absurd this hlen
    rw [if_neg hlen] at h
    have ⟨row, hrow, v, hv, hv1⟩ :=
      checkUnitLowerRows_diag n mat 0 k h (Nat.zero_le k) (by omega) hk
    simp only [Nat.sub_zero] at hrow
    unfold getMatEntry
    rw [hrow]
    simp only []
    rw [hv]
    exact hv1

theorem exists_max_nonzero_cheb (c : Q) :
    ∀ (n : Nat), 0 < n →
      ∃ k, k < n ∧ ¬ Q.eqv (polyEval (chebyshevT k) c) Q.zero ∧
        ∀ j, k < j → j < n → Q.eqv (polyEval (chebyshevT j) c) Q.zero
  | 0, h0 => by omega
  | 1, _ => by
    refine ⟨0, by omega, ?_, fun j hj1 hj2 => by omega⟩
    intro h0
    simp only [chebyshevT, polyEval, Q.eqv, Q.add, Q.mul, Q.one, Q.zero] at h0
    have hcd := c.den_pos
    omega
  | n + 2, _ => by
    by_cases htop : Q.eqv (polyEval (chebyshevT (n + 1)) c) Q.zero
    · have ⟨k, hk, hknz, hmax⟩ := exists_max_nonzero_cheb c (n + 1) (by omega)
      refine ⟨k, by omega, hknz, ?_⟩
      intro j hkj hjn
      by_cases hjeq : j = n + 1
      · subst hjeq; exact htop
      · exact hmax j hkj (by omega)
    · exact ⟨n + 1, by omega, htop, fun j hj1 hj2 => by omega⟩

theorem buildColumnPolyGo_eval_of_zero_tail (mat : List (List Q)) (n col : Nat) (c : Q)
    (hzero : ∀ j, col < j → j < n → Q.eqv (polyEval (chebyshevT j) c) Q.zero) :
    ∀ (k : Nat) (acc : Poly), col < k →
      Q.eqv (polyEval (buildColumnPolyGo mat n col k acc) c) (polyEval acc c) := by
  intro k
  generalize hm : n - k = m
  induction m generalizing k with
  | zero =>
    intro acc _
    unfold buildColumnPolyGo
    rw [if_pos (by omega)]
    exact Q.eqv_refl _
  | succ m ih =>
    intro acc hlt
    unfold buildColumnPolyGo
    have hkn : ¬ (k ≥ n) := by omega
    rw [if_neg hkn]
    have hstep := ih (k + 1) (by omega) (polyAdd acc (polyScale (getMatEntry mat k col) (chebyshevT k))) (by omega)
    have htk : Q.eqv (polyEval (chebyshevT k) c) Q.zero := hzero k hlt (by omega)
    have hsc : Q.eqv (polyEval (polyScale (getMatEntry mat k col) (chebyshevT k)) c) Q.zero :=
      Q.eqv_trans (polyEval_polyScale _ _ c)
        (Q.eqv_trans (Q.mul_congr (Q.eqv_refl _) htk) (Q.mul_zero _))
    have hadd : Q.eqv (polyEval (polyAdd acc (polyScale (getMatEntry mat k col) (chebyshevT k))) c) (polyEval acc c) :=
      Q.eqv_trans (polyEval_polyAdd _ _ c)
        (Q.eqv_trans (Q.add_congr (Q.eqv_refl _) hsc) (Q.add_zero _))
    exact Q.eqv_trans hstep hadd

theorem buildColumnPoly_eval_at_max_nonzero (mat : List (List Q)) (n k : Nat) (c : Q)
    (hk : k < n)
    (hdiag : Q.eqv (getMatEntry mat k k) Q.one)
    (hzero : ∀ j, k < j → j < n → Q.eqv (polyEval (chebyshevT j) c) Q.zero) :
    Q.eqv (polyEval (buildColumnPoly mat n k) c) (polyEval (chebyshevT k) c) := by
  unfold buildColumnPoly
  unfold buildColumnPolyGo
  have hkn : ¬ (k ≥ n) := by omega
  rw [if_neg hkn]
  have htail := buildColumnPolyGo_eval_of_zero_tail mat n k c hzero (k + 1)
    (polyAdd [Q.zero] (polyScale (getMatEntry mat k k) (chebyshevT k))) (by omega)
  have h0 : Q.eqv (polyEval [Q.zero] c) Q.zero := by
    simp only [polyEval]; exact Q.eqv_trans (Q.add_congr (Q.eqv_refl Q.zero) (Q.mul_zero c)) (Q.zero_add Q.zero)
  have hsc : Q.eqv (polyEval (polyScale (getMatEntry mat k k) (chebyshevT k)) c) (polyEval (chebyshevT k) c) :=
    Q.eqv_trans (polyEval_polyScale _ _ c)
      (Q.eqv_trans (Q.mul_congr hdiag (Q.eqv_refl _)) (Q.one_mul _))
  have hadd : Q.eqv (polyEval (polyAdd [Q.zero] (polyScale (getMatEntry mat k k) (chebyshevT k))) c)
      (polyEval (chebyshevT k) c) :=
    Q.eqv_trans (polyEval_polyAdd _ _ c)
      (Q.eqv_trans (Q.add_congr h0 hsc) (Q.zero_add _))
  exact Q.eqv_trans htail hadd

/-- Tail-slice column polynomials starting at index `i` up to `n - 1`. -/
def colPolysFrom (mat : List (List Q)) (n i : Nat) : List Poly :=
  if i >= n then [] else buildColumnPoly mat n i :: colPolysFrom mat n (i + 1)
termination_by n - i

theorem colPolysFrom_length (mat : List (List Q)) (n : Nat) :
    ∀ (i : Nat), (colPolysFrom mat n i).length = n - i := by
  intro i
  generalize hm : n - i = m
  induction m generalizing i with
  | zero =>
    unfold colPolysFrom; rw [if_pos (by omega)]; rfl
  | succ m ih =>
    unfold colPolysFrom; rw [if_neg (by omega)]
    simp only [List.length_cons]
    rw [ih (i + 1) (by omega)]

theorem mem_colPolysFrom (mat : List (List Q)) (n k : Nat) (hk : k < n) :
    ∀ (i : Nat), i ≤ k → buildColumnPoly mat n k ∈ colPolysFrom mat n i := by
  intro i
  generalize hm : n - i = m
  induction m generalizing i with
  | zero => intro hle; omega
  | succ m ih =>
    intro hle
    unfold colPolysFrom
    rw [if_neg (by omega)]
    by_cases heq : i = k
    · subst heq; exact List.Mem.head _
    · exact List.Mem.tail _ (ih (i + 1) (by omega) (by omega))

theorem list_drop_cons_of_lt {α : Type} (xs : List α) (i : Nat) (d : α) (hi : i < xs.length) :
    xs.drop i = xs.getD i d :: xs.drop (i + 1) := by
  induction xs generalizing i with
  | nil => simp at hi
  | cons x rest ih =>
    cases i with
    | zero => rfl
    | succ j =>
      simp only [List.drop_succ_cons, List.getD, List.get?_cons_succ]
      exact ih j (by simp at hi; omega)

theorem polyEval_accumulateSosSquaresGo (mat : List (List Q)) (weights : List Q) (n : Nat) (c : Q)
    (hlen : weights.length = n) :
    ∀ (i : Nat) (acc : Poly),
      Q.eqv (polyEval (accumulateSosSquaresGo mat weights n i acc) c)
        (Q.add (polyEval acc c) (sosEval (weights.drop i) (colPolysFrom mat n i) c)) := by
  intro i
  generalize hm : n - i = m
  induction m generalizing i with
  | zero =>
    intro acc
    unfold accumulateSosSquaresGo colPolysFrom
    rw [if_pos (by omega), if_pos (by omega)]
    cases weights.drop i <;> exact Q.eqv_symm (Q.add_zero _)
  | succ m ih =>
    intro acc
    unfold accumulateSosSquaresGo colPolysFrom
    rw [if_neg (by omega), if_neg (by omega)]
    have hdrop : weights.drop i = weights.getD i Q.zero :: weights.drop (i + 1) :=
      list_drop_cons_of_lt weights i Q.zero (by omega)
    rw [hdrop]
    simp only [sosEval]
    let term := polyScale (weights.getD i Q.zero) (polyMul (buildColumnPoly mat n i) (buildColumnPoly mat n i))
    have hstep := ih (i + 1) (by omega) (polyAdd acc term)
    have hterm : Q.eqv (polyEval term c)
        (Q.mul (weights.getD i Q.zero) (Q.sq (polyEval (buildColumnPoly mat n i) c))) :=
      Q.eqv_trans (polyEval_polyScale _ _ c)
        (Q.mul_congr (Q.eqv_refl _) (polyEval_polyMul _ _ c))
    have hacc : Q.eqv (polyEval (polyAdd acc term) c)
        (Q.add (polyEval acc c) (Q.mul (weights.getD i Q.zero) (Q.sq (polyEval (buildColumnPoly mat n i) c)))) :=
      Q.eqv_trans (polyEval_polyAdd acc term c) (Q.add_congr (Q.eqv_refl _) hterm)
    exact Q.eqv_trans hstep
      (Q.eqv_trans (Q.add_congr hacc (Q.eqv_refl _)) (Q.add_assoc _ _ _))

theorem polyEval_accumulateSosSquares (mat : List (List Q)) (weights : List Q) (n : Nat) (c : Q)
    (hlen : weights.length = n) :
    Q.eqv (polyEval (accumulateSosSquares mat weights n) c)
      (sosEval weights (colPolysFrom mat n 0) c) := by
  unfold accumulateSosSquares
  have h := polyEval_accumulateSosSquaresGo mat weights n c hlen 0 [Q.zero]
  simp only [List.drop_zero] at h
  have h0 : Q.eqv (polyEval [Q.zero] c) Q.zero := by
    simp only [polyEval]; exact Q.eqv_trans (Q.add_congr (Q.eqv_refl Q.zero) (Q.mul_zero c)) (Q.zero_add Q.zero)
  exact Q.eqv_trans h (Q.eqv_trans (Q.add_congr h0 (Q.eqv_refl _)) (Q.zero_add _))

/-- End-to-End Machine-Checked Rational SOS Soundness Theorem:
    Whenever the executable consumer `verifyRationalSos target cert` returns `true`,
    the target polynomial `target` is STRICTLY positive at EVERY rational `c ∈ [-1, 1]`. -/
theorem verifyRationalSos_sound (target : Poly) (cert : RationalSosCert) (c : Q)
    (hver : verifyRationalSos target cert = true)
    (hlo : Q.le (Q.neg Q.one) c)
    (hhi : Q.le c Q.one) :
    Q.lt Q.zero (polyEval target c) := by
  unfold verifyRationalSos at hver
  dsimp only at hver
  split at hver
  · cases hver
  split at hver
  · cases hver
  split at hver
  · cases hver
  · rename_i h_ul
    split at hver
    · cases hver
    · rename_i h_len
      split at hver
      · cases hver
      · rename_i h_signs
        -- Extract checkUnitLower, lengths, and sign conditions from negated guard branches
        have hL0 : checkUnitLower cert.L0 (cert.halfDegree + 1) = true := by
          cases h : checkUnitLower cert.L0 (cert.halfDegree + 1) with
          | true => rfl
          | false => exfalso; exact h_ul (by simp [h])
        have hD0_len : cert.D0.length = cert.halfDegree + 1 := by
          cases h : (cert.D0.length == cert.halfDegree + 1) with
          | true => exact beq_iff_eq.mp h
          | false => exfalso; exact h_len (by simp [bne, h])
        have hD1_len : cert.D1.length = cert.halfDegree := by
          cases h : (cert.D1.length == cert.halfDegree) with
          | true => exact beq_iff_eq.mp h
          | false => exfalso; exact h_len (by simp [bne, h])
        have hD0_all : cert.D0.all Q.isPos = true := by
          cases h : cert.D0.all Q.isPos with
          | true => rfl
          | false => exfalso; exact h_signs (by simp [h])
        have hD1_all : cert.D1.all Q.isNonneg = true := by
          cases h : cert.D1.all Q.isNonneg with
          | true => rfl
          | false => exfalso; exact h_signs (by simp [h])
        have hD0_pos : ∀ w ∈ cert.D0, Q.lt Q.zero w := fun w hw =>
          (Q.isPos_true_iff w).mp (List.all_eq_true.mp hD0_all w hw)
        have hD1_nn : ∀ v ∈ cert.D1, Q.le Q.zero v := fun v hv =>
          (Q.isNonneg_true_iff v).mp (List.all_eq_true.mp hD1_all v hv)
        -- Construct non-vanishing basis polynomial from maximal nonzero Chebyshev index
        have ⟨k, hk, hknz, hmax⟩ := exists_max_nonzero_cheb c (cert.halfDegree + 1) (Nat.succ_pos _)
        have hdiag := checkUnitLower_diag_one cert.L0 (cert.halfDegree + 1) k hL0 hk
        have hcol_eq := buildColumnPoly_eval_at_max_nonzero cert.L0 (cert.halfDegree + 1) k c hk hdiag hmax
        have hnonvanish : ∃ p ∈ colPolysFrom cert.L0 (cert.halfDegree + 1) 0, ¬ Q.eqv (polyEval p c) Q.zero :=
          ⟨buildColumnPoly cert.L0 (cert.halfDegree + 1) k,
           mem_colPolysFrom cert.L0 (cert.halfDegree + 1) k hk 0 (Nat.zero_le k),
           Q.ne_zero_of_eqv hcol_eq hknz⟩
        have hlen0 : cert.D0.length = (colPolysFrom cert.L0 (cert.halfDegree + 1) 0).length := by
          rw [hD0_len, colPolysFrom_length, Nat.sub_zero]
        have hsos_pos := rational_sos_sound cert.D0 (colPolysFrom cert.L0 (cert.halfDegree + 1) 0)
          cert.D1 (colPolysFrom cert.L1 cert.halfDegree 0) c hlo hhi hlen0 hD0_pos hD1_nn hnonvanish
        -- Relate polyEval of `total` to the strictly positive SOS evaluation
        let s0 := accumulateSosSquares cert.L0 cert.D0 (cert.halfDegree + 1)
        let s1 := accumulateSosSquares cert.L1 cert.D1 cert.halfDegree
        let oneMinusC2 : Poly := [Q.one, Q.zero, Q.neg Q.one]
        let total := polyTrim (polyAdd s0 (polyMul oneMinusC2 s1))
        have htotal_eqv : Q.eqv (polyEval total c)
            (Q.add (sosEval cert.D0 (colPolysFrom cert.L0 (cert.halfDegree + 1) 0) c)
              (Q.mul (Q.sub Q.one (Q.sq c)) (sosEval cert.D1 (colPolysFrom cert.L1 cert.halfDegree 0) c))) := by
          have hs0 := polyEval_accumulateSosSquares cert.L0 cert.D0 (cert.halfDegree + 1) c hD0_len
          have hs1 := polyEval_accumulateSosSquares cert.L1 cert.D1 cert.halfDegree c hD1_len
          have hmul := Q.eqv_trans (polyEval_polyMul oneMinusC2 s1 c)
            (Q.mul_congr (polyEval_oneMinusC2 c) hs1)
          exact Q.eqv_trans (polyEval_polyTrim _ c)
            (Q.eqv_trans (polyEval_polyAdd s0 (polyMul oneMinusC2 s1) c) (Q.add_congr hs0 hmul))
        have htotal_pos : Q.lt Q.zero (polyEval total c) := Q.pos_of_eqv_pos htotal_eqv hsos_pos
        -- Unpack the final scale-equality check in `verifyRationalSos`
        split at hver
        · cases hver
        · split at hver
          · rename_i leadSos leadTgt _ _
            split at hver
            · cases hver
            · rename_i hnz_leads
              simp only [Bool.and_eq_true] at hver
              have hprod_pos : Q.lt Q.zero (Q.mul leadSos leadTgt) :=
                (Q.isPos_true_iff _).mp hver.1
              have hpeq := polyEval_of_polyEq (polyScale leadTgt total)
                (polyScale leadSos (polyTrim target)) c hver.2
              -- leadTgt * total(c) == leadSos * target(c)
              have hscaled_eq : Q.eqv (Q.mul leadTgt (polyEval total c)) (Q.mul leadSos (polyEval target c)) :=
                Q.eqv_trans (Q.eqv_symm (polyEval_polyScale leadTgt total c))
                  (Q.eqv_trans hpeq
                    (Q.eqv_trans (polyEval_polyScale leadSos (polyTrim target) c)
                      (Q.mul_congr (Q.eqv_refl leadSos) (polyEval_polyTrim target c))))
              -- Multiply both sides by leadSos: (leadSos * leadTgt) * total(c) == leadSos^2 * target(c)
              have hboth : Q.eqv (Q.mul (Q.sq leadSos) (polyEval target c))
                  (Q.mul (Q.mul leadSos leadTgt) (polyEval total c)) := by
                have h1 := Q.mul_congr (Q.eqv_refl leadSos) (Q.eqv_symm hscaled_eq)
                have hl : Q.eqv (Q.mul (Q.sq leadSos) (polyEval target c))
                    (Q.mul leadSos (Q.mul leadSos (polyEval target c))) :=
                  Q.mul_assoc leadSos leadSos (polyEval target c)
                have hr : Q.eqv (Q.mul leadSos (Q.mul leadTgt (polyEval total c)))
                    (Q.mul (Q.mul leadSos leadTgt) (polyEval total c)) :=
                  Q.eqv_symm (Q.mul_assoc leadSos leadTgt (polyEval total c))
                exact Q.eqv_trans hl (Q.eqv_trans h1 hr)
              have hlead_ne : ¬ Q.eqv leadSos Q.zero := by
                intro h0
                have heqb : Q.eqb leadSos Q.zero = true := (Q.eqb_true_iff _ _).mpr h0
                exact hnz_leads (by simp [heqb])
              have hsq_pos : Q.lt Q.zero (Q.sq leadSos) := Q.sq_pos_of_ne_zero leadSos hlead_ne
              have hrhs_pos : Q.lt Q.zero (Q.mul (Q.mul leadSos leadTgt) (polyEval total c)) :=
                Q.mul_pos_pos hprod_pos htotal_pos
              have hlhs_pos : Q.lt Q.zero (Q.mul (Q.sq leadSos) (polyEval target c)) :=
                Q.pos_of_eqv_pos hboth hrhs_pos
              exact Q.pos_of_mul_pos_left hsq_pos hlhs_pos
          · cases hver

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
