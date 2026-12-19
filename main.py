"""Divisor Sum Sprint: exact sigma(X) for up to 128 integers below 2^62.

Pipeline (stdlib only, Python 3.13):
  1. One C-speed gcd against the primorial of the primes <= 100 strips every
     small prime factor; only primes that actually divide are then divided out.
  2. Deterministic Miller-Rabin (the seven bases known to decide every
     integer below 2^64, fewer for small inputs) recognises prime cores, so
     strong pseudoprimes and Carmichael numbers are never taken for primes.
  3. A perfect-square check (math.isqrt, in C) splits squares at once --
     the square of a prime near 2^31 would otherwise cost a full Pollard rho.
  4. Large remaining cores get one Pollard p-1 stage (B = 3000, cores of at least 58 bits): the
     exponentiation is a single built-in pow(), i.e. C speed, and it finds
     a factor whenever p - 1 is 3000-smooth for some prime factor p, which
     is common enough at 31 bits to pay for itself many times over.  Cores
     are packed four at a time into one modulus for this stage, since the
     C exponentiation loop then serves four cores at once.
  5. Whatever is left falls to Pollard's rho with Brent's cycle search and
     a gcd every 128 steps, retrying with the next polynomial constant if a
     cycle closes without a factor (x^2 + 1 from 2 does that on some inputs).

Answers are exact Python integers: sigma can exceed 2^64.
"""

import os
from math import gcd, isqrt

# Primes <= 100 and their product (121 bits).  gcd(n, _PRIMORIAL) reveals
# every prime factor <= 100 in one C call.
_SMALL_PRIMES = (
    2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47,
    53, 59, 61, 67, 71, 73, 79, 83, 89, 97,
)
_PRIMORIAL = 1
for _p in _SMALL_PRIMES:
    _PRIMORIAL *= _p

# M = product of p^e <= 3000 over primes p <= 3000 (4330 bits), the
# Pollard p-1 stage-1 exponent for B = 3000.  Built once at import by a
# tiny sieve; the cost is a fraction of a millisecond.
def _p_minus_1_exponent(bound=3000):
    sieve = bytearray(b"\x01") * (bound + 1)
    sieve[0:2] = b"\x00\x00"
    for i in range(2, isqrt(bound) + 1):
        if sieve[i]:
            sieve[i * i :: i] = b"\x00" * len(sieve[i * i :: i])
    m = 1
    for p in range(2, bound + 1):
        if sieve[p]:
            pe = p
            while pe * p <= bound:
                pe *= p
            m *= pe
    return m


_PM1_EXPONENT = _p_minus_1_exponent()
_PM1_MIN_BITS = 58

# Deterministic Miller-Rabin bases for n < 2^64.
_BASES_64 = (2, 325, 9375, 28178, 450775, 9780504, 1795265022)


def is_prime(n):
    """Exact primality for n < 2^64 (deterministic Miller-Rabin)."""
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    if n < 100:
        return n in _SMALL_PRIMES
    # Fewer bases decide small inputs (standard thresholds).
    if n < 2047:
        bases = (2,)
    elif n < 1373653:
        bases = (2, 3)
    elif n < 9080191:
        bases = (31, 73)
    elif n < 4759123141:
        bases = (2, 7, 61)
    else:
        bases = _BASES_64
    d = n - 1
    s = (d & -d).bit_length() - 1
    d >>= s
    for a in bases:
        a %= n
        if a == 0:
            continue
        x = pow(a, d, n)
        if x == 1 or x == n - 1:
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _rho_brent(n):
    """A proper factor of composite n: Brent's rho, gcd every 128 steps."""
    if n % 2 == 0:
        return 2
    c = 1
    y = 2
    while True:
        g = 1
        r = 1
        q = 1
        x = y
        ys = y
        while g == 1:
            x = y
            for _ in range(r):
                y = (y * y + c) % n
            k = 0
            while k < r and g == 1:
                ys = y
                for _ in range(min(128, r - k)):
                    y = (y * y + c) % n
                    q = q * (x - y) % n
                g = gcd(q, n)
                k += 128
            r <<= 1
        if g == n:
            # The batch caught both factors (or a closed cycle): walk the
            # batch again one step at a time to isolate the first factor.
            g = 1
            while g == 1:
                ys = (ys * ys + c) % n
                g = gcd(x - ys, n)
        if g != n:
            return g
        # Cycle closed without a factor: next polynomial, new start.
        c += 1
        y = 2 + c


def _p_minus_1_split(cores):
    """Try one Pollard p-1 stage (B = 3000, cores of at least 58 bits) on large cores, packed by four.

    Returns {core: proper factor} for the cores it splits.  Packing four
    cores into one modulus lets the single C pow() serve all four; the
    per-core gcd then separates the results.  A gcd of the whole core
    (both factors captured) is retried with base 3 on that core alone.
    """
    found = {}
    for i in range(0, len(cores), 4):
        pack = cores[i : i + 4]
        modulus = 1
        for n in pack:
            modulus *= n
        residue = pow(2, _PM1_EXPONENT, modulus)
        for n in pack:
            g = gcd(residue - 1, n)
            if g == n:
                g = gcd(pow(3, _PM1_EXPONENT, n) - 1, n)
            if 1 < g < n:
                found[n] = g
    return found


def _sigma_from_factors(factors):
    factors.sort()
    sigma = 1
    i = 0
    while i < len(factors):
        p = factors[i]
        term = 1
        power = 1
        while i < len(factors) and factors[i] == p:
            power *= p
            term += power
            i += 1
        sigma *= term
    return sigma


def sigma_all(xs):
    """sigma(x) for every x in xs, sharing work across duplicates/cores."""
    answers = {}
    factors = {}   # x -> prime factors found so far (with multiplicity)
    work = []      # (x, core) cores still to split
    for x in xs:
        if x in factors:
            continue
        n = x
        fac = []
        g = gcd(n, _PRIMORIAL)
        if g > 1:
            for p in _SMALL_PRIMES:
                if g % p == 0:
                    while n % p == 0:
                        fac.append(p)
                        n //= p
                    if n == 1:
                        break
        factors[x] = fac
        if n > 1:
            work.append((x, n))

    pm1_tried = set()
    while work:
        hard = []
        next_work = []
        for x, m in work:
            if m == 1:
                continue
            if is_prime(m):
                factors[x].append(m)
                continue
            root = isqrt(m)
            if root * root == m:
                next_work.append((x, root))
                next_work.append((x, root))
                continue
            hard.append((x, m))
        if hard:
            distinct = list(dict.fromkeys(m for _, m in hard))
            splits = {}
            large = [
                m for m in distinct
                if m.bit_length() >= _PM1_MIN_BITS and m not in pm1_tried
            ]
            if large:
                pm1_tried.update(large)
                splits.update(_p_minus_1_split(large))
            for m in distinct:
                if m not in splits:
                    splits[m] = _rho_brent(m)
            for x, m in hard:
                d = splits[m]
                next_work.append((x, d))
                next_work.append((x, m // d))
        work = next_work

    for x, fac in factors.items():
        answers[x] = _sigma_from_factors(fac)
    return [answers[x] for x in xs]


def sigma(n):
    return sigma_all([n])[0]


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        names = sorted(name for name in os.listdir(input_dir)
                       if name.endswith(".in"))
    except OSError:
        return
    if not names:
        return
    name = names[0]
    with open(os.path.join(input_dir, name), "rb") as handle:
        data = handle.read().split()
    if not data:
        return
    count = int(data[0])
    xs = [int(token) for token in data[1 : 1 + count]]
    text = "\n".join(str(value) for value in sigma_all(xs)) + "\n"
    try:
        os.makedirs(output_dir, exist_ok=True)
        out_name = name[:-3] + ".out"
        with open(os.path.join(output_dir, out_name), "w") as handle:
            handle.write(text)
    except OSError:
        # A read-only output directory is not an error worth failing on.
        return


if __name__ == "__main__":
    main()
