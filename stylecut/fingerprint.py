"""Stage 2: measure an Edit Fingerprint from a reference video's signals + its cut list.

Reference cuts: pass a list of cut times (seconds). PySceneDetect misses jump cuts in a
single-camera talking head, so for reference videos log the cuts by hand (cuts.csv) or
merge them with signals["shots"].
Optional caption events (captions.csv: start,end,text,y_frac) give the caption block.
"""
import csv, json
import numpy as np

K_BINS = 6
DEFAULT_CAPTION = {"onset_offset_ms": 0, "mean_duration_s": 1.2, "max_words": 4, "anchor_y": 0.78}


def read_cuts_csv(path):
    """cuts.csv with a header: time[,type]. Returns (times, types)."""
    times, types = [], []
    for r in csv.DictReader(open(path)):
        times.append(float(r["time"]))
        types.append((r.get("type") or "hard").strip())
    return times, types


def read_captions_csv(path):
    return [{"start": float(r["start"]), "end": float(r["end"]), "text": r["text"],
             "y": float(r.get("y_frac") or 0.78)} for r in csv.DictReader(open(path))]


def pacing_profile(cuts, T, k=K_BINS):
    counts, _ = np.histogram(np.array(cuts) / T, bins=k, range=(0, 1))
    return (counts * k / T).round(4).tolist()      # cuts per second in each slice


def measure(signals, cuts, cut_types=None, captions=None):
    T = signals["duration"]
    cuts = sorted(cuts)
    bounds = [0.0] + cuts + [T]
    d = np.diff(bounds)
    emph = np.array(signals.get("emphasis", []))
    offs = [c - emph[np.argmin(np.abs(emph - c))] for c in cuts] if len(emph) and cuts else []
    types = cut_types or ["hard"] * len(cuts)
    names = ["hard", "jump", "dissolve"]
    pi = {n: round(types.count(n) / max(len(types), 1), 4) for n in names}
    if sum(pi.values()) == 0:
        pi["hard"] = 1.0
    cap = dict(DEFAULT_CAPTION)
    if captions:
        starts = np.array([w["start"] for w in signals["words"]])
        o = [c["start"] - starts[np.argmin(np.abs(starts - c["start"]))] for c in captions]
        cap = {"onset_offset_ms": int(1000 * np.median(o)),
               "mean_duration_s": round(float(np.mean([c["end"] - c["start"] for c in captions])), 3),
               "max_words": int(max(round(np.mean([len(c["text"].split()) for c in captions])), 1)),
               "anchor_y": round(float(np.median([c["y"] for c in captions])), 3)}
    pauses = [p["end"] - p["start"] for p in signals.get("pauses", [])]
    return {
        "schema_version": "0.1",
        "cut_rate_per_s": round(len(cuts) / T, 4),
        "mean_shot_s": round(float(d.mean()), 3),
        "shot_std_s": round(float(d.std()), 3),
        "pause_target_s": round(float(np.median(pauses)) if pauses else 0.15, 3),
        "emphasis": {"mean_offset_s": round(float(np.mean(offs)), 3) if offs else 0.0,
                     "aligned_share": round(float(np.mean([abs(x) <= 0.15 for x in offs])), 3) if offs else 0.0},
        "caption": cap,
        "transitions": pi,
        "pacing_profile": pacing_profile(cuts, T),
    }


def save(fp, path):
    json.dump(fp, open(path, "w"), indent=2)


def load(path):
    return json.load(open(path))
