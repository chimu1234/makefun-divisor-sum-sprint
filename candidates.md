# Candidates and benchmarks

Bounty shape (from the official kit): `main.py`, Python 3.13, standard
library only, reads `/input/<id>.in` (N then N integers, 1 <= N <= 128,
2 <= X <= 2^62 - 1), writes sigma(X) — the sum of all positive divisors —
one line per X to `/output/<id>.out`. Each test caps at 1.4 s wall;
passing entries are ranked by least CPU time net of a do-nothing control.
Hidden tests hold only a few hardest numbers per test (about 7 with two
prime factors above 2^28), plus primes, smooth numbers, prime powers,
squares, strong pseudoprimes and Carmichael numbers.

A sieve up to max X is impossible at 2^62 and numpy is outside the
standard-library gate, so every candidate is per-query factorisation.
Measured on the build machine (Python 3.12, shared CPU; the grader runs
Python 3.13 on one CPU, so absolute times differ, ordering is the signal).
Chris was unavailable for a judge pick, so the top candidate below was
taken; 3 paid places means one compact round (quality-guide AC/AH:
brief anchor verbatim in the title, measured proof after it).

## Round 1: factorisation skeletons (best of 5, ms)

| candidate | p1-practice (49) | p2-full (128) | ex2-edges (23) |
| --- | ---: | ---: | ---: |
| A reference-style: trial primes <1000, MR 7 bases, Brent gcd-128 | 220 | 232 | 204 |
| B primorial gcd (primes <=100), square split, Brent gcd-128 | 145 | 221 | 158 |
| C primorial <=47 variant | 147 | 218 | 145 |
| D primorial <=1000 variant | 146 | 220 | 144 |
| E Brent gcd every 256 | 146 | 229 | 146 |
| F Brent gcd every 512 | 154 | 225 | 145 |
| G Brent gcd every 64 | 144 | 219 | 149 |
| H no small-factor strip at all | 151 | 259 | 145 |
| I trial division primes <=100 in a Python loop | 145 | 227 | 145 |

All correct on all four kit examples. The square split is the big win
(ex2 holds squares of primes near 2^31); primorial gcd in C beats a
Python trial-division loop; gcd batch 128 is as good as any.

## Round 2: rho inner loop and packing (16 generated 31-bit semiprimes)

| candidate | avg ms per semiprime |
| --- | ---: |
| Brent gcd-128 (kept) | 54 |
| Brent gcd-256 | 58 |
| Brent gcd-64 | 68 |
| Brent, inner loop unrolled x4 | 63 |
| Brent, q accumulated without mod | 70 |
| Teleporting (Floyd-style checkpoint) Brent | 86 |
| CRT-packed Brent, 2-16 cores per modulus | no gain on kit cases (big-int mod eats the sharing) |

## Round 3: Pollard p-1 stage before rho

One built-in `pow(2, M, n)` with M = product of p^e <= B is C-speed
exponentiation; it splits n whenever some prime factor p has B-smooth
p - 1. On 40 generated semiprimes per row:

| B | 31-bit factors found | cost/core | 28-bit factors found | cost/core |
| --- | ---: | ---: | ---: | ---: |
| 500 | 2/40 | 0.34 ms | 4/40 | 0.28 ms |
| 1000 | 2/40 (+1 both) | 0.83 ms | 8/40 (+2) | 0.60 ms |
| 2000 | 6/40 (+1) | 1.32 ms | 8/40 (+4) | 1.09 ms |
| 3000 | 10/40 (+1) | 2.00 ms | 12/40 (+5) | 1.63 ms |

Packing four cores into one modulus for this stage drops the per-core
cost (B=2000: 1.38 ms alone, 0.90 ms packed by four; packs of 8+ stop
helping). A gcd equal to the whole core (both factors captured) retries
with base 3. Tuning B and the minimum core size on the kit cases plus a
generated 128-number mix (interleaved medians) picked B = 3000 applied
only to cores of at least 58 bits: smaller cores are cheaper for rho
than for the stage, and B = 4000 costs more than its extra finds.

ECM and Williams p+1 were rejected without a full build: their stage-1
scalar multiplications are Python loops over ~4300 exponent bits, while
Pollard p-1 rides the C `pow()`; at 31-bit factors that constant factor
decides it.

## Final (tests/bench.py, interleaved median of 5, ms)

| candidate | generated-mix-128 | ex2-edges | p1-practice | p2-full | sum |
| --- | ---: | ---: | ---: | ---: | ---: |
| A reference-style | 1193 | 232 | 238 | 288 | 1951 |
| B final without p-1 stage | 693 | 233 | 186 | 218 | 1330 |
| C final | 782 | 68 | 154 | 246 | 1250 |

The generated mix is deliberately harder than the hidden tests (seven
31-bit semiprimes plus eleven 25/28-bit ones in a single test, above the
kit's stated caps); on the kit's own three timed examples the final
entry totals 468 ms against the reference-style 758 ms on this machine.
Correctness: all four kit examples byte-identical, 2,466 checks in
tests/test.py (brute force to 2000, random brute force, constructed
factorisations, pseudoprimes/Carmichael numbers, squares, prime powers,
duplicates, program interface, read-only output).
