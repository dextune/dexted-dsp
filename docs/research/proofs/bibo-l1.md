# Zero-state SOS impulse-response L1 enclosure

An SOS section with denominator $1+a_1z^{-1}+a_2z^{-2}$ has roots
$\lambda_1,\lambda_2$ of $z^2+a_1z+a_2$. An exact Schur check excludes
denominators with poles on or outside the unit circle. Exact dyadic bisection
finds a rational radius $r<1$ enclosing both roots. At each trial radius the
conditions are $r^2>|a_2|$ and $r^2+a_2>|a_1|r$.

At the impulse cutoff, let $s_1,s_2$ be the stored direct form II transposed
states. With the future input zero, the first two outputs are $s_1$ and
$s_2-a_1s_1$. Define

$$
m_n=(\lambda_1^n+\lambda_2^n)/2,\qquad
d_n=\sum_{j=0}^{n-1}\lambda_1^{n-1-j}\lambda_2^j,\qquad d_0=0.
$$

The natural response is $s_1m_n+(s_2-a_1s_1/2)d_n$. Both terms satisfy the
same recurrence and their first two values give the stated outputs. For
coincident poles the identity gives $d_n=n\lambda_1^{n-1}$ for $n\ge1$.

Summing absolute values gives $\lVert m\rVert_1\le 1/(1-r)$ and
$\lVert d\rVert_1\le 1/(1-r)^2$. For distinct roots, the geometric
divided-difference formula also gives
$\lVert d\rVert_1\le 2r/(g(1-r))$ for any certified lower bound $g$ on
the root separation. The implementation obtains such a bound from the
dyadic discriminant and uses the smaller applicable upper bound.

The prefix uses exact Python integers with a shared dyadic scale and computes
$\sum_{n<N}|h[n]|$ and every saved state exactly. During the tail, each saved
state contributes its own local natural response propagated through the
remaining stages, all initially at rest for that contribution. Superposition
and the convolution L1 inequality bound its contribution by the product of
the local natural-response bound and the downstream section bounds. Each
downstream section bound uses its own exact prefix and natural-response bound.
Adding the exact cascade prefix to the sum of contributions gives the
reported upper enclosure. Conversion to binary64 is outward.

The work budget can shorten the exact prefix. A shorter prefix can widen the
enclosure while preserving the bound. The scope is fixed coefficients, exact
arithmetic, and zero initial disturbance. In that model
$\lVert y\rVert_\infty \le \lVert h\rVert_1\lVert x\rVert_\infty$.
Runtime roundoff, finite-precision feedback, accumulator overflow, and
nonzero initial state require separate analysis.
