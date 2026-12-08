# Chebyshev `LDL*` Rational Sum-of-Squares positivity certificates

Status: design specification for zero-dependency algebraic positivity
certificates (`dexted-dsp/rational-sos/v1`) compressing high-order univariate
frequency-gap proofs on $[-1, 1]$ into a single exact rational identity.

## 1. Markov–Lukács theorem in Chebyshev basis

For an $M$-section strictly Schur-stable SOS cascade ($1 \le M \le 16$,
expanded degree $2d \le 32$) and strict gain cap $\gamma > 0$, whole-band gain
certification $\sup_{\omega \in [0, \pi]} |H(e^{j\omega})| < \gamma$ is
equivalent to strict positivity of the exact integer gap polynomial

$$Q(c) = \gamma_{\text{num}}^2 \prod_{j=1}^M D_j(c) - \gamma_{\text{den}}^2 \prod_{j=1}^M N_j(c) > 0
\quad \forall c \in [-1, 1].$$

Express $Q(c)$ in the Chebyshev basis $T_0(c), T_1(c), \dots, T_{2d}(c)$, where
$T_0(c) = 1$, $T_1(c) = c$, and $T_{k+1}(c) = 2 c T_k(c) - T_{k-1}(c)$ satisfy
the exact multiplication rule

$$T_a(c) T_b(c) = \frac{1}{2}\bigl(T_{a+b}(c) + T_{|a-b|}(c)\bigr).$$

Let $v(c) = [T_0(c), \dots, T_d(c)]^\top$ and
$u(c) = [T_0(c), \dots, T_{d-1}(c)]^\top$. By the Markov–Lukács theorem, if
there exist rational unit-lower-triangular matrices
$L_0 \in \mathbb{Q}^{(d+1)\times(d+1)}$, $L_1 \in \mathbb{Q}^{d \times d}$ and
rational diagonal vectors $D_0 \in \mathbb{Q}_{>0}^{d+1}$ (strictly positive),
$D_1 \in \mathbb{Q}_{\ge 0}^d$ (nonnegative) such that

$$Q(c) \equiv v(c)^\top (L_0 \operatorname{diag}(D_0) L_0^\top)\, v(c)
+ (1 - c^2)\, u(c)^\top (L_1 \operatorname{diag}(D_1) L_1^\top)\, u(c)$$

identically as polynomials in $\mathbb{Q}[c]$, then for every $c \in [-1, 1]$:
- Write $y(c) = L_0^\top v(c)$. Since $L_0$ is unit-lower-triangular,
  $L_0^\top$ is unit-upper-triangular with last entry $y_d(c) = T_d(c)$ and
  first entry $y_0(c) = T_0(c) + \dots$; more directly, $y(c) = L_0^\top v(c) = 0$
  implies $v(c) = 0$ because $\det(L_0^\top) = 1 \neq 0$, which is impossible
  because $v_0(c) = T_0(c) = 1 \neq 0$!
- Therefore, $y(c) \neq 0$ for every $c \in \mathbb{R}$, and since every
  $D_{0,i} > 0$,
  $$v(c)^\top L_0 \operatorname{diag}(D_0) L_0^\top v(c) = \sum_{i=0}^{d} D_{0,i} y_i(c)^2 > 0.$$
- Meanwhile $1 - c^2 \ge 0$ on $[-1, 1]$ and $D_{1,j} \ge 0$, so the second term
  is $\ge 0$ on $[-1, 1]$.
- Consequently **$Q(c) > 0$ strictly for all $c \in [-1, 1]$**!

Equivalently, setting $p_i(c) = (L_0^\top v(c))_i$ and
$q_j(c) = (L_1^\top u(c))_j$, the identity is an exact Rational Sum-of-Squares
representation with strictly positive weights $D_{0,i} > 0$ and nonnegative
weights $D_{1,j} \ge 0$ requiring **zero square roots** in either Producer or
Consumer.

## 2. Zero-dependency producer construction

To preserve Dexted DSP's zero-dependency architecture without requiring an
external SDP solver:
1. Convert the exact primitive integer polynomial $Q(c)$ from monomial basis to
   exact rational Chebyshev coefficients $q_{\text{cheb}}[0 \dots 2d]$.
2. Compute a strictly positive lower margin $\varepsilon > 0$ and factor the
   perturbed polynomial $Q(c) - \varepsilon \sum_{k=0}^d T_k(c)^2$ using a
   zero-dependency Aberth–Ehrlich complex root finder.
3. Map every complex conjugate root pair $(\alpha \pm i\beta)$ to
   $(c - \alpha)^2 + \beta^2$, every real root $r > 1$ to
   $(r - 1) + \frac{1}{2}(1 - c)^2 + \frac{1}{2}(1 - c^2)$, and every real root
   $r < -1$ to $(-r - 1) + \frac{1}{2}(1 + c)^2 + \frac{1}{2}(1 - c^2)$,
   multiplying factors via the closed Markov–Lukács product rule
   $(A_1 + (1-c^2)B_1)(A_2 + (1-c^2)B_2) = (A_1 A_2 + (1-c^2)^2 B_1 B_2) + (1-c^2)(A_1 B_2 + A_2 B_1)$
   to build positive-definite floating-point Gram matrices $\tilde{G}_0, \tilde{G}_1$
   (adding $\varepsilon I_{d+1}$ to $\tilde{G}_0$).
4. Quantize $\tilde{G}_0, \tilde{G}_1$ to exact dyadic rationals $\widehat{G}_0, \widehat{G}_1$
   and compute the exact rational residual $R(c) = Q(c) - \text{poly}(\widehat{G}_0, \widehat{G}_1)$
   in Chebyshev basis.
5. Project the residual $R(c)$ **exactly** onto the symmetric matrix $\widehat{G}_0$
   from top degree $k = 2d$ down to $k = 0$ using $T_a T_b = \frac{1}{2}(T_{a+b} + T_{|a-b|})$
   (Peyrl–Parrilo affine projection), producing exact rational symmetric
   $G_0, G_1$ satisfying $\text{poly}(G_0, G_1) \equiv Q(c)$ identically.
6. Run exact rational `LDL*` factorization $G_0 = L_0 D_0 L_0^\top$ and
   $G_1 = L_1 D_1 L_1^\top$. If every $D_{0,i} > 0$ and $D_{1,j} \ge 0$ within
   the rational bit budget, emit the compact `dexted-dsp/rational-sos/v1`
   certificate; otherwise fail closed with `unknown` (never approve!).

## 3. Independent consumer contract (`verify_rational_sos.py`)

The independent consumer shares zero polynomial-conversion, root-finding,
Gram-projection, or `LDL*` factorization code with the producer:
1. Validates schema, strict flags, precision, signed-zero-preserving
   `sections_hex`, `max_gain_hex`, SHA-256 `input_digest`, and strict Schur
   denominator stability of every section in `Fraction`.
2. Reconstructs the target gap polynomial $Q(c)$ directly in monomial basis
   over `Fraction`.
3. Parses exact rational entries of $L_0, D_0, L_1, D_1$ under strict bit and
   dimension caps, checks unit-lower-triangular structure of $L_0, L_1$,
   checks $D_{0,i} > 0$ strictly for all $i = 0, \dots, d$, and checks
   $D_{1,j} \ge 0$ for all $j = 0, \dots, d - 1$.
4. Evaluates each row polynomial $p_i(c) = \sum_{k=i}^d (L_0)_{k,i} T_k(c)$ and
   $q_j(c) = \sum_{k=j}^{d-1} (L_1)_{k,j} T_k(c)$ directly in monomial basis,
   accumulates $\sum_i D_{0,i} p_i(c)^2 + (1 - c^2) \sum_j D_{1,j} q_j(c)^2$,
   and confirms exact monomial polynomial equality with a positive rational
   multiple of $Q(c)$.
