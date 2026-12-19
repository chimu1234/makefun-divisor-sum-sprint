"""Candidate benchmark on the kit public examples + a generated mix.

Variants:
  A  reference-style: trial division by primes < 1000, Miller-Rabin,
     Pollard-Brent (gcd every 128), no square check, no p-1 stage
  B  final architecture without the Pollard p-1 stage
  C  final: primorial gcd, square split, packed p-1 (B=3000, >=58-bit
     cores), Pollard-Brent

Run: python3 tests/bench.py   (interleaved rounds, median ms)
"""
import glob
import os
import random
import statistics
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import main
from main import is_prime, sigma_all, _rho_brent, _sigma_from_factors


def _primes_upto(n):
    sieve = bytearray(b"\x01") * (n + 1)
    sieve[0:2] = b"\x00\x00"
    for i in range(2, int(n**0.5) + 1):
        if sieve[i]:
            sieve[i * i :: i] = b"\x00" * len(sieve[i * i :: i])
    return [i for i in range(n + 1) if sieve[i]]


_P1000 = _primes_upto(1000)


def sigma_ref(xs):
    out = []
    for x in xs:
        n = x
        fac = []
        for p in _P1000:
            if p * p > n:
                break
            while n % p == 0:
                fac.append(p)
                n //= p
            if n == 1:
                break
        stack = [n] if n > 1 else []
        while stack:
            m = stack.pop()
            if m == 1:
                continue
            if is_prime(m):
                fac.append(m)
                continue
            d = _rho_brent(m)
            stack.append(d)
            stack.append(m // d)
        out.append(_sigma_from_factors(fac))
    return out


def generated_mix():
    rng = random.Random(20261219)

    def rand_prime(bits):
        while True:
            x = rng.getrandbits(bits) | 1 | (1 << (bits - 1))
            if is_prime(x):
                return x

    mix = []
    for _ in range(30):
        mix.append(rand_prime(rng.choice([31, 40, 50, 61])))
    for _ in range(7):
        mix.append(rand_prime(31) * rand_prime(31))
    for _ in range(11):
        mix.append(rand_prime(25) * rand_prime(28))
    for _ in range(20):
        n = 1
        while n < 2**55:
            n *= rng.choice([2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31])
        mix.append(n)
    for _ in range(15):
        p = rand_prime(rng.choice([16, 24, 31]))
        mix.append(p * p)
    for _ in range(20):
        mix.append(rng.randrange(2, 2**62 - 1) | 1)
    for _ in range(25):
        mix.append(rand_prime(20) * rand_prime(20) * rand_prime(20))
    return mix[:128]


def main_bench():
    cases = {"generated-mix-128": generated_mix()}
    kit_dirs = glob.glob(os.path.join(os.path.dirname(__file__), "..",
                                      "kitwork", "*kit"))
    if kit_dirs:
        kit = kit_dirs[0]
        for name in ["ex2-edges", "p1-practice", "p2-full"]:
            with open(os.path.join(kit, "examples", "input",
                                   name + ".in")) as fh:
                data = list(map(int, fh.read().split()))
            cases[name] = data[1:1 + data[0]]

    orig_split = main._p_minus_1_split

    def variant_b(xs):
        main._p_minus_1_split = lambda cores: {}
        try:
            return sigma_all(xs)
        finally:
            main._p_minus_1_split = orig_split

    variants = [("A reference-style", sigma_ref),
                ("B no p-1 stage", variant_b),
                ("C final", sigma_all)]
    reference = {k: sigma_all(v) for k, v in cases.items()}
    for name, fn in variants:
        for k, v in cases.items():
            assert fn(v) == reference[k], (name, k)
    times = {name: {k: [] for k in cases} for name, _ in variants}
    for _ in range(5):
        for name, fn in variants:
            for k, v in cases.items():
                start = time.perf_counter()
                fn(v)
                times[name][k].append((time.perf_counter() - start) * 1000)
    for name, _ in variants:
        med = {k: statistics.median(times[name][k]) for k in cases}
        print(name, {k: round(v, 1) for k, v in med.items()},
              "sum", round(sum(med.values()), 1), "ms (median of 5)")


if __name__ == "__main__":
    main_bench()
