"""Run StyleCut and the baselines on test clips and write results CSVs.

Layout:
  data/raw/clip01.mp4
  data/fingerprints/<style>.json              (measured from reference/training edits)
  data/targets/<style>/clip01.json            {"cuts":[...], "captions":[{"start":..}], "transitions":{..}}
                                              (cut/caption times on the RAW clip timeline)
Usage:
  python run_experiment.py --data data --out results --test-clips test_clips.txt [--render]
"""
import argparse, csv, glob, json, os, time
import numpy as np
from stylecut import preprocess, fingerprint, select_cuts, captions, baselines, evaluate as ev
from stylecut.render import build_edl, render, transition_shares


def methods(sig, fp, w):
    t0 = time.time()
    sc = select_cuts.select(sig, fp, w)
    units = captions.build_units(sig["words"], fp)
    segs = build_edl(sc, sig["words"], sig["duration"], fp["pause_target_s"], fp.get("transitions"))
    sc_tr = transition_shares(segs)
    t_sc = time.time() - t0
    base_fp = {**fp, "caption": fingerprint.DEFAULT_CAPTION}
    base_units = [u["onset"] for u in captions.build_units(sig["words"], base_fp)]
    hard_tr = {"hard": 1.0, "jump": 0.0, "dissolve": 0.0}
    return {
        "StyleCut": (sc, [u["onset"] for u in units], t_sc, sc_tr),
        "B1_silence": (baselines.b1_silence(sig), base_units, 0.0, hard_tr),
        "B2_fixed": (baselines.b2_fixed_interval(sig, fp), base_units, 0.0, hard_tr),
        "B3_random": (baselines.b3_random(sig, fp), base_units, 0.0, hard_tr),
    }


def score(name, cuts, cap_on, tgt, sig, t_extra, pred_tr):
    p, r, f1 = ev.cut_f1(cuts, tgt["cuts"])
    T = sig["duration"]
    return {"method": name, "precision": p, "recall": r, "cut_f1": f1,
            "caption_err_ms": ev.caption_error_ms(cap_on, [c["start"] for c in tgt.get("captions", [])]),
            "pacing_rmse": ev.pacing_rmse(cuts, tgt["cuts"], T),
            "transition_jsd": ev.jsd(pred_tr, tgt.get("transitions", {"hard": 1.0})),
            "in_word_rate": ev.in_word_rate(cuts, sig["words"]),
            "rtf": (sig.get("proc_seconds", 0) + t_extra) / T, "n_cuts": len(cuts)}


def run(data, clips, w=None, render_dir=None, cache="cache", whisper="base", render_baselines=False):
    rows = []
    for fpath in sorted(glob.glob(os.path.join(data, "fingerprints", "*.json"))):
        style = os.path.splitext(os.path.basename(fpath))[0]
        fp = fingerprint.load(fpath)
        ppath = os.path.join(data, "prompt_fingerprints", style + ".json")
        p_fp = fingerprint.load(ppath) if os.path.exists(ppath) else None
        for clip in clips:
            video = glob.glob(os.path.join(data, "raw", clip + ".*"))[0]
            tpath = os.path.join(data, "targets", style, clip + ".json")
            if not os.path.exists(tpath):
                continue
            tgt = json.load(open(tpath))
            sig = preprocess.run(video, cache, whisper)
            eval_items = list(methods(sig, fp, w).items())
            if p_fp is not None:
                t0 = time.time()
                p_sc = select_cuts.select(sig, p_fp, w)
                p_units = captions.build_units(sig["words"], p_fp)
                p_segs = build_edl(p_sc, sig["words"], sig["duration"], p_fp["pause_target_s"], p_fp.get("transitions"))
                p_tr = transition_shares(p_segs)
                eval_items.append(("StyleCut_prompt", (p_sc, [u["onset"] for u in p_units], time.time() - t0, p_tr)))
            for name, (cuts, cap_on, t, pred_tr) in eval_items:
                rows.append({"style": style, "clip": clip, **score(name, cuts, cap_on, tgt, sig, t, pred_tr)})
                if render_dir and (name == "StyleCut" or render_baselines):
                    os.makedirs(render_dir, exist_ok=True)
                    fname = f"{style}_{clip}.mp4" if name == "StyleCut" else f"{style}_{clip}_{name}.mp4"
                    out_p = os.path.join(render_dir, fname)
                    if not os.path.exists(out_p):
                        use_fp = fp if name == "StyleCut" else (p_fp if name == "StyleCut_prompt" else {**fp, "caption": fingerprint.DEFAULT_CAPTION, "transitions": {"hard": 1.0, "jump": 0.0, "dissolve": 0.0}})
                        render(video, sig, use_fp, cuts, out_p, render_dir)
    return rows


def summarise(rows):
    cols = ["cut_f1", "caption_err_ms", "pacing_rmse", "transition_jsd", "in_word_rate", "rtf"]
    out = []
    for m in dict.fromkeys(r["method"] for r in rows):
        rs = [r for r in rows if r["method"] == m]
        d = {"method": m, "n": len(rs)}
        for c in cols:
            v = np.array([r[c] for r in rs], float)
            d[c] = f"{np.nanmean(v):.3f} +/- {np.nanstd(v):.3f}"
        out.append(d)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data"); ap.add_argument("--out", default="results")
    ap.add_argument("--test-clips", help="text file, one clip name per line (default: all)")
    ap.add_argument("--render", action="store_true"); ap.add_argument("--render-baselines", action="store_true")
    ap.add_argument("--whisper", default="base")
    a = ap.parse_args()
    clips = sorted([l.strip() for l in open(a.test_clips) if l.strip()] if a.test_clips else
                   [os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(a.data, "raw", "*"))])
    w = json.load(open(os.path.join(a.data, "weights.json"))) if os.path.exists(os.path.join(a.data, "weights.json")) else None
    rows = run(a.data, clips, w, os.path.join(a.out, "videos") if a.render else None, whisper=a.whisper, render_baselines=a.render_baselines)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "results_per_clip.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys())); wr.writeheader(); wr.writerows(rows)
    summ = summarise(rows)
    with open(os.path.join(a.out, "results_summary.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(summ[0].keys())); wr.writeheader(); wr.writerows(summ)
    for s in summ:
        print(s)
