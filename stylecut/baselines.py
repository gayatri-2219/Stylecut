"""Baselines used in the paper: B1 silence removal, B2 fixed interval, B3 random cuts."""
import numpy as np


def b1_silence(sig, min_pause=0.3):
    return [round((p["start"] + p["end"]) / 2, 3) for p in sig["pauses"]
            if p["end"] - p["start"] >= min_pause]


def b2_fixed_interval(sig, fp):
    step, T = fp["mean_shot_s"], sig["duration"]
    return [round(x, 3) for x in np.arange(step, T - 0.3, step)]


def b3_random(sig, fp, seed=0):
    rng = np.random.default_rng(seed)
    T = sig["duration"]
    n = int(round(fp["cut_rate_per_s"] * T))
    return sorted(round(float(x), 3) for x in rng.uniform(0.3, T - 0.3, size=n))
