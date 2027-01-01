"""Exact feasibility from published aggregates only. Python 3.10+, standard library."""
import argparse
from fractions import Fraction as Q
from functools import lru_cache
from hashlib import sha256
from itertools import combinations, product
import json
from math import sqrt
from pathlib import Path
from statistics import stdev

# DuplexWorld-Omni v1, Table 8 and Appendix D.1. Credit in half points.
SOURCE = "https://arxiv.org/pdf/2612.14354v1"
HASH = "36a25a5130a6d2f8a6a60176e0ea8920bc91b94f232988428049308812c150a8"
N = 65
P = 15
M = 4
PAIRS = tuple(combinations(range(M), 2))


def compatible(value, printed):
    """Positive nearest rounding with ties up, using the printed decimal precision."""
    half = Q(1, 2 * 10**len(printed.partition(".")[2]))
    return Q(printed) - half <= value < Q(printed) + half


def possible_totals():
    return [t for t in range(2*N+1) if compatible(Q(t*100, 2*N), '89.2')]


def histograms(total):
    """h[k] rows show k yes votes. total is twice the credited score."""
    for n2 in range(N + 1):
        if (total - n2) % 2:
            continue
        full = (total - n2)//2
        zero = N - full - n2
        for n0, n3 in product(range(zero+1), range(full+1)):
            yield n0, zero-n0, n2, n3, full-n3


def fleiss(h):
    y = sum(k*n for k, n in enumerate(h))
    d = sum(k*(M-k)*n for k, n in enumerate(h))
    return 1-Q(M*N*d, (M-1)*y*(M*N-y))


@lru_cache(None)
def split(n, k, ordered=False, start=0):
    """Weak compositions, optionally sorted to remove label permutations."""
    if k == 1:
        return ((n,),) if n >= start else ()
    return tuple((first,)+rest for first in range(start, n+1)
                 for rest in split(n-first, k-1, ordered, first if ordered else 0))


def allowed_pair_means(h):
    """Return two flags for matching pairwise means, exact and widened for rounding.

    The four positions are abstract exchangeable slots. A row with one yes
    contributes to one cell of a. With three yes, its sole no contributes to
    b. With two yes, its pair of no votes contributes to x. Unanimous counts
    are fixed by h. Simultaneous permutation of the slots leaves the answer
    invariant, so b may be sorted. No assignments to actual tasks are used.
    """
    n0, n1, n2, n3, _ = h
    enlarged = False
    for x in split(n2, 6):
        p, q, r, s, t, u = x
        edges = (p+q+r, p+s+t, q+s+u, r+t+u)
        for a, b in product(split(n1, 4), split(n3, 4, True)):
            # Further order within identical entries of b, permuting x as needed.
            if any(b[i] == b[i+1] and a[i] > a[i+1] for i in range(3)):
                continue
            no = [n0+n1-a[i]+b[i]+edges[i] for i in range(4)]
            errors = [a[i]+b[i]+edges[i] for i in range(4)]
            num, den = 0, 1
            for k, (i, j) in enumerate(PAIRS):
                discord = errors[i]+errors[j]-2*x[k]
                top = N*discord
                bot = N*(no[i]+no[j])-2*no[i]*no[j]
                if bot == 0:
                    # This assignment has no six-pair mean. Keep searching
                    # other assignments, never average only five pairs.
                    den = 0
                    break
                # Sum 1 - kappa without rounding or numerical tolerances.
                num, den = num*bot + den*top, den*bot
            if not den:
                continue
            f, g = 6*den-num, 6*den
            if 205*g <= 1000*f < 215*g:
                return True, True
            if 200*g <= 1000*f <= 220*g:
                enlarged = True
    return False, enlarged


def measures(h):
    zero, one, two, three, four = h
    full = three+four
    credits = [0]*(zero+one) + [0.5]*two + [1]*full
    return {
        "histogram_zero_through_four_yes": h,
        "strict_yes": full,
        "ties": two,
        "strict_no": zero+one,
        "nonunanimous": one+two+three,
        "pedestrian_strict_yes_min_max": [max(0, full-(N-P)), min(P, full)],
        "pedestrian_credit_min_max": [sum(credits[:P]), sum(credits[-P:])],
        "fleiss_exact": str(fleiss(h)),
        "illustrative_normal_half_width_pp": round(196*stdev(credits)/sqrt(N), 3)
    }


def compute():
    totals = possible_totals()
    if totals != [116]:
        raise ValueError("Check published rounding")
    all_h = tuple(histograms(totals[0]))
    kept = [h for h in all_h if compatible(fleiss(h), '0.28')]
    feasible, widened = [], []
    for h in kept:
        exact, loose = allowed_pair_means(h)
        if exact:
            feasible.append(measures(h))
        if loose:
            widened.append(h)
    return {
        "paper": SOURCE, "sha256": HASH,
        "input": {"tasks": N, "reviewers": M, "pedestrian": P,
                  "credit_pct": "89.2", "fleiss": "0.28",
                  "mean_cohen": "0.21", "published_half_width_pp_unused": "6.6"},
        "task_credits": totals[0]//2,
        "pedestrian_credit_min_max_from_score_only": [max(0, totals[0]//2-(N-P)), P],
        "histograms_matching_credit": len(all_h),
        "histograms_also_matching_fleiss": len(kept),
        "histograms_matching_all_three_points": feasible,
        "histograms_in_wider_cohen_band_0_20_through_0_22": widened
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Optionally hash a local v1 PDF.")
    args = parser.parse_args()
    if args.source and sha256(args.source.read_bytes()).hexdigest() != HASH:
        parser.error("PDF bytes differ from the studied file. Check its version and contents.")
    print(json.dumps(compute(), indent=2))


if __name__ == "__main__":
    main()
