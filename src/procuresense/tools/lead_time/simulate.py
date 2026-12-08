"""Monte Carlo mixture of reference rows with a fixed seed (guide 7.3 step 4, 7)."""
import random


def quantile(xs, q):
    k = (len(xs) - 1) * q
    f = int(k); c = min(f + 1, len(xs) - 1)
    return xs[f] + (xs[c] - xs[f]) * (k - f)


def _draw(rng, r):
    """open-ended or point rows are a point mass (their stated figure); ranges are triangular(low, typical or midpoint, high)."""
    if r.open_ended or r.lo == r.hi: return r.lo
    mode = r.typical if r.typical is not None else (r.lo + r.hi) / 2
    return rng.triangular(r.lo, r.hi, mode)


def mixture(rows, weights, n, seed, qs):
    rng = random.Random(seed)
    picks = rng.choices(range(len(rows)), weights=weights, k=n)
    xs = sorted(_draw(rng, rows[i]) for i in picks)
    return {q: quantile(xs, q) for q in qs}
