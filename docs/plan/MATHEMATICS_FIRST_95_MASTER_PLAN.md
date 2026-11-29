# Dexted DSP 9.5+ Master Plan

**Mathematics-First DSP Verification Engine**  
작성일: 2026-11-29 | 상태: PLANNED | 대상: v1.0 및 수학 연구 트랙

> 목표는 기존 DSP 도구의 기능을 복제하는 것이 아니라, 채택한 수학적 원리를 DSP 구조에 특화된 계산 알고리즘으로 발전시켜 엄밀성, 연산 효율, 검증 비용, 수치 안정성에서 차별적인 성능을 입증하는 것이다.

이 문서는 [산업용 전환 계획](README.md)과 [코어 구현 명세](core/README.md)를 대체하지 않는다. 기존 IND/CR/CT/CW 요구사항과 출시 게이트를 유지하고, 수학적 경쟁력 및 성능 연구의 우선순위와 추가 합격 기준을 정의한다. 모든 신규 성능 수치, 일정, 데이터 규모 및 목표 점수는 **계획값**이며 실측 또는 달성 보고가 아니다.

## 1. 목표와 현재 상태

Dexted의 정체성은 실시간 오디오 처리 엔진이 아닌, 표현된 DSP 계수 및 명시적인 행렬 모델에 대한 고성능 수학 검증 엔진이다.

| 평가 분야 | 현재 정성 평가 | 목표 |
|---|---:|---:|
| 핵심 수학 알고리즘 | 8.5 | 9.9 |
| 알고리즘 독자적 경쟁력 | 5.5 | 9.8 |
| 정확성과 검증 | 7.5 | 9.9 |
| 연산 성능 | 6.0 | 9.7 |
| 메모리 효율성 | 5.5 | 9.5 |
| 수치적 안정성 | 7.0 | 9.8 |
| 소프트웨어 아키텍처 | 7.5 | 9.7 |
| 산업 환경 적용성 | 3.5 | 9.5 |
| 패키징 및 생태계 | 5.0 | 9.5 |

기존 종합 평가 6.4/10은 소스 및 공개 증거에 대한 정성적 판단이지 공식 점수가 아니다. 9.5/10 이상은 제10절의 증거 기반 배점 및 필수 게이트로만 판정한다.

### 현재 기준선

- Python: FP32/FP64 표현 계수, 정수 Jury 및 이차다항식 판정, SOS Bernstein 증명, 유리수 증명서 검사.
- C++20: FP32 predicate와 C ABI. Native FP64, portable proof 생성 및 독립 native checker는 미완료.
- 정확한 biquad cosine 피크 구간, SOS 이득 구간. 엄밀한 Hz 변환 및 전체 SOS 피크 위치는 미완료.
- 1~32 SOS 입력 지원. 기존 산업용 SLO 범위와 extended 범위를 구분한다.
- 2026-10-08 경쟁 벤치마크: 9개 합성 케이스, SciPy와 python-control 단순 sampling 대비 증명서의 가치 입증. 1,200개 synthetic catalog의 oracle-only 실행과 64개 실제 producer 대조를 구별한다.
- 2026-11-29 numerical comparison pilot ([커밋](https://github.com/dextune/dexted-dsp/commit/4ff810a9f03b206b27c7d9debcfcbe87246f28b3)): 9개 합성 사례, 각 30회 warm trial. SLICOT AB13DD 0.140ms, SciPy 1,024 grid 0.179ms, Dexted certify+reverify 0.681ms, SciPy 65,537 grid 2.911ms, dense+local 3.828ms (케이스 p50의 중앙값). SLICOT과 고밀도 방식도 의도적으로 구성한 hidden peak를 발견했다. 비교군의 출력 계약이 다르고 SLICOT 준비 비용 등은 제외되었으므로 보편적 속도 우위를 의미하지 않는다.
- nightly 50,000개 생성 입력은 주로 고정 시드 biquad differential이다. 외부 검토, 현장 계수, independent reproduction, 실제 제품 채택은 별도의 미완료 게이트다.

참조: [구현 상태](../product/implementation-status.md), [기존 성능 계약](core/06_RESOURCES_AND_PERFORMANCE.md), [competitive protocol](../../benchmarks/competitive/README.md). 현재 코드의 정확한 release baseline SHA는 G0에서 재확인하고 동결한다.

## 2. 수학 원론 및 두 개의 개발 트랙

| 방법 | 현재 상태 | 발전 방향 |
|---|---|---|
| Jury stability criterion | 구현 | 정확한 안정성 여유 및 빠른 정수 경로 |
| Exact quadratic positivity | 구현 | 고정폭 fast path와 정확 fallback |
| Bernstein subdivision | 구현 | factorized adaptive proof 및 공유 트리 |
| Exact rational arithmetic | 구현 | 정규화, 스케일 추적, 백엔드 최적화 |
| Polynomial root isolation | biquad 일부 | SOS Sturm/subresultant, 정확 경계 판정 |
| Complete Crouzeix inequality | 조건부 연구 | 수치 범위 및 matrix-polynomial 검증 엔진 |

**Track A: Exact Algebraic DSP.** 기존 SISO IIR/SOS 검증을 더 적은 연산, 메모리, proof bytes로 수행하는 제품 코어.

**Track B: Crouzeix-based DSP.** 적용 조건이 명확한 비정규 행렬, 공통 기반 행렬 다항식 및 상태 전이의 엄밀한 norm/오차 상계를 검증하는 별도 연구 엔진.

두 트랙은 의존성을 분리한다. Track B 연구 실패가 Track A의 기존 수학 보장을 약화시켜서는 안 된다. 기존 정리는 Dexted가 새로 발명한 것으로 주장하지 않는다. 연구 기여는 알고리즘 설계, 정확한 구현, 증명 및 독립 측정으로 판단한다.

## 3. Track A — Exact Algebraic Engine

### 3.1 수학적 계약과 불변조건

정규화된 실수 계수 biquad에서 c = cos(ω)라 두면 numerator 및 denominator의 squared magnitude는 각각 이차다항식 N_j(c), D_j(c)이다. 모든 section의 Schur 안정성에 따라 D_j(c) > 0이다.

$$
Q(c)=\gamma^2\prod_{j=1}^{m}D_j(c)-\prod_{j=1}^{m}N_j(c)
$$

$$
\sup_{\omega}|H(e^{i\omega})|<\gamma
\iff Q(c)>0\quad\forall c\in[-1,1].
$$

정확한 표현 계수, 원래 section의 안정성, 엄격한 부등식, endpoint 및 중근을 보존한다. 연산이 끝나지 않거나 검증하지 못한 결과는 UNKNOWN이다. 수치 추정은 proof가 아니며, 수치적 후보를 사용하더라도 최종 판정은 엄밀하게 재검증한다.

### 3.2 A01~A03: 정확 연산 및 factorized polynomial 엔진

| ID | 구현 | 성능 가설 및 합격 기준 |
|---|---|---|
| A01 | checked 64/128-bit fast path, overflow 전 arbitrary precision fallback, 공통 양의 인수 및 scale 정규화 | exact reference와 모든 결과 일치; bit growth, allocation, fallback rate 기록 |
| A02 | numerator/denominator factor 보존, 구간 상하한, 필요 시 balanced product tree로 전개 | 무조건 전개하는 baseline 대비 해당 cohort의 bit operations 및 peak RSS 감소 |
| A03 | immutable prepared filter, N/D 캐싱, incremental product tree, threshold batch | 변경되지 않은 subtree 재사용; 1개 section 변경 및 threshold sweep에서 full rebuild 대비 개선 |

Balanced tree에서는 한 section의 변경 시 root까지 O(log m)개의 **노드**를 갱신한다. 이는 다항식 곱 자체의 산술 비용이 O(log m)이라는 주장이 아니다. 작은 m에서는 순차 곱이 더 빠를 수 있으므로 crossover를 측정한다.

- 다항식은 primitive integer 표현과 별도 정확한 scale로 관리한다. 양의 공통 배율만 제거하며 threshold와 상대 scale을 잃지 않는다.
- C++ fixed-width 경로는 signed overflow/UB 없이 사전 검사한다. 임의 입력에서 exact fallback과 동치여야 한다.
- Boost cpp_int, GMP, FLINT 등을 동일 workload에서 비교한다. 라이선스와 빌드 비용 검토 후 선택하며 어느 백엔드도 성능을 사전 보장하지 않는다.
- 준비 객체는 계수 정밀도, 순서, bit identity, 지원 모델을 키로 사용한다. mutation 후 stale proof를 재사용하지 않는다.

### 3.3 A04~A05: Hybrid Mathematical Solver

1. 정확한 Jury와 이차다항식 판정을 single-biquad fast path로 사용한다.
2. 전체 전개 이전 factorized interval arithmetic으로 충분한 구간 증명을 시도한다. 분모 하한이 0 이하라면 나누지 않고 세분화한다.
3. 불충분한 구간에 대해 정규화된 Bernstein/de Casteljau subdivision을 실행한다.
4. exact nonpositive endpoint 또는 rational witness를 얻으면 FAIL을 증명한다.
5. 경계값, 접점, 중근, 큰 subdivision tree에는 Sturm/subresultant exact root-count fallback을 사용한다.
6. 계산 자원 부족 또는 검증 미완료 시 UNKNOWN으로 종료한다.

Sturm fallback은 Q의 identically-zero 사례와 양 끝점 근을 먼저 판정하고, 내부의 distinct real root count를 확인한다. 근이 없고 정확한 내부 점의 부호가 양수일 때만 전체 strict positivity를 확정한다. 근이 있으면 strict positivity 위반이다. 실수 근의 존재 증명 및 root isolation certificate도 검사 가능하게 만든다.

- 수치 peak/SLICOT 결과는 탐색 순서의 hint로만 쓴다. 최종 판단을 맡기지 않는다.
- Bernstein mixed sign 자체는 실패 증거가 아니다.
- 충분한 계산 자원이 주어진 지원 다항식 범위에서 완결적인 판정을 목표로 한다. 실제 제한 예산에서의 UNKNOWN은 별도로 측정한다.
- 1~32 SOS, f32/f64, 부호, repeated roots, exact equality, pole cancellation, 매우 작은 양의 gap을 test matrix에 포함한다.

### 3.4 A06~A08: Proof Engine 및 Native SDK

| 기능 | 요구사항 |
|---|---|
| Compact certificate | 공통 경로 및 interval cover 압축; canonical encoding; bytes와 검사 비용 측정 |
| Shared proof tree | 독립 checker가 cover 및 정수 연산을 직접 검사하고 중복 변환을 줄임 |
| Rejection certificate | 불안정 Jury witness, nonpositive point 또는 정확한 root-count witness |
| Incremental proof | 변경 후 input digest와 영향 범위 검증; 이전 인증의 무조건 재사용 금지 |
| Independent native verifier | producer와 독립된 검증 코드, Python Fraction 및 독립 oracle과 교차 검증 |
| FP32/FP64 native | 동일한 IEEE 표현 계수/threshold 해석 및 C ABI 오류 계약 |
| Versioned format | v1/v2 compatibility 및 새 schema의 migration fixtures |

Proof generator와 checker의 공통 arithmetic primitives는 검토 대상으로 남긴다. 동일 구현을 이름만 바꿔 독립 oracle로 간주하지 않는다. Legacy verifier가 받아들이던 정당한 증명서는 regression corpus에 넣고, 잘못된 메타데이터나 위조 cover는 fail-closed한다.

### 3.5 A09~A11: 실질적인 DSP 응용 확장

- **A09 Certified Frequency Mask (P1):** passband ripple, stopband attenuation, 특정 대역의 상/하한. Cosine domain의 directed endpoint enclosure와 엄격/비엄격 비교 계약을 명시하고 검증한다.
- **A10 Certified SOS Peak Localization (P1):** R=N/D의 stationary polynomial N'D-ND'를 exact root isolation한다. 양 끝점, flat response, ties, repeated roots를 포함한다. MPFR/엄밀한 ball arithmetic으로 Hz outward enclosure를 제공한다. 실제 tolerance 미달은 partial로 표시한다.
- **A11 Robust Quantization Verification (P1):** 설계 계수와 배포 표현 계수의 정확한 비교, quantization box의 강건 안정성/이득 상계 연구. Q15/Q31 등의 계수 모델과 accumulator overflow/roundoff를 서로 다른 보장으로 유지한다.

상세 수학 계약은 [기존 코어 증명](../research/proofs/cascade.md)과 [확장 및 roundoff 설계](core/10_EXTENSIONS_AND_ROUNDOFF.md)를 따른다.

## 4. Track B — Crouzeix-based Matrix DSP

### 4.1 정리, 적용 조건 및 검증 상태

Crouzeix–Palencia의 공개 결과는 complete spectral-set constant K=1+sqrt(2)를 제공한다. 저장소에 고정된 OpenAI 수학 preprint는 complete constant K=2를 주장한다. 이 계획에서 신규 상수 2는 해당 theorem statement, 가정, 버전, Lean 형식화 artifact의 axiom/trust dependencies 및 독립 proof check를 확인한 뒤에만 제품 주장에 사용한다. 공개 형식화의 존재 여부 및 커널 검증 성공은 이 문서 저장 행위만으로 입증되지 않는다. 기존 상수와도 동일 알고리즘을 검증한다.

행렬 A 및 matrix-valued polynomial P(z)=Σ B_k z^k에 대해 complete formulation은 P[A]=Σ A^k⊗B_k이며 다음 형태의 bound를 사용한다.

$$
\|P[A]\|_2\le K \max_{z\in W(A)}\|P(z)\|_2.
$$

동일 W(A) 및 symbol bound에서 K가 1+sqrt(2)에서 2로 줄면 이론적 상계 계수는 17.16% 작아진다. 실제 오차, wall time 또는 최대 안정 영역이 그만큼 개선된다는 뜻은 아니다. 일반 rational transfer function, time-varying A, arbitrary noncommuting bases를 별도 증명 없이 이 계약에 포함하지 않는다.

출처: [Dexted 조건부 증명](../research/proofs/crouzeix.md), [adapter design note](../research/design-notes/openai-math-adapter.md), [pinned source map](../research/openai-math/REFERENCES.md), [Crouzeix–Palencia paper](https://arxiv.org/abs/1702.00668), [pinned OpenAI manuscript](https://github.com/openai/math/blob/adc7f1241b42e322a6451854ab7e4b4c146bf78a/preprints/A-direct-proof-of-the-complete-Crouzeix-inequality-September-26-2026/build/main.tex).

### 4.2 B01: Certified Numerical Range Engine (P0)

$$
h_A(\theta)=\lambda_{\max}\left(\frac{e^{-i\theta}A+e^{i\theta}A^*}{2}\right).
$$

방향별 Hermitian support 상계를 독립적으로 증명하여 W(A)를 포함하는 convex half-plane intersection을 생성한다.

- 처음에는 작은 real/complex represented matrices와 고정 차원 profile을 사용한다.
- 정확한 rational support directions 또는 엄밀한 삼각함수 enclosure를 사용한다.
- Hermitian positive semidefinite test, exact/interval LDL* 및 verified eigenvalue upper bound를 비교한다.
- polygon, disk, ellipse enclosure 중 계산 비용과 tightness가 유리한 방식을 선택한다.
- 방향을 적응적으로 추가하고 인증 상계와 실제 샘플 추정치의 차이를 기록한다.
- proof에는 방향, support 상계, 근거, 외접 영역, input identity 및 precision을 포함한다. 샘플링만 한 polygon은 proof가 아니다.

### 4.3 B02~B04: Matrix Polynomial, Symbol Bound, Crouzeix Engine (P0)

- **B02:** exact matrix coefficient binding, Horner/Paterson–Stockmeyer 등 polynomial evaluation 비교; common base의 Kronecker order 및 비가환 coefficient 순서 보존.
- **B03:** 인증된 numerical-range outer enclosure 위에서 max norm bound. Adaptive complex interval/ball subdivision, verified singular-value/norm upper bounds, 적절한 maximum principle 등 적용 조건을 각각 증명한다.
- **B04:** theorem version과 K를 proof에 바인딩하고 B01/B03 proof를 독립 검증한다. 일반 polynomial과 complete matrix-valued polynomial의 타입 및 차원을 구별한다.
- Arb/FLINT 등 엄밀한 연산 백엔드는 후보이며 기존 exact reference 및 별도 verified arithmetic과 교차 검사한다.

후보 API: certify_numerical_range(A, limits), bound_matrix_symbol(P, domain, limits), certify_matrix_polynomial(A, P, gamma, theorem, limits), verify_matrix_certificate(proof, expected_A, expected_P, policy). 반환은 인증 범위, 상계, 방법, 자원 상태, proof 및 미충족 가정을 제공한다. API 명칭은 구현 전 확정할 제안이다.

### 4.4 B05: Transient Response Analyzer (P1)

예시:

$$
A=\begin{pmatrix}0.5&0.9\\0&0.5\end{pmatrix}.
$$

고윳값은 0.5, 2-norm은 약 1.12268, numerical radius는 0.95이다. K=2가 해당 모델에 검증되어 적용될 경우,

$$
\|A^k\|_2\le 2(0.95)^k.
$$

단순 반복 norm bound인 1.12268^k와 달리 감쇠하는 충분 상계를 얻는다. 하지만 직접 행렬 거듭제곱, 적절한 Lyapunov 가중 norm, 더 좋은 numerical-radius 전용 bound보다 유리하다는 증명은 아니다. 안정한 행렬에서도 W(A)가 단위원을 벗어날 수 있으므로 Crouzeix 방식의 applicability/coverage를 전체 입력 모집단에서 측정한다.

대상: 고정 비정규 상태 전이, finite-horizon transient, 명시적인 DSP realization의 내부 상태 증가. 입력이 강제되는 상태 방정식에는 입력 항과 초기 조건을 별도로 포함한다.

### 4.5 B06: Perturbation Robustness Analyzer (P1)

고정 공통 A 위에서 H_t=P_t[A], 모든 symbol의 상계가 q<1이고 상대 교란 e_t가 다음 조건을 만족할 때,

$$
\|e_t(x)\|\le\epsilon\|x\|,
\qquad
\|x_T\|\le K(q+K\epsilon)^T\|x_0\|.
$$

충분 감쇠 조건은 ε<(1-q)/K이다. 동일한 q에서 K=2를 정당하게 사용하면 K=1+sqrt(2) 대비 충분 교란 반경은 약 20.71% 증가한다. 실제 최대 안정 반경에 대한 주장이 아니다.

- common-base/time-sequence assumption과 q의 증명은 필수다.
- 독립 tensor axis에 대한 K^r 증가, normal axis의 K=1 처리도 별도 조건으로 검증한다.
- Lyapunov, weighted norm, direct powers, verified SVD 및 relevant existing bounds와 비교한다.

### 4.6 B07~B08: Runtime Roundoff 및 Matrix Filter (P1/P2)

B07은 DF1/DF2/DF2T의 명시적인 명령 순서, initial state/input set, FMA, rounding, FTZ/DAZ, saturation 여부를 모델에 바인딩한다. local error bound와 invariant/finite-horizon state enclosure를 각각 검증한다. 주파수 최대 이득을 arbitrary time-domain amplitude/clipping safety로 해석하지 않는다.

B08은 admissible matrix-valued polynomial과 지원되는 matrix DSP 구조에 한정한다. 일반 MIMO H∞, 임의 nonlinear/adaptive filter, DNN, 실시간 기능 안전 인증은 별도 연구 과제다.

### 4.7 Track B 중단 및 승격 기준

- 정리 검증/가정 확인, numerical range와 symbol enclosure proof, 독립 checker 중 하나라도 실패하면 연구 상태를 유지한다.
- 직접 SVD, verified power, Lyapunov 등 강한 baseline에 비해 상계가 더 느슨하고 계산도 느리면 기능 이름만으로 경쟁력을 주장하지 않는다.
- preregistered target cohort에서 더 타이트한 상계 또는 같은 수준의 엄밀한 결과를 더 적은 비용으로 제공하는 재현 사례를 확보한다. 전체 coverage와 불리한 사례도 공개한다.
- 실용적 개선 사례와 외부 수학 검토가 없으면 9.5+ 평가의 Track B 배점을 통과하지 못한다. Track A의 독립 제품 릴리즈는 별도 게이트로 가능하다.

## 5. 차별적인 성능 목표

### 5.1 상대 개선 (목표, 미측정)

| 항목 | 목표 |
|---|---:|
| 기존 Dexted 대비 동일 verified pipeline latency | 3~10배 향상 |
| SymPy 정확 연산 대비 동등한 엄밀 판정 | 5배 이상 향상 |
| SLICOT 수치 추정 대비 일반 저차 필터 | 동등하거나 빠른 verified latency 지향 |
| 반복 filter/threshold 검증 | 10배 이상 |
| proof 재검증 | 기존 대비 3배 이상 |
| peak RSS | 기존 대비 50% 감소 |
| 평균 proof bytes (동등한 검증 계약) | 최소 20% 감소, 40% 이상 권장 |
| 8코어 batch throughput | 단일 코어 대비 5배 이상 |
| ordinary UNKNOWN | 0.01% 이하 |
| exact oracle 대비 거짓 승인/거부 | 평가 모집단에서 0건 |

SLICOT의 수치적 estimate와 Dexted의 proof pipeline은 동등한 산출물이 아니다. 서로 다른 계약의 비용과 품질을 별도로 표시한다. 같은 proof/정확 판정 계약이 있는 비교군을 성능 우위의 핵심 기준으로 사용한다. 목표를 맞추기 위해 verifier, error path, slow cases, required serialization을 제외하지 않는다.

**2026-11-29 목표 개정 — proof bytes.** 70% 감소는 과거 동결 실험의 stretch 목표로만 보존하며 필수 조건에서 제외한다. 최소 20% 감소를 합격 검토 기준으로, 40% 이상을 권장 성능 목표로 한다. 40% 초과 성과도 그대로 보고한다. 동일한 증명 정보·입력 바인딩·검증 정확성·오류/UNKNOWN 처리·크기 제한을 보존하고, framing을 포함한 전체 wire bytes의 합계 비율로 평가한다. 먼저 기존 공개 Dexted canonical JSON과 비교하고, 별도로 동등한 계약을 제공하는 공개 증명서 구현 및 표준 codec을 가능한 경우 강한 비교군으로 고정한다. 공개 비교군에 동등한 산출물이 없으면 그 사실을 기록하며, JSON 대비 절감만으로 외부 우위라고 주장하지 않는다. 압축/해제/독립 검증의 p50/p95/p99와 RSS를 함께 보고하고, 기존 운영 SLO를 위반하지 않는지 검토한다. 압축은 선택 경로로 유지한다. 이미 측정한 pilot의 70% 미달 판정 및 원자료는 수정하지 않으며, 향후 독립 재현·대표 holdout에서 개정 기준을 검증한다. 수학적 정확성, 검증 보안, M0–M7 및 기타 성능 목표는 변경하지 않는다.

### 5.2 절대 Native verified pipeline 목표

| SOS 수 | ordinary p95 (ms) |
|---:|---:|
| 1 | 0.05 |
| 2 | 0.10 |
| 4 | 0.50 |
| 8 | 2 |
| 16 | 10 |
| 32 | 50 |

모두 도전적인 stretch 목표다. G0에서 지정 host, precision, cohort, request boundary를 고정하고 기존 SLO와 별도로 측정한다. prepared warm path의 producer+proof+independent verifier를 포함한다. cold start, parser, optional peak inspection, I/O, worker supervision은 별도 및 end-to-end 모두 보고한다. FP32/FP64 및 high-Q/near-equality/adversarial cohort를 합산해 숨기지 않는다.

### 5.3 비교군 및 실험 설계

| 도구 | 비교 목적 |
|---|---|
| SciPy freqz_sos | sampled response, accuracy/cost |
| dense+adaptive/local search | 강한 numerical baseline |
| SLICOT AB13DD | numerical norm estimation |
| SymPy | exact rational root-count |
| FLINT | exact polynomial 및 root algorithms |
| Arb/MPFR 계열 | rigorous interval/ball bounds |
| 기존 Dexted Python/C++ | regression 및 개선 attribution |
| verified SVD, direct powers, Lyapunov | Track B norm/robustness bound |

각 최적화를 개별 ablation으로 측정한다: fixed-width, factorization, product tree, caching, normalization, hybrid fallback, compact proof 및 checker 최적화. end-to-end speedup의 기여도를 보고하고, p95 개선과 동시에 p99/RSS/UNKNOWN이 악화되는 경우 원인을 분석한다.

- 최소 30 untrimmed warm observations/case/method, 별도 cold run 및 isolated RSS.
- fixed input hex, threshold, CPU/OS, compiler/flags, library versions, threads, source SHA, fixture digest, random seeds 기록.
- family/section/precision별 p50/p95/p99, proof bytes, nodes, arithmetic bit width, fallback rate, throughput, false accept/reject, UNKNOWN, timeout, oracle unresolved, not-run.
- timeout 및 오류도 ledger에 남긴다. 실패한 케이스를 삭제하거나 순위를 유리하게 바꾸지 않는다.
- Intel x86-64, AMD x86-64, ARM64 세 장비군에서 재현. 공유 VM과 고정 dedicated host 측정 구분.
- 실제 입력 기준 holdout을 lock하고 실험 결과로 튜닝하지 않는다. 반복 측정 수는 고유 독립 사례 수가 아니다.
- Track B는 bound tightness, proof coverage, preparation cost, amortized reuse, end-to-end time 및 bound/certification uncertainty를 비교한다.

## 6. 구현 Backlog 및 의존성

| ID | 우선순위 | 작업 | 선행 |
|---|---|---|---|
| A01 | P0 | Adaptive Exact Arithmetic | G0 |
| A02 | P0 | Factorized Polynomial Engine | A01 |
| A03 | P0 | Incremental Product Tree | A01,A02 |
| A04 | P0 | Optimized Bernstein Solver | A01,A02 |
| A05 | P0 | Sturm–Subresultant Solver | A01,A02 |
| A06 | P0 | Compact Certificate Engine | A04,A05 |
| A07 | P0 | Independent Native Verifier | A06 |
| A08 | P0 | FP32/FP64 Native Engine | A01,A04,A05,A07 |
| A09 | P1 | Certified Frequency Mask | A05,A06 |
| A10 | P1 | Certified SOS Peak Localization | A05,A06 |
| A11 | P1 | Robust Quantization Verification | A09,A10 |
| B01 | P0 research | Certified Numerical Range | G0/theorem review |
| B02 | P0 research | Matrix Polynomial Engine | G0 |
| B03 | P0 research | Certified Symbol Bound | B01,B02 |
| B04 | P0 research | Complete Crouzeix Engine | B01,B02,B03/theorem gate |
| B05 | P1 | Transient Response Analyzer | B04 |
| B06 | P1 | Perturbation Robustness Analyzer | B04,B05 |
| B07 | P1 | Runtime Roundoff Analyzer | A11,B05,B06 |
| B08 | P2 | Matrix Filter Verification | B04, separate scope approval |

추가 운영 P0: CLI와 hardened parser 통합, byte-bound input 읽기, duplicate-key 거절, immutable input snapshot, proof metadata 검증, worker timeout/RSS, artifact hash 및 policy, atomic release/TOCTOU, error-code type safety. 현행 schema와 ABI 호환성 테스트를 유지한다.

## 7. 목표 아키텍처

논리적 모듈 구조이며 기존 repo 경로 일괄 이동 지시가 아니다.

    core/
      exact_arithmetic/ polynomial/ bernstein/ sturm/ interval/
    verification/
      stability/ gain/ frequency_mask/ quantization/ certificate/
    matrix/
      numerical_range/ polynomial/ symbol_bound/ crouzeix/
      transient/ robustness/
    runtime/
      state_space/ roundoff/ supervised_worker/
    native/ python/ integrations/ benchmarks/ validation/

Python은 투명한 reference 구현과 연구 검증을 담당한다. C++20은 고성능 구현 및 native SDK를 담당한다. 최적화된 producer와 독립 consumer를 분리하고 기존 CMake 및 Python layout에 맞추어 점진적으로 도입한다. matrix research는 experimental namespace 및 별도 proof schema로 유지한다.

실제 제품 파이프라인: design → 명시적 quantization → 실제 계수 추출 → mathematical proof → independent verification → deployment artifact/policy binding → 배포 직전 byte hash 재검증.

CLI에서 UNKNOWN, timeout, invalid input, unsupported, internal error는 항상 승인 실패다. 기본 worker의 시간/RSS 정책은 기존 [산업용 자원 계약](core/06_RESOURCES_AND_PERFORMANCE.md)을 유지하며 기본/extended profile을 구분한다.

## 8. 검증 및 실사용 증거

| 항목 | 목표 |
|---|---:|
| 고유 합성 및 적대적 수학 사례 | 100,000+ |
| 누적 fuzz 입력 | 1,000,000+ |
| 권한 및 lineage 확인된 실제 DSP 계수 | 5,000+ |
| 실제 자료 frozen holdout | 최소 1,000 |
| 독립 외부 프로젝트 | 3+ |
| 독립 장비군 | 3+ |
| worker soak | 24h ×3, release 전 72h ×1 |
| 외부 사용성 평가 | 10명 중 최소 9명이 15분 내 검증 성공/실패 해석 |

기존 100,000 synthetic 계획을 보존하고 real export 목표를 5,000으로 상향 제안한다. 합성 사례를 실제 제품 자료로 분류하지 않는다. 100,000/1,000,000 사례 모두에 같은 수준의 oracle 실행이 완료됐다고 주장하지 말고 oracle-covered/uncertain/non-executed 수를 보고한다. Track A/B의 실제 corpus는 모델에 따라 별도 stratification을 갖는다.

- Exact rational, symbolic oracle, interval oracle, adversarial mutation, FP32/FP64 native/Python differential.
- fixed seeds의 regression 외에도 rotating seeds, shrunk counterexample, sanitizers, parser/native fuzz 및 metamorphic properties.
- Lean은 명시된 수학 명제의 형식화 및 kernel check에 사용 가능하며 실행 코드 전체가 형식 검증되었다고 자동 간주하지 않는다.
- 수학 전문가가 독립적으로 proof obligation과 witness checker를 검토한다.
- 실제 신호 장시간 처리와 worker 벽시계 soak는 별도 증거다. 기존 24 record/76 record-hours/192 streaming cases 및 608 filter-hours 코어 연결 계획을 유지한다.
- SciPy, CamillaDSP, JUCE/CMSIS-DSP를 우선 실제 integration 후보로 선택한다. 지원 모델 밖의 graph, coefficient convention, runtime rounding을 자동 인증하지 않는다.
- 자체 demo 3개는 독립 외부 adoption 3개가 아니다. 외부 프로젝트의 재현 가능한 build/CI artifact, 사용자 검토 및 실제 도입 기록을 확보한다.

## 9. 24주 집중 개발 일정

일정은 병렬 개발 기준의 제안이며 연구 성공이나 외부 검토 완료 시점 보장이 아니다.

| 작업 | 주차 | 산출물 |
|---|---|---|
| 수학 명세 및 baseline | 1~2 | theorem obligations, frozen benchmark protocol, SHA |
| 정확 연산 엔진 | 2~6 | A01~A03, bit/alloc ablation |
| Hybrid Solver | 4~9 | A04~A05, boundary completeness |
| Native Proof Engine | 6~11 | A06~A08, portable proof |
| Numerical Range Engine | 5~10 | B01/B02, certified enclosure |
| Crouzeix Engine | 9~15 | B03/B04, independent theorem gate |
| Robustness/Transient | 13~19 | B05~B07, controlled models |
| 대규모 검증 및 최적화 | 8~22 | frozen corpus, differential, perf, soak |
| 외부 프로젝트 적용 | 16~23 | integrations 및 independent users |
| 독립 감사 및 RC | 21~24 | audited proofs, release candidate, distribution |

| Phase | 목표 | 목표 성숙도(제안) |
|---|---|---:|
| 1 | 수학 명세와 성능 기준선 | 7.0 |
| 2 | Exact Algebraic Engine | 8.0 |
| 3 | Native Hybrid Solver | 8.5 |
| 4 | 검증된 Crouzeix 실행 엔진 | 9.0 |
| 5 | 대규모 성능·정확성·적용 검증 | 9.3 |
| 6 | 외부 감사 및 출시 | 9.5+ |

개발 노력을 수학 엔진/알고리즘/성능/정확성 80%, 외부 연동과 제품화 20%로 배분하는 것을 초기 방향으로 한다. 기존 산업용 plan의 운영 및 보안 필수 작업을 삭제하는 근거가 아니다.

## 10. 9.5+ 최종 평가와 강제 게이트

| 평가 분야 | 배점 |
|---|---:|
| 수학적 정확성 및 증명 | 25 |
| 차별적인 연산 성능 | 20 |
| Crouzeix 기반 실질적인 기술 성과 | 15 |
| 증명서 생성 및 독립 검증 | 10 |
| 메모리·보안·장시간 안정성 | 10 |
| 실제 프로젝트 적용 및 사용자 평가 | 10 |
| API·배포·문서·재현성 | 10 |
| 총계 | 100 |

**95점 이상 및 필수 게이트 전부 통과**를 동시에 요구한다. 정성 점수의 평균이나 문서 수로 승인하지 않는다.

| Gate | 합격 조건 | 필요 증거 |
|---|---|---|
| M0 Baseline | 실험 전 corpus, 비교 계약, theorem version, host 동결 | baseline manifest, source SHA, protocol |
| M1 Soundness | 평가 모집단 false accept/reject 0, UNKNOWN 승인 0, strict equality 검증 | exact oracle ledger, independent reviewer report |
| M2 Core competitiveness | 제5절 핵심 비교 및 성능 목표를 독립적으로 검토, 유의미한 same-contract 개선 | raw samples, ablation, holdout, comparison report |
| M3 Proof | PASS proof 100% 재검증, tamper corpus 차단, native 및 legacy compatibility | checker results, schema fixtures, security tests |
| M4 Matrix | theorem/assumptions/proof 검증 및 강한 baseline 대비 실질 이점 | pinned theorem artifact, verified enclosure, complete benchmark and external math review |
| M5 Resources | hard limits 및 fail-closed, RSS/soak/오류 주입 | supervisor tests, sanitizer/fuzz/soak ledger |
| M6 Adoption | 실제 외부 프로젝트 ≥3, 외부 사용성 및 현장 자료 | 독립 integration artifact 및 사용자 평가 |
| M7 Release | 공식 패키지, reproducible build provenance, SBOM, 안정 API | clean-install matrix, approved release artifacts |

정확성 결함 1건이라도 발견되면 출시를 차단한다. 비교 결과가 부정적이거나 수학적 범위를 벗어나면 실험을 중단/축소한다. Track B는 단지 정리를 API에 붙였다고 15점을 부여하지 않는다. 실제 유효한 개선 증거와 독립 검토가 있어야 한다. 외부 승인·데이터·권한 부족은 BLOCKED이며 자체 AI 리뷰가 대체할 수 없다.

각 영역의 세부 점수는 G0에서 미리 정의하고, 측정 evidence ID, reviewer, 대상 SHA를 붙인다. 증거 없는 항목은 평가되지 않은 상태로 남긴다. 기존 산업용 G0~G7도 통과해야 한다.

## 11. 실행 및 보고 규칙

- 작업은 baseline freeze → 수학 불변조건/반례 → reference 구현 → 최적화 → oracle differential → 독립 checker → benchmark → release gate 순서로 진행한다.
- 각 PR은 가설, 대상 work ID, 적용 조건, 알고리즘 복잡도(산술 횟수와 bit complexity 구분), before/after raw measurements, 회귀 결과 및 known limits를 기록한다.
- 먼저 A01/A02/A04/A05의 실측 병목을 확인하고 단위 최적화/ablation을 수행한다. 동시에 B01의 정확한 support enclosure 및 B04 theorem audit를 진행한다.
- 역사적 benchmark와 validation artifacts를 수정하지 않는다. 새 실행은 새 경로, 버전, SHA 및 입력 digest를 사용한다.
- 증명서가 승인한 것은 모델에 대한 수학 주장이지 실제 기기 안전 또는 음질 향상이 아니다.
- 상태는 PLANNED → IMPLEMENTED → EXECUTED → EXTERNALLY_REPRODUCED → APPROVED로 분리한다.

### 최종 포지셔닝

**DEXTED DSP — High-Performance Mathematically Verified DSP**

Exact Computing, High Performance, Provable Reliability, 그리고 적용 조건을 엄격히 정의한 Matrix Intelligence를 하나의 라이브러리에서 제공한다. 수학적 원리를 활용해 같은 엄밀한 결과를 더 효율적으로 산출하거나, 기존 수치적 방법이 제공하지 못하는 검증 가능성을 실제로 입증하는 것이 핵심이다.

---

이 문서는 2026-11-29 기술 평가 및 9.5+ 개발 로드맵의 저장본이다. 신규 알고리즘 구현, 성능 목표 달성, Lean 커널 실행, 정식 출시 및 외부 감사 완료를 보고하는 문서가 아니다.
