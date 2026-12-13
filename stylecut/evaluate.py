"""Metrics used in the paper. All times are in seconds on the SOURCE (raw clip) timeline."""
import numpy as np
from .fingerprint import pacing_profile


def cut_f1(pred, target, tol=0.2):
    """One-to-one greedy matching of cuts within `tol` seconds. Returns (precision, recall, f1)."""
    pred, target = sorted(pred), sorted(target)
    used, tp = set(), 0
    for t in target:
        best, bd = None, tol + 1e-9
        for i, p in enumerate(pred):
            if i not in used and abs(p - t) <= bd:
                best, bd = i, abs(p - t)
        if best is not None:
            used.add(best)
            tp += 1
    prec = tp / len(pred) if pred else 0.0
    rec = tp / len(target) if target else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return prec, rec, f1


def caption_error_ms(pred_onsets, target_starts):
    """Mean distance (ms) from each target caption start to the nearest produced caption onset."""
    if not pred_onsets or not target_starts:
        return float("nan")
    p = np.array(pred_onsets)
    return float(np.mean([np.min(np.abs(p - t)) for t in target_starts]) * 1000)


def pacing_rmse(pred_cuts, target_cuts, T):
    a, b = np.array(pacing_profile(pred_cuts, T)), np.array(pacing_profile(target_cuts, T))
    return float(np.sqrt(np.mean((a - b) ** 2)))


def jsd(p, q, keys=("hard", "jump", "dissolve")):
    p = np.array([p.get(k, 0) for k in keys], float); q = np.array([q.get(k, 0) for k in keys], float)
    p, q = p / p.sum(), q / q.sum()
    m = (p + q) / 2
    kl = lambda a, b: float(np.sum([x * np.log2(x / y) for x, y in zip(a, b) if x > 0]))
    return 0.5 * kl(p, m) + 0.5 * kl(q, m)


def in_word_rate(cuts, words, margin=0.02):
    if not cuts:
        return 0.0
    bad = sum(any(w["start"] + margin < c < w["end"] - margin for w in words) for c in cuts)
    return bad / len(cuts)
