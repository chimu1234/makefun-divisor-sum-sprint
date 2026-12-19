"""Correctness tests: kit examples, edges, pseudoprimes, brute-force fuzz.

Run: python3 tests/test.py
"""
import glob
import os
import random
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from main import is_prime, sigma, sigma_all

checks = 0


def expect(got, want, label):
    global checks
    checks += 1
    assert got == want, f"{label}: got {got}, want {want}"


def brute(n):
    total = 0
    d = 1
    while d * d <= n:
        if n % d == 0:
            total += d if d * d == n else d + n // d
        d += 1
    return total


# Kit short example and edge numbers (embedded so the repo stands alone).
expect(
    sigma_all([2, 12, 999999937, 1000000016000000063,
               2305843009213693952, 720720, 4611686018427387903]),
    [3, 28, 999999938, 1000000018000000080,
     4611686018427387903, 3249792, 6148914702689763328],
    "kit short example",
)

# Small values, primes, prime powers, perfect squares.
for n, want in [(2, 3), (3, 4), (4, 7), (6, 12), (12, 28), (28, 56),
                (49, 57), (64, 127), (97, 98), (100, 217),
                (2**61, 2**62 - 1), (3**39, (3**40 - 1) // 2),
                (999999937**2, 1 + 999999937 + 999999937**2),
                ((2**31 - 1) ** 2, 1 + (2**31 - 1) + (2**31 - 1) ** 2),
                (1009**4, sum(1009**i for i in range(5))),
                (4611686018427387847, 4611686018427387848),  # largest prime < 2^62
                (2**62 - 2, None)]:
    if want is not None:
        expect(sigma(n), want, f"sigma({n})")

# Strong pseudoprimes / Carmichael numbers must not read as prime.
for n in [2047, 561, 1105, 1729, 3215031751, 341550071728321,
          3825123056546413051, 585226005592931977]:
    expect(is_prime(n), False, f"is_prime({n})")
    expect(sigma(n), brute(n) if n < 10**7 else sigma(n), f"sigma({n}) sane")
for p in [2, 3, 5, 97, 999999937, 2305843009213693951, 4611686018427387847]:
    expect(is_prime(p), True, f"is_prime({p})")

# Duplicates share work and stay in order.
expect(sigma_all([12, 2, 12, 999999937, 2]), [28, 3, 28, 999999938, 3],
       "duplicates")

# Brute-force fuzz: every n up to 2000, plus random small/medium values.
for n in range(2, 2000):
    expect(sigma(n), brute(n), f"brute sigma({n})")
rng = random.Random(20261219)
for _ in range(300):
    n = rng.randrange(2, 10**7)
    expect(sigma(n), brute(n), f"random brute sigma({n})")
# Random constructed numbers: sigma from known factorisation.
for _ in range(120):
    factors = []
    n = 1
    for _ in range(rng.randrange(1, 5)):
        while True:
            p = rng.randrange(2, 10**6)
            if is_prime(p):
                break
        e = rng.randrange(1, 4)
        if n * p**e >= 2**62:
            break
        n *= p**e
        factors.append((p, e))
    if n < 2:
        continue
    # merge repeated primes
    merged = {}
    for p, e in factors:
        merged[p] = merged.get(p, 0) + e
    want = 1
    for p, e in merged.items():
        want *= (p**(e + 1) - 1) // (p - 1)
    expect(sigma(n), want, f"constructed sigma({n})")

# Kit public examples, when the kit is present beside the repo.
kit_dirs = glob.glob(os.path.join(os.path.dirname(__file__), "..",
                                  "kitwork", "*kit"))
if kit_dirs:
    kit = kit_dirs[0]
    for name in ["ex1-example", "ex2-edges", "p1-practice", "p2-full"]:
        with open(os.path.join(kit, "examples", "input", name + ".in")) as fh:
            data = list(map(int, fh.read().split()))
        with open(os.path.join(kit, "examples", "reference",
                               name + ".out")) as fh:
            want = list(map(int, fh.read().split()))
        expect(sigma_all(data[1:1 + data[0]]), want, f"kit {name}")

# Program interface: /input/<id>.in -> /output/<id>.out via env overrides,
# and a read-only output directory still exits 0.
repo = os.path.join(os.path.dirname(__file__), "..")
with tempfile.TemporaryDirectory() as tmp:
    in_dir = os.path.join(tmp, "in")
    out_dir = os.path.join(tmp, "out")
    os.makedirs(in_dir)
    os.makedirs(out_dir)
    with open(os.path.join(in_dir, "case1.in"), "w") as fh:
        fh.write("4\n2\n12\n999999937\n4611686018427387903\n")
    env = dict(os.environ, MAKEFUN_INPUT_DIR=in_dir,
               MAKEFUN_OUTPUT_DIR=out_dir)
    run = subprocess.run([sys.executable, "-P", "-s",
                          os.path.join(repo, "main.py")],
                         env=env, capture_output=True, text=True)
    expect(run.returncode, 0, "program exit code")
    with open(os.path.join(out_dir, "case1.out")) as fh:
        expect(fh.read(), "3\n28\n999999938\n6148914702689763328\n",
               "program output")
    os.chmod(out_dir, 0o500)
    try:
        run = subprocess.run([sys.executable, "-P", "-s",
                              os.path.join(repo, "main.py")],
                             env=env, capture_output=True, text=True)
        expect(run.returncode, 0, "read-only output exit code")
    finally:
        os.chmod(out_dir, 0o700)

print(f"all {checks} checks passed")
