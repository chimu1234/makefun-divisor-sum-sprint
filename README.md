# Divisor Sum Sprint: Packed Pollard p-1 + Brent Rho, Kit Examples in 468 ms

[![Bounty](https://make.fun/badge/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3.svg)](https://make.fun/bounty/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3)
[![Rank](https://make.fun/badge/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3/chimu1234/makefun-divisor-sum-sprint/rank.svg)](https://make.fun/bounty/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3)
[![Reward](https://make.fun/badge/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3/chimu1234/makefun-divisor-sum-sprint/reward.svg)](https://make.fun/bounty/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3)

Entry for the make.fun bounty [Divisor Sum Sprint: Fastest Python](https://make.fun/bounty/u-anhtan7d123-divisor-sum-sprint-fastest-python-8aa5ebf3): print sigma(X), the sum of all positive divisors, for up to 128 integers below 2^62, in pure Python (standard library only); least CPU time wins. Free entry ($0 fee, verified in the official kit), $2.01 across 3 places, deadline December 20, 2026, 08:00 Beijing time.

## How it works

`main.py` factors every X exactly, sharing work across duplicates and across numbers whose hard cores coincide:

1. **Primorial gcd.** One C-speed `gcd(n, product of primes <= 100)` reveals every small prime factor; only primes that actually divide are divided out. This replaces a Python trial-division loop over hundreds of primes.
2. **Deterministic Miller-Rabin.** The seven bases known to decide every integer below 2^64 (fewer for small inputs, by the standard thresholds), so strong pseudoprimes and Carmichael numbers in the hidden tests are never taken for primes.
3. **Square split.** `math.isqrt` splits perfect squares at once — the square of a prime near 2^31 would otherwise cost a full Pollard rho.
4. **Packed Pollard p-1.** Large cores (at least 58 bits) get one stage-1 Pollard p-1 with B = 3000. The exponentiation is a single built-in `pow()`, i.e. C speed, and four cores are packed into one modulus so one exponentiation serves all four; a per-core gcd separates the results, and a whole-core gcd retries with base 3.
5. **Pollard-Brent.** Whatever remains falls to Pollard's rho with Brent's cycle search and a gcd every 128 steps, retrying with the next polynomial constant when a cycle closes without a factor (x^2 + 1 from 2 does that on some inputs, by design of the test pack).

Sigma is built from prime exponents as exact Python integers, so answers past 2^64 stay exact.

Measured on the build machine (Python 3.12, shared CPU; full tables in [candidates.md](candidates.md)): the kit's three timed public examples (edges, practice, full) total 468 ms median against 758 ms for a reference-style program (trial division below 1000, Miller-Rabin, plain Pollard-Brent) run interleaved in the same process. All four kit examples match the reference outputs exactly, and 2,466 test checks pass.

## Run

```sh
python3 -P -s main.py   # reads /input/<id>.in, writes /output/<id>.out
python3 tests/test.py   # kit examples, edges, pseudoprimes, brute-force fuzz
python3 tests/bench.py  # candidate benchmark, kit examples + generated mix
```

`MAKEFUN_INPUT_DIR` / `MAKEFUN_OUTPUT_DIR` override the input/output directories for local runs. A read-only output directory exits 0. Python standard library only, no network, no dependencies.

## License

MIT — see [LICENSE](LICENSE).
