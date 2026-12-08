# Feedback Delay Network (FDN) and time-varying TPT-SVF stability proofs

Status: design specification for exact zero-dependency Python producers and
independent rational consumers for `dexted-dsp/fdn/v1` and
`dexted-dsp/tv-svf/v1`. Every positive certificate requires strict inequalities
and passes an independently implemented serialized-proof verifier before
reporting `verified = True`.

## 1. Feedback Delay Network stability (`dexted-dsp/fdn/v1`)

### 1.1 System model

Consider an $N$-channel discrete-time Feedback Delay Network ($1 \le N \le 16$)
with real feedback/mixing matrix $U \in \mathbb{R}^{N \times N}$ (exact binary64
represented entries), diagonal per-channel absorption transfer matrix

$$\Gamma(z) = \operatorname{diag}\bigl(g_1(z), \dots, g_N(z)\bigr),$$

where each $g_i(z)$ is a serial cascade of $1 \le M_i \le 16$ normalized real
second-order sections, and diagonal delay matrix
$D(z) = \operatorname{diag}(z^{-m_1}, \dots, z^{-m_N})$ with integer delay
lengths $m_i \ge 1$. The loop transfer matrix is

$$L(z) = D(z) U \Gamma(z), \qquad H_{\text{FDN}}(z) = C \bigl(I_N - L(z)\bigr)^{-1} B + D_0.$$

### 1.2 Exact rational `LDL*` Euclidean operator-norm upper bound

For any real matrix $U \in \mathbb{Q}^{N \times N}$ and positive rational bound
$\gamma_U \in \mathbb{Q}_{>0}$, the spectral norm satisfies
$\|U\|_2 \le \gamma_U$ if and only if the symmetric matrix

$$M(\gamma_U) := \gamma_U^2 I_N - U^\top U$$

is positive semidefinite ($M(\gamma_U) \succeq 0$).

**Certificate witness:** An exact unit-lower-triangular matrix
$L \in \mathbb{Q}^{N \times N}$ ($L_{ii} = 1$, $L_{ij} = 0$ for $j > i$) and
nonnegative rational diagonal vector $D = (d_1, \dots, d_N) \in \mathbb{Q}_{\ge 0}^N$
satisfying the exact matrix identity

$$L \operatorname{diag}(D) L^\top = \gamma_U^2 I_N - U^\top U.$$

For exact orthogonal/unitary matrices (such as normalized Hadamard or
Householder reflectors), $\gamma_U = 1$ yields $M(1) = 0$ with $L = I_N$ and
$D = (0, \dots, 0)$. For general or learned mixing matrices, the producer
computes a tight rational $\gamma_U > \|U\|_2$ and exact $L, D$ with $d_i \ge 0$;
the consumer verifies $L_{ii} = 1$, upper-triangle zeros, $d_i \ge 0$, and
entry-by-entry rational equality $L \operatorname{diag}(D) L^\top = \gamma_U^2 I_N - U^\top U$
in $O(N^3)$ operations without calling any producer norm search.

### 1.3 Delay-independent Small-Gain BIBO stability theorem

On the unit circle $|z| = 1$, $D(e^{j\omega})$ is unitary ($\|D(e^{j\omega})\|_2 = 1$)
for **all** positive integer delay lengths $(m_1, \dots, m_N)$. Suppose:
1. Every biquad section of every absorption channel $g_i(z)$ satisfies strict
   Jury/Schur denominator stability.
2. Each absorption channel $g_i(z)$ passes independent whole-band exact
   certification $\sup_{\omega \in [0, \pi]} |g_i(e^{j\omega})| < \gamma_i$ with
   $\gamma_i > 0$.
3. The certified mixing-matrix norm bound $\gamma_U > 0$ satisfies
   $\gamma_U \cdot \max_{1 \le i \le N} \gamma_i \le 1$.

Then for every $|z| \ge 1$ (by the maximum modulus principle on stable
$H_\infty$ channels $g_i$ and $\|D(z)\|_2 \le 1$ for $|z| \ge 1$):

$$\|L(z)\|_2 = \|D(z) U \Gamma(z)\|_2 \le \|U\|_2 \max_{1 \le i \le N} |g_i(z)|
< \gamma_U \max_{1 \le i \le N} \gamma_i \le 1.$$

Hence $I_N - L(z)$ is nonsingular for all $|z| \ge 1$ and every delay tuple
$(m_1, \dots, m_N) \in \mathbb{Z}_{\ge 1}^N$, proving **delay-independent
strict BIBO stability** with certified loop-gain margin
$\rho_{\text{loop}} = \gamma_U \max_i \gamma_i \le 1$.

## 2. Time-varying TPT-SVF stability (`dexted-dsp/tv-svf/v1`)

### 2.1 Exact Cytomic / Zavalishin TPT-SVF state-transition matrix

For a trapezoidal-integrated State-Variable Filter with tuning parameter
$g = \tan(\pi f_c / f_s) > 0$ and damping $k = 1 / Q > 0$, define
$d(g, k) = 1 + g(g + k) = 1 + g^2 + g k > 0$, $a_1 = 1 / d$, $a_2 = g / d$,
$a_3 = g^2 / d$. The zero-input state update on $(s_1, s_2) = (\text{ic1eq}, \text{ic2eq})$ is

$$x[n+1] = A(g, k)\,x[n], \qquad
A(g, k) = \frac{1}{1 + g^2 + g k}
\begin{bmatrix} 1 - g^2 - g k & -2 g \\ 2 g & 1 - g^2 + g k \end{bmatrix}.$$

Direct algebraic expansion yields the exact passivity identity:

$$I_2 - A(g, k)^\top A(g, k) = \frac{4 g k}{(1 + g^2 + g k)^2}
\begin{bmatrix} 1 \\ -g \end{bmatrix}
\begin{bmatrix} 1 & -g \end{bmatrix} \succeq 0.$$

Because $I_2 - A^\top A$ has rank 1, the instantaneous 1-step spectral norm
equals $\|A(g, k)\|_2 = 1$ even when $g > 0, k > 0$. Strict exponential decay
therefore requires either multi-step matrix products ($\mu \ge 2$) or a
non-identity common quadratic Lyapunov metric $P \succ 0$.

### 2.2 Mode A: Multiple time-step contraction (`mode="trajectory"`)

Following Werner et al. (DAFx22, *Time-Varying Filter Stability and State Matrix
Products*), given a finite sequence of $T$ parameter pairs $(g[n], k[n])$ (or
explicit $2 \times 2$ state matrices $A[n]$), window length $\mu \in [1, 16]$,
and strict contraction ceiling $G_\mu \in (0, 1)$, form every $\mu$-step window
product

$$M_n = A[n + \mu - 1] \cdots A[n + 1] A[n], \qquad n = 0, \dots, T - \mu.$$

For a $2 \times 2$ real matrix $M$, $\|M\|_2 < G_\mu$ holds if and only if
$W = G_\mu^2 I_2 - M^\top M$ is strictly positive definite, i.e.,

$$W_{00} > 0,\qquad W_{11} > 0,\qquad W_{00} W_{11} - W_{01}^2 > 0.$$

When verified across every window $n$ in exact `Fraction` arithmetic, every
contiguous $\mu$-step segment contracts strictly by $G_\mu < 1$.

### 2.3 Mode B: Continuous parameter-box common quadratic Lyapunov (`mode="parameter_box"`)

Given a continuous modulation rectangle
$(g, k) \in [g_{\min}, g_{\max}] \times [k_{\min}, k_{\max}]$ with
$0 < g_{\min} \le g_{\max}$ and $0 < k_{\min} \le k_{\max}$, a symmetric
rational matrix

$$P = \begin{bmatrix} p_{11} & p_{12} \\ p_{12} & p_{22} \end{bmatrix} \in \mathbb{Q}^{2 \times 2}$$

and contraction factor $\rho \in (0, 1) \cap \mathbb{Q}$ certify **arbitrary-rate
exponential stability** across ALL time-varying trajectories
$(g[n], k[n]) \in [g_{\min}, g_{\max}] \times [k_{\min}, k_{\max}]$ if:
1. $P \succ 0$: $p_{11} > 0$ and $p_{11} p_{22} - p_{12}^2 > 0$.
2. For all $(g, k) \in [g_{\min}, g_{\max}] \times [k_{\min}, k_{\max}]$, the
   denominator-cleared symmetric polynomial matrix

   $$Q(g, k) := d(g, k)^2 \bigl(\rho^2 P - A(g, k)^\top P A(g, k)\bigr)
   = \begin{bmatrix} q_{00}(g, k) & q_{01}(g, k) \\ q_{01}(g, k) & q_{11}(g, k) \end{bmatrix}$$

   is strictly positive definite, i.e.,
   $q_{00}(g, k) > 0$ and $\det Q(g, k) = q_{00}(g, k) q_{11}(g, k) - q_{01}(g, k)^2 > 0$.

Here $q_{00}$ has bidegree at most $(4, 2)$ in $(g, k)$ and $\det Q$ has bidegree
at most $(8, 4)$ in $(g, k)$. By the positivity and partition-of-unity property
of the 2D tensor-product Bernstein basis on each dyadic sub-rectangle of
$[g_{\min}, g_{\max}] \times [k_{\min}, k_{\max}]$, strict positivity of all
2D Bernstein control coefficients of $q_{00}$ and $\det Q$ on a complete
non-overlapping quadtree cover proves

$$x[n+1]^\top P x[n+1] \le \rho^2 \, x[n]^\top P x[n] \quad \forall n \ge 0,$$

guaranteeing $\|x[n]\|_2 \le \sqrt{\kappa(P)}\,\rho^n \|x[0]\|_2 \to 0$
independent of parameter slew rate.

## 3. Producer/consumer separation and scope

- For `fdn/v1`, the consumer independently reconstructs $U$ from exact binary64
  hex strings, checks $L D L^\top = \gamma_U^2 I_N - U^\top U$, calls
  `verify_partitioned_cascade` on every absorption channel's serialized proof,
  and checks $\gamma_U \max_i \gamma_i \le 1$.
- For `tv-svf/v1`, the consumer independently reconstructs $A(g, k)$ and checks
  either every $\mu$-step window's exact $2 \times 2$ SPD inequalities or the
  complete 2D quadtree cover and tensor-product Bernstein positivity of $q_{00}$
  and $\det Q$ in `Fraction` arithmetic.
- Scope: exact linear real-arithmetic stability of the modeled FDN or TPT-SVF
  dynamics; fixed-point runtime rounding and nonlinear clipping require separate
  analysis.
