"""Grid-search the cue weights on TRAINING clips only; writes data/weights.json.
Usage: python tune.py --data data --train-clips train_clips.txt
"""
import argparse, itertools, json, os
import numpy as np
from run_experiment import run

ap = argparse.ArgumentParser()
ap.add_argument("--data", default="data"); ap.add_argument("--train-clips", required=True)
ap.add_argument("--whisper", default="base")
a = ap.parse_args()
clips = [l.strip() for l in open(a.train_clips) if l.strip()]
best, best_f1 = None, -1
for pa, em, mo, st, ins in itertools.product([0.5, 1, 2], [0.5, 1, 2], [0, 0.5, 1], [1, 2, 4], [0.0, 0.3, 0.5, 0.7, 1.0]):
    w = {"pause": pa, "emph": em, "onset": 0.5, "motion": mo, "style": st, "ins": ins}
    rows = [r for r in run(a.data, clips, w, whisper=a.whisper) if r["method"] == "StyleCut"]
    f1 = float(np.mean([r["cut_f1"] for r in rows])) if rows else 0
    if f1 > best_f1:
        best, best_f1 = w, f1
json.dump(best, open(os.path.join(a.data, "weights.json"), "w"), indent=2)
print("best weights", best, "train F1 %.3f" % best_f1)
