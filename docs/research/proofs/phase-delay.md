# Minimum-phase, additive group-delay, and interval Sturm proofs

Status: implemented exact Python producer and independent rational consumer for
`dexted-dsp/phase-delay/v1`, plus interval Sturm fallback for
`dexted-dsp/mask/v1`. Every positive certificate requires strict Schur
denominator stability across all sections and independent rational verification.

## 1. Minimum-phase classification (`strict` and `weak`)

Consider a normalized real second-order section

$$H_j(z) = \frac{b_0 + b_1 z^{-1} + b_2 z^{-2}}{1 + a_1 z^{-1} + a_2 z^{-2}},$$

whose denominator already satisfies the strict Schur conditions $|a_2| < 1$,
$1 + a_1 + a_2 > 0$, and $1 - a_1 + a_2 > 0$. Because every pole of the cascade
$H(z) = \prod_{j=1}^M H_j(z)$ lies strictly inside the open unit disk $|z| < 1$,
no pole can cancel a zero on or outside the unit circle or a pure delay factor
at $z = \infty$ ($b_0 = 0$). Consequently, minimum-phase properties factor
exactly across sections.

Write $B_j(z) = z^{-2}(b_0 z^2 + b_1 z + b_2)$.

### 1.1 Strict minimum-phase (`minimum_phase="strict"`)

Both $H(z)$ and its causal inverse $1 / H(z)$ are causal and strictly BIBO
stable if and only if every section has $b_0 \neq 0$ (no pure delay factor
$z^{-1}$) and the monic polynomial $P(z) = z^2 + (b_1 / b_0) z + (b_2 / b_0)$
has both roots strictly inside $|z| < 1$. Multiplying the Schur inequalities by
$|b_0| = s b_0 > 0$ where $s = \operatorname{sign}(b_0) \in \{-1, +1\}$ yields
the exact integer/rational conditions:

$$b_0 \neq 0,\qquad |b_2| < |b_0|,\qquad s(b_0 + b_1 + b_2) > 0,\qquad s(b_0 - b_1 + b_2) > 0.$$

### 1.2 Weak minimum-phase / no maximum-phase zeros (`minimum_phase="weak"`)

Classical lowpass, highpass, and notch filters (such as Butterworth and
elliptic sections) place zeros on the unit circle $|z| = 1$ while avoiding both
pure delay ($b_0 = 0$) and maximum-phase zeros ($|z| > 1$). A monic real
quadratic $P(z) = z^2 + \beta_1 z + \beta_2$ has both roots in the closed unit
disk $|z| \le 1$ if and only if

$$|\beta_2| \le 1,\qquad 1 + \beta_1 + \beta_2 \ge 0,\qquad 1 - \beta_1 + \beta_2 \ge 0.$$

*Proof of necessity and sufficiency:*
- **Necessity:** $|\beta_2| = |z_1 z_2| \le 1$. If $z_1, z_2$ are complex
  conjugates, $P(\pm 1) = |\pm 1 - z_1|^2 \ge 0$. If $z_1, z_2 \in [-1, 1]$ are
  real, $1 - z_i \ge 0$ and $1 + z_i \ge 0$, so $P(1) = (1 - z_1)(1 - z_2) \ge 0$
  and $P(-1) = (1 + z_1)(1 + z_2) \ge 0$.
- **Sufficiency:** The last two inequalities equal $|\beta_1| \le 1 + \beta_2$.
  When $\Delta = \beta_1^2 - 4\beta_2 < 0$, the complex conjugate roots satisfy
  $|z_1|^2 = |z_2|^2 = \beta_2 \le 1$. When $\Delta \ge 0$, the upward-opening
  parabola $P(z)$ has vertex $z_v = -\beta_1 / 2$ satisfying
  $|z_v| \le (1 + \beta_2) / 2 \le 1$, minimum value $P(z_v) = -\Delta / 4 \le 0$,
  and nonnegative endpoints $P(-1) \ge 0$, $P(1) \ge 0$; hence both real roots
  lie in $[-1, 1]$.

Clearing $b_0 \neq 0$ by $s = \operatorname{sign}(b_0)$ gives the exact weak
minimum-phase predicate:

$$b_0 \neq 0,\qquad |b_2| \le |b_0|,\qquad s(b_0 + b_1 + b_2) \ge 0,\qquad s(b_0 - b_1 + b_2) \ge 0.$$

## 2. Additive affine-over-quadratic group-delay reduction

For $P(e^{j\omega}) = x + y e^{-j\omega} + w e^{-2j\omega}$ with real
coefficients $(x, y, w)$ and $P(e^{j\omega}) \neq 0$, the group delay in samples
is

$$\tau_P(\omega) = -\frac{d}{d\omega}\arg P(e^{j\omega})
= -\operatorname{Im}\!\left(\frac{\frac{d}{d\omega}P(e^{j\omega})}{P(e^{j\omega})}\right)
= \operatorname{Re}\!\left(\frac{y e^{-j\omega} + 2 w e^{-2j\omega}}{x + y e^{-j\omega} + w e^{-2j\omega}}\right).$$

Multiplying numerator and denominator by $x + y e^{j\omega} + w e^{2j\omega}$
and writing $c = \cos\omega \in [-1, 1]$ gives

$$\tau_P(\omega) = \frac{T_P(c)}{M_P(c)},$$

where

$$T_P(c) = (y^2 + 2w^2 - 2xw) + y(x + 3w)c + 4xwc^2,$$

$$M_P(c) = |P(e^{j\omega})|^2 = (x - w)^2 + y^2 + 2y(x + w)c + 4xwc^2.$$

Crucially, the quadratic terms $4xwc^2$ in $T_P(c)$ and $M_P(c)$ are identical.
Subtracting $M_P(c)$ from $T_P(c)$ cancels the degree-2 term identically:

$$T_P(c) - M_P(c) = (w^2 - x^2) + y(w - x)c = (w - x)\bigl((w + x) + y c\bigr).$$

Hence $\tau_P(\omega) = 1 + L_P(c) / M_P(c)$ with affine numerator
$L_P(c) = (w - x)((w + x) + y c)$. For a biquad section
$H_j(z) = B_j(z) / A_j(z)$, the unit offsets cancel between numerator and
denominator, yielding the exact affine-over-quadratic representation

$$\tau_{g,j}(c) = \frac{L_{N,j}(c)}{N_j(c)} - \frac{L_{D,j}(c)}{D_j(c)},$$

where

$$L_{N,j}(c) = (b_2 - b_0)\bigl((b_2 + b_0) + b_1 c\bigr),\qquad
L_{D,j}(c) = (a_2 - 1)\bigl((a_2 + 1) + a_1 c\bigr).$$

Across an $M$-section cascade ($1 \le M \le 64$), group delay is **additive**:

$$\tau_g(\omega) = \sum_{j=1}^M \tau_{g,j}(\cos\omega).$$

### 2.1 Smoothness requirement and exact subinterval enclosure

Group delay is smooth on a frequency band $\Omega = [\omega_{\text{lo}}, \omega_{\text{hi}}]$
if and only if $H(e^{j\omega}) \neq 0$ across $\Omega$ (a unit-circle zero inside
$\Omega$ causes an undefined phase and a $\pi$-radian discontinuity). Because
strict Schur stability implies $D_j(c) > 0$ on $[-1, 1]$, smooth well-defined
group delay on the outward cosine bracket $[c_{\text{lo}}, c_{\text{hi}}]$
requires $N_j(c) > 0$ for every section $j$.

On each dyadic subinterval $[c_0, c_1] \subseteq [c_{\text{lo}}, c_{\text{hi}}]$:
1. $N_j(c)$ and $D_j(c)$ are enclosed by their exact degree-2 Bernstein
   control points $[n_{\text{lo}}, n_{\text{hi}}]$ and
   $[d_{\text{lo}}, d_{\text{hi}}]$, requiring $n_{\text{lo}} > 0$ and
   $d_{\text{lo}} > 0$.
2. Because $L_{N,j}(c)$ and $L_{D,j}(c)$ are affine in $c$, their exact extrema
   on $[c_0, c_1]$ occur at the endpoints:
   $l_{\min} = \min(L(c_0), L(c_1))$ and $l_{\max} = \max(L(c_0), L(c_1))$.
3. For any interval $[l_{\min}, l_{\max}]$ divided by a strictly positive
   interval $[m_{\text{lo}}, m_{\text{hi}}]$ ($0 < m_{\text{lo}} \le m_{\text{hi}}$),
   the exact quotient interval $[\underline{q}, \overline{q}]$ is

   $$\underline{q} = \begin{cases} l_{\min} / m_{\text{hi}}, & l_{\min} \ge 0, \\ l_{\min} / m_{\text{lo}}, & l_{\min} < 0, \end{cases}
   \qquad
   \overline{q} = \begin{cases} l_{\max} / m_{\text{lo}}, & l_{\max} \ge 0, \\ l_{\max} / m_{\text{hi}}, & l_{\max} < 0. \end{cases}$$

4. Summing $[\underline{q}_{N,j} - \overline{q}_{D,j},\; \overline{q}_{N,j} - \underline{q}_{D,j}]$
   over $j = 1, \dots, M$ gives a certified rational interval
   $[\underline{\tau}^{(k)}, \overline{\tau}^{(k)}]$ on leaf $k$.

Across a complete non-overlapping dyadic cover of $[c_{\text{lo}}, c_{\text{hi}}]$:
- `min_group_delay_samples`: requires $\underline{\tau}^{(k)} > \tau_{\min}$ on every leaf $k$.
- `max_group_delay_samples`: requires $\overline{\tau}^{(k)} < \tau_{\max}$ on every leaf $k$.
- `max_group_delay_ripple_samples`: let $\underline{\tau}_{\text{band}} = \min_k \underline{\tau}^{(k)}$
  and $\overline{\tau}_{\text{band}} = \max_k \overline{\tau}^{(k)}$. Requiring
  $\overline{\tau}_{\text{band}} - \underline{\tau}_{\text{band}} < \Delta\tau_{\max}$
  certifies strict group-delay flatness $\sup_{\Omega}\tau_g - \inf_{\Omega}\tau_g < \Delta\tau_{\max}$.
  By the mean-value bound on $\phi'(\omega) = -\tau_g(\omega)$ around
  $\tau_{\text{mid}} = (\underline{\tau}_{\text{band}} + \overline{\tau}_{\text{band}}) / 2$,
  this simultaneously certifies linear-phase deviation
  $|\phi(\omega) - \phi(\omega_0) + \tau_{\text{mid}}(\omega - \omega_0)| < \frac{1}{2}\Delta\tau_{\max}|\omega - \omega_0|$
  for all $\omega, \omega_0 \in \Omega$.

## 3. Exact interval Sturm fallback on $[c_{\text{lo}}, c_{\text{hi}}]$

When a frequency-response mask band (`dexted-dsp/mask/v1`) has $1 \le M \le 32$
sections (expanded degree $\le 64$) and an equiripple peak sits arbitrarily
close to `max_gain` or `min_gain`, dyadic quadratic-Bernstein subdivision can
exhaust its node budget.

For any rational interval $[c_{\text{lo}}, c_{\text{hi}}]$ with
$c_{\text{lo}} = u_{\text{lo}} / w_{\text{lo}} < u_{\text{hi}} / w_{\text{hi}} = c_{\text{hi}}$
($w_{\text{lo}}, w_{\text{hi}} > 0$) and integer gap polynomial
$P(c) = \sum_{k=0}^d p_k c^k$:
1. Homogeneous evaluation $w^d P(u / w) = \sum_{k=0}^d p_k u^k w^{d-k} \in \mathbb{Z}$
   determines $\operatorname{sign}(P(u / w))$ exactly in bounded integer
   arithmetic because $w^d > 0$.
2. Provided $P(c_{\text{lo}}) > 0$ and $P(c_{\text{hi}}) > 0$, Sturm's theorem
   applied to the primitive pseudo-remainder Sturm sequence
   $P_0 = P, P_1 = P', P_{k+1} = -\alpha_k \operatorname{rem}_{\mathbb{Q}}(P_{k-1}, P_k)$
   ($\alpha_k > 0$) counts the exact number of distinct real roots of $P$ in the
   open interval $(c_{\text{lo}}, c_{\text{hi}})$ as
   $V(c_{\text{lo}}) - V(c_{\text{hi}})$.
3. Zero distinct roots on $(c_{\text{lo}}, c_{\text{hi}})$ together with
   $P(c_{\text{lo}}) > 0$ and $P(c_{\text{hi}}) > 0$ proves $P(c) > 0$ on the
   entire closed outward bracket $[c_{\text{lo}}, c_{\text{hi}}]$, and therefore
   on the true frequency band $[\omega_{\text{lo}}, \omega_{\text{hi}}]$.
4. To prevent any false rejection in the $2^{-64}$ outward Taylor margin between
   $[c_{\text{lo}}, c_{\text{hi}}]$ and $[\cos\omega_{\text{hi}}, \cos\omega_{\text{lo}}]$,
   point rejections from the Sturm path are emitted only when verified on an
   inward cosine bracket $[c_{\text{in,lo}}, c_{\text{in,hi}}] \subseteq [\cos\omega_{\text{hi}}, \cos\omega_{\text{lo}}]$;
   otherwise resource/margin ambiguity returns `unknown` (fail-closed).
5. The independent consumer `verify_mask_certificate` reconstructs $P(c)$ over
   $\mathbb{Q}$ (`Fraction`) and runs ordinary rational Euclidean division with
   positive leading divisor normalization, sharing zero producer polynomial or
   pseudo-remainder code.
