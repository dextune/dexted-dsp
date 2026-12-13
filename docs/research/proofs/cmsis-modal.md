# Outward scalar DF1 bounds for distinct poles

The consumer accepts only a method identifier and a bounded prefix length for
`dexted-dsp/cmsis-modal-bounds/v1`. It reconstructs the integer taps, the five
partial sums per stage, the peak and the output error budget. No submitted root
or magnitude is trusted. The generator can still use the older disk witness.
Both consumers require a separate verified strict transfer proof.

## Model and stability

Let $D=2^{F-s}$ with fractional width $F$ and postShift $s$. With raw taps
$(a,b,c,f,g)$, define

$$
H(z)=\frac{az^2+bz+c}{Dz^2-fz-g},\qquad
G(z)=\frac{Dz^2}{Dz^2-fz-g}.
$$

For the unbounded integer recurrence, an arithmetic right shift adds a local
residual in $(-1,0]$ register LSB. At stage $k$, the signal transfer is
$P_k=\prod_{j=1}^k H_j$. The path of residual $i$ is
$E_{ik}=G_i\prod_{j=i+1}^k H_j$. The initial state is zero. The exact strict
Jury tests are $|g|<D$ and $D-g>|f|$ at every stage, even for cancelled poles.

## Bounding the tail

For each prefix and each of these proper rational functions, factor the monic
denominator into simple poles. The direct term is its value at infinity.
The remaining terms are $R_p/(z-p)$ with impulse coefficients $R_p p^{n-1}$
for $n\ge1$. Consequently the tail from $n=K$ has absolute sum at most

$$
\sum_p |R_p|\frac{r_p^{K-1}}{1-r_p},\qquad |p|\le r_p<1.
$$

To append stage $k$, multiply all old residues by $H_k(p)$. At either new pole
$p$ with companion $q$, multiply the old transfer value there by
$((ap^2+bp+c)/D)/(p-q)$. For the new local error use $p^2/(p-q)$.
The implementation sums the absolute contributions of the error paths before
propagation through the next common factor. The direct error sum obeys
$L_k=1+|a_k|L_{k-1}/D$, starting at zero. Adding all error residues with
$K=1$ gives an upper bound $N_k$ on $\sum_{i=1}^k\|E_{ik}\|_1$.

All magnitudes use outward integer arithmetic with scale $U=2^{96}$.
$U/(2D)$ is integral. For a complex pair the real part is exact and the
imaginary magnitude is rounded down by less than $1/U$. For real roots the
square-root offset has the same error. The pole separation uses the lower
offset twice. The complex radius uses an upper square root of $-g/D$.
To evaluate a normalized quadratic $(uz^2+vz+w)/D$ at a pole, substitute
$Dp^2=fp+g$. The numerator at scale $D^2$ becomes
$(uf+vD)p+ug+wD$. The error in its scaled complex value is bounded by
$|uf+vD|$ in Q96 integer units. Apply the reverse triangle inequality for a
denominator lower bound and round the numerator norm upward. Reject zero
denominator lower bounds, repeated roots and unresolved radii. The legacy
proof remains available for those cases.

## Prefix, peak and partial sums

Simulate a unit impulse at scale $U$ for $K$ samples with unbounded integers.
Each simulated floor contributes less than one Q96 unit, so the absolute sum
of the simulated prefix divided by $U$ plus $KN_k/U$ encloses the exact
prefix. Add the tail above to obtain $A_k\ge\|P_k\|_1$. With maximum raw
input magnitude $X$, an inclusive integer output bound is
$Y_k=\lfloor X A_k + N_k\rfloor$. This accounts for every stage's floor
error at once, with no assumption about noise statistics.

Let $M_j$ enclose the absolute value of partial sum $j$, and $V$ be the
preceding stage bound, initially $X$. Since $y=\lfloor S_5/D\rfloor$,
$-DY_k\le S_5\le D(Y_k+1)-1$. Working backwards and forwards gives

$$
\begin{aligned}
M_5&=D(Y_k+1)-1, &M_4&=M_5+|g|Y_k,\\
M_1&=|a|V, &M_2&=(|a|+|b|)V,\\
M_3&=\min((|a|+|b|+|c|)V, M_4+|f|Y_k).
\end{aligned}
$$

Check every partial sum against the strict accumulator cap and each $Y_k$
against the strict register cap. The proof starts with an unbounded recurrence.
Induction on samples and stages then identifies it with the bounded scalar
kernel, since no operation can be the first overflow. Failure to establish a
bound gives no permission to deploy.

The allowed prefix lengths are 256, 3072 and 4096. For $m\le64$ stages,
the consumer uses $O(m^2+mK)$ arithmetic operations and $O(m+K)$ storage.
This counts integer operations, whose bit cost depends on the pole separation.

## Paired Bernstein ratios for the transfer proof

The Python partitioned consumer additionally accepts
`dyadic-quadratic-bernstein-ratios`. On each dyadic interval let $n_i,d_i$
be the exact degree-two Bernstein controls of one section's squared response
numerator and denominator. Require every $d_i>0$. With Bernstein basis $B_i$,

$$
\frac{\sum B_i n_i}{\sum B_i d_i}
=\sum_i \frac{B_i d_i}{\sum_j B_j d_j}\frac{n_i}{d_i}
\le \max_i\frac{n_i}{d_i}.
$$

The consumer finds a supporting pair $(t,s)$ with $t d_i\ge s n_i$ for all
three controls and multiplies these rational upper bounds exactly. It checks
the full cover and strict comparison with the squared gain cap. The historical
product method retains its original consumer rule. The default general-purpose
partitioned producer still emits the product method for C++ interchange.
Long Q31 CMSIS exports use the paired method in the Python deployment verifier.
