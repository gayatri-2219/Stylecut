"""Stage 3: rule-based, style-conditioned cut selection (dynamic programming)."""
import math
import numpy as np

DEFAULT_W = {"pause": 1.0, "emph": 1.0, "onset": 0.5, "motion": 0.5, "style": 2.0, "ins": 0.0}


def in_word(t, words, margin=0.02):
    return any(w["start"] + margin < t < w["end"] - margin for w in words)


def candidates(sig):
    """Word gaps, long-pause edges, and shot boundaries that are not inside a word."""
    words, T = sig["words"], sig["duration"]
    c = []
    for a, b in zip(words[:-1], words[1:]):
        gap = b["start"] - a["end"]
        if gap > 0.02:
            c.append((a["end"] + b["start"]) / 2)
            if gap > 0.4:
                c += [a["end"] + 0.15, b["start"] - 0.15]
    c += [s for s in sig.get("shots", []) if not in_word(s, words)]
    c = sorted({round(x, 3) for x in c if 0.3 < x < T - 0.3 and not in_word(x, words)})
    return c


def _pause_strength(t, pauses):
    for p in pauses:
        if p["start"] <= t <= p["end"]:
            return min((p["end"] - p["start"]) / 0.5, 1.0)
    return 0.0


def _near(t, arr, sigma):
    if len(arr) == 0:
        return 0.0
    return float(math.exp(-(np.min(np.abs(np.asarray(arr) - t)) / sigma) ** 2))


def cue_scores(t, sig, fp):
    m = sig["motion"]
    idx = min(int(t * m["fps"]), len(m["values"]) - 1)
    shifted = [e + fp["emphasis"]["mean_offset_s"] for e in sig.get("emphasis", [])]
    return {"pause": _pause_strength(t, sig["pauses"]),
            "emph": _near(t, shifted, 0.3),
            "onset": _near(t, sig.get("onsets", []), 0.1),
            "motion": 1.0 - m["values"][idx]}


def select(sig, fp, w=None, k=1.5, sigma_floor=0.3, d_floor=0.4):
    """Return the chosen cut times (seconds, source timeline)."""
    w = {**DEFAULT_W, **(w or {})}
    T = sig["duration"]
    cand = candidates(sig)
    if not cand:
        return []
    mu, sd = fp["mean_shot_s"], max(fp["shot_std_s"], sigma_floor)
    lam_ins = w.get("ins", 0.0) * mu
    C = [sum(w[n] * v for n, v in cue_scores(t, sig, fp).items() if n != "style") for t in cand]
    t_all = [0.0] + cand + [T]            # node 0 = start, last node = end
    C_all = [0.0] + C + [0.0]
    for width in (k, k + 1, k + 2, 99):   # widen the allowed shot lengths if no path exists
        dmin, dmax = max(d_floor, mu - width * sd), mu + width * sd
        n = len(t_all)
        J = [-math.inf] * n
        prev = [-1] * n
        J[0] = 0.0
        for i in range(1, n):
            pen = lam_ins if i < n - 1 else 0.0
            for j in range(i):
                dt = t_all[i] - t_all[j]
                if J[j] == -math.inf or dt < dmin or dt > dmax:
                    continue
                r = math.exp(-((dt - mu) ** 2) / (2 * sd ** 2))
                val = J[j] + w["style"] * r - pen
                if val > J[i] - C_all[i]:
                    J[i], prev[i] = val + C_all[i], j
        if J[-1] > -math.inf:
            path, i = [], prev[-1]
            while i > 0:
                path.append(t_all[i])
                i = prev[i]
            return sorted(path)
    return []
