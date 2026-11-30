"""
Non-parametric statistics and bootstrap confidence intervals in pure Python stdlib.

QNX is a descriptor only. Not affiliated with BlackBerry/QNX.
"""

from __future__ import annotations

import math
import random
from typing import Any, Dict, List, Optional, Sequence, Tuple


def percentile(sorted_vals: Sequence[float], q: float) -> float:
    """Compute linear-interpolated percentile (q in [0, 100]) on a sorted sequence."""
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    q_clamped = max(0.0, min(100.0, float(q)))
    idx = (q_clamped / 100.0) * (len(sorted_vals) - 1)
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return float(sorted_vals[lo])
    frac = idx - lo
    return float(sorted_vals[lo]) * (1.0 - frac) + float(sorted_vals[hi]) * frac


def _assign_ranks_with_ties(values: Sequence[float]) -> Tuple[List[float], List[int]]:
    """Assign 1-based average ranks for ties and return (ranks, tie_group_sizes)."""
    indexed = sorted(enumerate(values), key=lambda x: x[1])
    ranks = [0.0] * len(values)
    tie_sizes: List[int] = []
    i = 0
    n = len(indexed)
    while i < n:
        j = i + 1
        while j < n and indexed[j][1] == indexed[i][1]:
            j += 1
        count = j - i
        avg_rank = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[indexed[k][0]] = avg_rank
        if count > 1:
            tie_sizes.append(count)
        i = j
    return ranks, tie_sizes


def mann_whitney_u(a: Sequence[float], b: Sequence[float]) -> Dict[str, Any]:
    """Two-sided Mann-Whitney U test in pure Python stdlib with tie correction.

    Args:
        a: Baseline sample sequence.
        b: Candidate sample sequence.

    Returns:
        Dict with ``u_stat``, ``u_a``, ``u_b``, ``z_score``, ``p_value``,
        ``effect_size`` (rank-biserial correlation), ``significant_05``,
        and sample summaries.
    """
    n1 = len(a)
    n2 = len(b)
    if n1 == 0 or n2 == 0:
        return {
            "error": "Both sample sequences must be non-empty.",
            "n_a": n1,
            "n_b": n2,
            "u_stat": None,
            "p_value": None,
        }

    combined = [float(x) for x in a] + [float(x) for x in b]
    ranks, tie_sizes = _assign_ranks_with_ties(combined)

    r1 = sum(ranks[:n1])
    u1 = r1 - (n1 * (n1 + 1)) / 2.0
    u2 = (n1 * n2) - u1
    u_stat = min(u1, u2)

    n = n1 + n2
    mu_u = (n1 * n2) / 2.0
    tie_correction = sum((t ** 3 - t) for t in tie_sizes) / (n * (n - 1)) if n > 1 else 0.0
    var_u = (n1 * n2 / 12.0) * max(0.0, (n + 1) - tie_correction)
    sigma_u = math.sqrt(var_u)

    if sigma_u == 0.0:
        z_score = 0.0
        p_value = 1.0
    else:
        # Continuity correction of 0.5 toward the mean
        diff = abs(u_stat - mu_u)
        corrected = max(0.0, diff - 0.5)
        z_score = (corrected if u1 >= mu_u else -corrected) / sigma_u
        p_value = math.erfc(abs(z_score) / math.sqrt(2.0))

    # Rank-biserial correlation: r = 1 - (2*U) / (n1*n2)
    effect_size = 1.0 - (2.0 * u_stat) / (n1 * n2)

    sa = sorted(float(x) for x in a)
    sb = sorted(float(x) for x in b)
    return {
        "n_a": n1,
        "n_b": n2,
        "u_stat": round(u_stat, 4),
        "u_a": round(u1, 4),
        "u_b": round(u2, 4),
        "z_score": round(z_score, 6),
        "p_value": round(p_value, 8),
        "effect_size": round(effect_size, 6),
        "significant_05": p_value < 0.05,
        "median_a": round(percentile(sa, 50.0), 4),
        "median_b": round(percentile(sb, 50.0), 4),
        "mean_a": round(sum(sa) / n1, 4),
        "mean_b": round(sum(sb) / n2, 4),
    }


def _compute_stat(vals: Sequence[float], stat: str) -> float:
    if not vals:
        return 0.0
    key = stat.lower()
    if key == "mean":
        return sum(vals) / len(vals)
    s = sorted(vals)
    if key == "median" or key == "p50":
        return percentile(s, 50.0)
    if key == "p95":
        return percentile(s, 95.0)
    if key == "p99":
        return percentile(s, 99.0)
    if key == "max":
        return float(s[-1])
    if key == "min":
        return float(s[0])
    raise ValueError(f"Unsupported statistic: {stat}")


def bootstrap_ci(
    samples: Sequence[float],
    n_boot: int = 500,
    ci: float = 0.95,
    stat: str = "mean",
    seed: Optional[int] = 42,
) -> Dict[str, Any]:
    """Compute percentile bootstrap confidence interval in pure Python stdlib.

    Args:
        samples: Input numeric observations.
        n_boot: Number of bootstrap resamples (default 500).
        ci: Confidence level in (0, 1), default 0.95.
        stat: Statistic to bootstrap (``mean``, ``median``, ``p95``, ``p99``, ``max``, ``min``).
        seed: Optional PRNG seed for reproducibility.

    Returns:
        Dict with ``estimate``, ``ci_low``, ``ci_high``, ``ci_level``, ``n_boot``, ``stat``, ``n``.
    """
    n = len(samples)
    if n == 0:
        return {
            "error": "Sample sequence must be non-empty.",
            "n": 0,
            "estimate": None,
            "ci_low": None,
            "ci_high": None,
        }

    vals = [float(x) for x in samples]
    point = _compute_stat(vals, stat)
    if n == 1 or n_boot <= 0:
        return {
            "n": n,
            "stat": stat,
            "n_boot": max(0, n_boot),
            "ci_level": ci,
            "estimate": round(point, 4),
            "ci_low": round(point, 4),
            "ci_high": round(point, 4),
        }

    rng = random.Random(seed)
    boot_stats: List[float] = []
    for _ in range(n_boot):
        resample = rng.choices(vals, k=n)
        boot_stats.append(_compute_stat(resample, stat))
    boot_stats.sort()

    alpha = 1.0 - max(0.0, min(1.0, ci))
    low = percentile(boot_stats, (alpha / 2.0) * 100.0)
    high = percentile(boot_stats, (1.0 - alpha / 2.0) * 100.0)

    return {
        "n": n,
        "stat": stat,
        "n_boot": n_boot,
        "ci_level": ci,
        "estimate": round(point, 4),
        "ci_low": round(low, 4),
        "ci_high": round(high, 4),
    }


def compare_samples(
    baseline: Sequence[float],
    candidate: Sequence[float],
    n_boot: int = 500,
    ci: float = 0.95,
) -> Dict[str, Any]:
    """Compare baseline vs. candidate latency samples with Mann-Whitney U and bootstrap CIs."""
    mwu = mann_whitney_u(baseline, candidate)
    ci_base_mean = bootstrap_ci(baseline, n_boot=n_boot, ci=ci, stat="mean")
    ci_cand_mean = bootstrap_ci(candidate, n_boot=n_boot, ci=ci, stat="mean")
    ci_base_p99 = bootstrap_ci(baseline, n_boot=n_boot, ci=ci, stat="p99")
    ci_cand_p99 = bootstrap_ci(candidate, n_boot=n_boot, ci=ci, stat="p99")

    base_mean = ci_base_mean.get("estimate") or 0.0
    cand_mean = ci_cand_mean.get("estimate") or 0.0
    delta_mean = cand_mean - base_mean
    pct_change = ((delta_mean / base_mean) * 100.0) if base_mean != 0.0 else None

    return {
        "mann_whitney_u": mwu,
        "baseline_mean_ci": ci_base_mean,
        "candidate_mean_ci": ci_cand_mean,
        "baseline_p99_ci": ci_base_p99,
        "candidate_p99_ci": ci_cand_p99,
        "delta_mean": round(delta_mean, 4),
        "pct_change_mean": round(pct_change, 2) if pct_change is not None else None,
    }
