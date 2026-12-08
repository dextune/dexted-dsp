# State-space WCPG fixed-point verification and overflow witnesses

Status: implemented exact rational producer (`wcpg.py`), independent state-space
consumer (`verify_wcpg.py`) for `dexted-dsp/wcpg/v1`, and bit-true fixed-point
overflow and granular limit-cycle witness synthesis.

## 1. Realization models and coupled error injection

Let an $M$-section SOS cascade have represented normalized coefficients
$(b_{0,k}, b_{1,k}, b_{2,k}, a_{1,k}, a_{2,k})$ for $k = 0, \dots, M - 1$, all
satisfying strict Schur denominator stability. Unlike pure transfer-function
checks, fixed-point internal overflow and roundoff accumulation depend on the
chosen realization topology:

1. **Direct Form I (`df1`, matching Arm CMSIS-DSP `q15` / `q31`):**
   Each stage computes a wide MAC inner product shifted by `post_shift`
   ($\text{ps} \in \{0, \dots, 30\}$) and quantizes once per stage to $F$
   fractional bits ($F = 15$ for `Q15`, $F = 31$ for `Q31`):

   $$y_k[n] = b_{0,k} u_k[n] + b_{1,k} u_k[n-1] + b_{2,k} u_k[n-2]
   - a_{1,k} y_k[n-1] - a_{2,k} y_k[n-2] + e_k[n],$$

   with pre-shift wide accumulator
   $\sigma_k[n] = 2^{-\text{ps}}(y_k[n] - e_k[n])$ and $u_k[n] = y_{k-1}[n]$
   ($y_{-1}[n] = u[n]$).

2. **Direct Form II (`df2`):**
   Each stage forms the recursive intermediate node $w_k[n]$ before the
   feedforward sum:

   $$w_k[n] = u_k[n] - a_{1,k} w_k[n-1] - a_{2,k} w_k[n-2] + e_{w,k}[n],$$

   $$y_k[n] = b_{0,k} w_k[n] + b_{1,k} w_k[n-1] + b_{2,k} w_k[n-2] + e_{y,k}[n].$$

   Because $U_k \to W_k$ has transfer function $1 / A_k(z)$ uncompensated by
   $B_k(z)$, resonant sections frequently overflow $w_k[n]$ even when
   $|y_k[n]| < 1$.

3. **Direct Form II Transposed (`df2t`):**
   Each stage updates two transposed accumulator states $(s_{1,k}, s_{2,k})$:

   $$y_k[n] = b_{0,k} u_k[n] + s_{1,k}[n] + e_{y,k}[n],$$

   $$s_{1,k}[n+1] = b_{1,k} u_k[n] - a_{1,k} y_k[n] + s_{2,k}[n] + e_{1,k}[n],$$

   $$s_{2,k}[n+1] = b_{2,k} u_k[n] - a_{2,k} y_k[n] + e_{2,k}[n].$$

For $F$ fractional bits, each local post-quantizer error satisfies
$|e_p[n]| \le \bar{\epsilon}$ whenever the pre-quantized value lies within the
non-overflow range, where:
- `quantization="round"` (round-to-nearest): $\bar{\epsilon} = \frac{1}{2} \cdot 2^{-F}$.
- `quantization="truncate"` (two's-complement floor/truncation): $\bar{\epsilon} = 2^{-F}$.

## 2. State-space Worst-Case Peak Gain (WCPG) and inductive non-overflow

Following Volkova, Hilaire, and Lauter (*IEEE Trans. Computers*, 2020), collect
all monitored internal states, stage outputs, and pre-shift accumulators into
the extended output vector $\zeta[n] = [\zeta_1[n], \dots, \zeta_Q[n]]^\top$.
For zero initial state ($x[0] = 0$), linearity of the non-overflowing difference
equations yields

$$\zeta_i[n] = \sum_{m=0}^{n} h_{\zeta_i, u}[m]\, u[n - m]
+ \sum_{p=1}^{P} \sum_{m=0}^{n} h_{\zeta_i, e_p}[m]\, e_p[n - m].$$

The exact Worst-Case Peak Gain from input $u$ ($|u[n]| \le \bar{u}$) and error
sources $e_p$ ($|e_p[n]| \le \bar{\epsilon}_p$) to node $\zeta_i$ is

$$\sup_{n \ge 0} |\zeta_i[n]| = W_{i, u}\,\bar{u} + \sum_{p=1}^{P} W_{i, e_p}\,\bar{\epsilon}_p,$$

where $W_{i, v} = \sum_{m=0}^{\infty} |h_{\zeta_i, v}[m]|$ is the $\ell_1$ norm
of the impulse response from source $v \in \{u, e_1, \dots, e_P\}$ to node
$\zeta_i$.

### Theorem (Inductive Fixed-Point Non-Overflow and Error Guarantee)

Let $[-1, R_{\max}]$ with $R_{\max} = 1 - 2^{-F}$ be the representable
two's-complement range of every fixed-point state/output register in the
realization (and $2^{G}(1 - 2^{-F})$ for wide accumulators with $G$ guard bits).
Suppose certified rational upper bounds $\widehat{W}_{i, u} \ge W_{i, u}$ and
$\widehat{W}_{i, e_p} \ge W_{i, e_p}$ satisfy

$$\overline{\zeta}_i := \widehat{W}_{i, u}\,\bar{u}
+ \sum_{p=1}^{P} \widehat{W}_{i, e_p}\,\bar{\epsilon}_p \le R_{\max}$$

for every fixed-point register node $\zeta_i$ (and strictly $< 1$ when symmetric
strict margin is requested). Then by induction on $n = 0, 1, 2, \dots$:
1. At step $n$, all prior steps $0, \dots, n - 1$ remained within $[-1, R_{\max}]$,
   so no wrap-around or saturation occurred and every prior quantization error
   satisfied $|e_p[m]| \le \bar{\epsilon}_p$ ($m < n$).
2. Therefore $|\zeta_i[n]| \le \overline{\zeta}_i \le R_{\max}$, proving that
   no register overflows at step $n$ and that $|e_p[n]| \le \bar{\epsilon}_p$
   continues to hold.
3. For all $n \ge 0$ and all inputs $|u[n]| \le \bar{u}$, the deployed fixed-point
   filter experiences **zero register overflows** and its worst-case instantaneous
   deviation from the ideal infinite-precision trajectory at node $\zeta_i$ is
   rigorously bounded by $\Delta\zeta_i^{\max} = \sum_{p=1}^{P} \widehat{W}_{i, e_p}\,\bar{\epsilon}_p$.

## 3. Producer/consumer separation

### 3.1 Producer (`wcpg.py`)

Every transfer path $v \to \zeta_i$ across `df1`, `df2`, and `df2t` factors
algebraically into a cascade of $1 \dots M$ second-order sections:
- `df1`: $E_s \to Y_t$ has transfer $\frac{1}{A_s(z)}\prod_{j=s+1}^t \frac{B_j(z)}{A_j(z)}$;
  $E_t \to \sigma_t$ has transfer $2^{-\text{ps}}\frac{-a_{1,t}z^{-1} - a_{2,t}z^{-2}}{A_t(z)}$.
- `df2`: $U \to W_t$ has transfer $\left(\prod_{j=0}^{t-1}\frac{B_j(z)}{A_j(z)}\right)\frac{1}{A_t(z)}$;
  $E_{w,s} \to W_t, Y_t$ and $E_{y,s} \to W_t, Y_t$ factor analogously.
- `df2t`: Solving the transposed state equations gives exact degree-2 numerators
  over $A_k(z)$ for every local map $(U_k, E_{y,k}, E_{1,k}, E_{2,k}) \to (Y_k, S_{1,k}, S_{2,k})$,
  notably $U_k \to S_{1,k} = \frac{(b_{1,k} - b_{0,k}a_{1,k})z^{-1} + (b_{2,k} - b_{0,k}a_{2,k})z^{-2}}{A_k(z)}$
  and $U_k \to S_{2,k} = \frac{(b_{2,k} - a_{2,k}b_{0,k})z^{-1} + (b_{2,k}a_{1,k} - a_{2,k}b_{1,k})z^{-2}}{A_k(z)}$.

The producer evaluates exact rational impulse prefixes of length $K$ and adds
certified second-order modal tail bounds (`bibo-l1.md`) using rational pole-disk
radii $r_k < 1$ satisfying $r_k^2 > |a_{2,k}|$ and $r_k^2 + a_{2,k} > |a_{1,k}|r_k$.

### 3.2 Independent consumer (`verify_wcpg.py`)

The consumer shares **no** transfer-function factorization or `bibo_l1_bound`
routines with the producer. Instead, it:
1. Verifies input binding, SHA-256 hex coefficient digests, strict Schur
   stability, and the certified rational pole radii $r_k \in (0, 1)$ via exact
   `Fraction` inequalities $r_k^2 > |a_{2,k}|$ and $r_k^2 + a_{2,k} > |a_{1,k}|r_k$.
2. Directly executes the explicit time-domain state-space difference equations
   for `df1`, `df2`, or `df2t` over $n = 0, \dots, K - 1$ for each unit impulse
   source $v \in \{u, e_1, \dots, e_P\}$ in `Fraction` arithmetic, recording
   both the accumulated $\ell_1$ prefix and the exact terminal state vector at
   step $K$.
3. Independently bounds the zero-input tail from the terminal state at step $K$
   using superposition and downstream section $\ell_1$ bounds, checks that every
   serialized rational upper bound majorizes the reconstructed bound, and checks
   the strict register non-overflow inequalities.

## 4. Bit-true overflow and limit-cycle witness synthesis

When a filter exceeds register bounds or exhibits a nonzero granular deadband,
`synthesize_fixed_point_witness` executes a bit-true integer realization
(`Q15` / `Q31`, configurable `wrap` or `saturate` overflow, `round` or `truncate`
quantization, and `post_shift`):
1. **Matched-sign overflow witness:** Extracts the impulse response $h_{\zeta_i, u}[0 \dots L-1]$
   of the most vulnerable node, constructs matched-sign extremal integer input
   sequences $u[n] = \pm \lfloor \bar{u}\cdot 2^F \rfloor \operatorname{sign}(h_{\zeta_i, u}[L - 1 - n])$,
   replays the bit-true integer kernel, and trims to the shortest prefix
   $u[0 \dots n^*]$ producing an actual hardware register overflow at sample $n^*$.
2. **Zero-input limit-cycle witness:** Searches initial integer register states
   within the theoretical deadband enclosure under $u[n] \equiv 0$, detecting
   periodic or DC nonzero attractors via cycle detection and reporting the exact
   integer state loop, period, and dBFS amplitude.

## 5. Honest scope boundary

`dexted-dsp/wcpg/v1` certifies exact represented fixed-point or floating-point
coefficients for the specified realization difference equations (`df1`, `df2`,
`df2t`) and quantizer bound $\bar{\epsilon}$. Vendor-specific SIMD/MVE double
rounding, non-standard accumulator saturation intrinsics, or coefficient orderings
that differ from the modeled difference equations must match the selected
topology or be validated via target C-kernel replay.
