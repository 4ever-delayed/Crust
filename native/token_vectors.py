"""Deterministic synthetic token arithmetic cases, no real balances or keys."""
from random import Random

MAX = (1 << 64)-1


def oracle(v):
    b, r, a, n, nb, nr, nn = v
    return (0 < a <= b and r+a <= MAX and n < MAX
            and nb == b-a and nr == r+a and nn == n+1)


def cases():
    yield (100, 30, 30, 0, 70, 60, 1)
    yield (MAX, MAX-1, 1, MAX-1, MAX-1, MAX, MAX)
    yield (1, 0, 1, 0, 0, 1, 1)
    yield (0, 0, 0, 0, 0, 0, 1)
    yield (0, 0, 1, 0, MAX, 1, 1)
    yield (1, MAX, 1, 0, 0, 0, 1)
    yield (1, 0, 1, MAX, 0, 1, 0)
    rng = Random(4041)
    for _ in range(128):
        b = rng.randrange(1, MAX+1)
        a = rng.randrange(1, b+1)
        r = rng.randrange(MAX-a+1)
        n = rng.randrange(MAX)
        valid = (b,r,a,n,b-a,r+a,n+1)
        yield valid
        for k in (4,5,6):
            wrong = list(valid)
            wrong[k] = (wrong[k]+1) & MAX
            yield tuple(wrong)
    for _ in range(128):
        yield tuple(rng.getrandbits(64) for _ in range(7))
