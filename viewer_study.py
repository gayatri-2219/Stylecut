"""Local blinded viewer-study web server and summariser for StyleCut.

Usage:
  1. Render StyleCut + baseline videos first:
       python run_experiment.py --data data --out results --test-clips test_clips.txt --render --render-baselines
  2. Launch the study UI in your browser:
       python viewer_study.py --port 8765
  3. Have 6 real participants (P01..P06) complete 12 balanced pairs each.
  4. Print summary stats for the paper:
       python viewer_study.py --summarize
"""
import argparse
import csv
import glob
import http.server
import json
import os
import random
import urllib.parse

RESPONSES_CSV = "results/study_responses.csv"
FIELDNAMES = [
    "participant_id", "style", "clip", "baseline_method", "stylecut_side",
    "stylecut_similarity", "baseline_similarity",
    "stylecut_watchability", "baseline_watchability", "preferred",
]

STYLE_DESCS = {
    "fast_jump": "Fast Jump Style (energetic ~2.5s shots, 1.12x jump cuts, short 3-word captions)",
    "balanced_creator": "Balanced Creator Style (~3.3s shots, mix of hard/jump/dissolve cuts)",
    "calm_narrative": "Calm Narrative Style (~4.3s shots, relaxed pauses, hard cuts & dissolves, 5-word captions)",
}


def discover_trials(videos_dir="results/videos", refs_dir="data/refs"):
    ref_map = {
        "fast_jump": f"/{refs_dir}/ref_fast.mp4",
        "balanced_creator": f"/{refs_dir}/ref_balanced.mp4",
        "calm_narrative": f"/{refs_dir}/ref_calm.mp4",
    }
    trials = []
    for p in sorted(glob.glob(os.path.join(videos_dir, "*.mp4"))):
        base = os.path.splitext(os.path.basename(p))[0]
        if any(base.endswith(f"_{b}") for b in ("B1_silence", "B2_fixed", "B3_random", "StyleCut_prompt")):
            continue
        for st in STYLE_DESCS:
            if base.startswith(st + "_"):
                clip = base[len(st) + 1:]
                for b in ("B1_silence", "B2_fixed", "B3_random"):
                    bp = os.path.join(videos_dir, f"{st}_{clip}_{b}.mp4")
                    if os.path.exists(bp):
                        trials.append({
                            "style": st, "style_desc": STYLE_DESCS[st],
                            "clip": clip, "baseline": b,
                            "ref_url": ref_map.get(st, ""),
                            "sc_url": "/" + p, "base_url": "/" + bp,
                        })
                break
    return trials


def participant_subset(trials, pid, per_participant=12):
    """Deterministic balanced subset of `per_participant` trials across styles & baselines."""
    rng = random.Random(pid)
    by_sb = {}
    for t in trials:
        by_sb.setdefault((t["style"], t["baseline"]), []).append(t)
    picked = []
    keys = sorted(by_sb.keys())
    rng.shuffle(keys)
    idx = 0
    while len(picked) < min(per_participant, len(trials)):
        k = keys[idx % len(keys)]
        pool = [x for x in by_sb[k] if x not in picked]
        if pool:
            picked.append(rng.choice(pool))
        idx += 1
        if idx > len(trials) * 3:
            break
    rng.shuffle(picked)
    return picked


HTML_PAGE = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>StyleCut Blinded Viewer Study (6 Participants)</title>
<style>
  body { font-family: -apple-system, BlinkMacSystemFont, sans-serif; max-width: 1080px; margin: 24px auto; padding: 0 16px; color: #1b2430; }
  .card { border: 1px solid #d7dee8; border-radius: 10px; padding: 16px; margin-bottom: 18px; background: #fafbfd; }
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
  video { width: 100%; border-radius: 8px; background: #000; }
  label { display: block; margin: 8px 0 4px; font-weight: 600; font-size: 14px; }
  select, input, button { padding: 8px 10px; font-size: 14px; border-radius: 6px; border: 1px solid #bcc7d6; }
  button { background: #1e56a0; color: #fff; border: none; cursor: pointer; font-weight: 600; padding: 10px 18px; }
  button:hover { background: #163f78; }
  .badge { display: inline-block; background: #e8eef7; color: #1e4275; padding: 4px 10px; border-radius: 999px; font-size: 13px; font-weight: 600; margin-left: 8px; }
  .warn { color: #b42318; font-weight: 600; margin-left: 12px; }
  .ok { color: #1b6e35; font-weight: 600; margin-left: 12px; }
</style>
</head>
<body>
  <h2>StyleCut Blinded Viewer Evaluation</h2>
  <p>Watch the <b>Reference Style</b> video first, then watch <b>Edit A</b> and <b>Edit B</b> (randomised order). Rate both on 1 (poor) to 5 (excellent). Each participant completes 12 pairs.</p>
  <div class="card">
    <label style="display:inline-block;">Participant ID:
      <select id="pid" onchange="load()">
        <option value="P01">P01</option><option value="P02">P02</option>
        <option value="P03">P03</option><option value="P04">P04</option>
        <option value="P05">P05</option><option value="P06">P06</option>
      </select>
    </label>
    <span class="badge" id="progress">Loading...</span>
    <span class="badge" id="doneCount">Completed: 0 / 12</span>
  </div>
  <div class="card" id="doneBanner" style="display:none;background:#edf7f0;border-color:#9fd3b0;">
    <b>All 12 pairs completed for this participant!</b> Select the next Participant ID above (P01–P06) to continue.
  </div>
  <div class="card" id="refCard">
    <div id="styleTitle" style="font-weight:700;margin-bottom:8px;"></div>
    <video id="refVid" controls style="max-height:260px;"></video>
  </div>
  <div class="row">
    <div class="card">
      <h3>Edit A</h3>
      <video id="vidA" controls></video>
      <label>Style similarity to reference (1–5)</label>
      <select id="simA"><option value="">-- select --</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select>
      <label>Watchability / cut smoothness (1–5)</label>
      <select id="watA"><option value="">-- select --</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select>
    </div>
    <div class="card">
      <h3>Edit B</h3>
      <video id="vidB" controls></video>
      <label>Style similarity to reference (1–5)</label>
      <select id="simB"><option value="">-- select --</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select>
      <label>Watchability / cut smoothness (1–5)</label>
      <select id="watB"><option value="">-- select --</option><option>1</option><option>2</option><option>3</option><option>4</option><option>5</option></select>
    </div>
  </div>
  <div class="card">
    <label>Which edit better matches the reference style and feels more watchable?</label>
    <select id="pref"><option value="">-- select --</option><option value="A">Edit A</option><option value="B">Edit B</option><option value="Tie">Tie</option></select>
    <button onclick="submitTrial()" style="margin-left:16px;">Submit & Next Pair</button>
    <span id="msg"></span>
  </div>
<script>
let trials = [], idx = 0, scSide = "A";
const urlPid = new URLSearchParams(location.search).get("pid");
if (urlPid) document.getElementById("pid").value = urlPid;
async function load() {
  const pid = document.getElementById("pid").value;
  const r = await fetch("/api/trials?pid=" + encodeURIComponent(pid));
  const data = await r.json();
  trials = data.trials;
  idx = data.completed;
  document.getElementById("doneCount").innerText = `Completed: ${data.completed} / ${trials.length}`;
  show();
}
function resetInputs() {
  for (const id of ["simA", "watA", "simB", "watB", "pref"]) document.getElementById(id).value = "";
}
function show() {
  resetInputs();
  if (!trials.length) { document.getElementById("progress").innerText = "No video pairs found."; return; }
  if (idx >= trials.length) {
    document.getElementById("doneBanner").style.display = "block";
    document.getElementById("progress").innerText = "Done";
    return;
  }
  document.getElementById("doneBanner").style.display = "none";
  const t = trials[idx];
  scSide = Math.random() < 0.5 ? "A" : "B";
  document.getElementById("progress").innerText = `Pair ${idx + 1} / ${trials.length} (${t.clip})`;
  document.getElementById("styleTitle").innerText = "Reference: " + t.style_desc;
  document.getElementById("refVid").src = t.ref_url;
  document.getElementById("vidA").src = scSide === "A" ? t.sc_url : t.base_url;
  document.getElementById("vidB").src = scSide === "B" ? t.sc_url : t.base_url;
}
async function submitTrial() {
  const pid = document.getElementById("pid").value;
  const simA = document.getElementById("simA").value, simB = document.getElementById("simB").value;
  const watA = document.getElementById("watA").value, watB = document.getElementById("watB").value;
  const prefAB = document.getElementById("pref").value;
  const msg = document.getElementById("msg");
  if (!simA || !watA || !simB || !watB || !prefAB) {
    msg.className = "warn"; msg.innerText = "Please select all ratings before submitting.";
    return;
  }
  const t = trials[idx];
  const pref = prefAB === "Tie" ? "Tie" : (prefAB === scSide ? "StyleCut" : "Baseline");
  const payload = {
    participant_id: pid,
    style: t.style, clip: t.clip, baseline_method: t.baseline, stylecut_side: scSide,
    stylecut_similarity: scSide === "A" ? +simA : +simB,
    baseline_similarity: scSide === "A" ? +simB : +simA,
    stylecut_watchability: scSide === "A" ? +watA : +watB,
    baseline_watchability: scSide === "A" ? +watB : +watA,
    preferred: pref,
  };
  await fetch("/api/submit", { method: "POST", headers: {"Content-Type":"application/json"}, body: JSON.stringify(payload) });
  msg.className = "ok"; msg.innerText = "Saved!";
  idx += 1;
  document.getElementById("doneCount").innerText = `Completed: ${idx} / ${trials.length}`;
  show();
}
load();
</script>
</body>
</html>
"""


def summarize(csv_path=RESPONSES_CSV):
    import numpy as np
    if not os.path.exists(csv_path):
        print(f"No responses yet at {csv_path}. Run `python viewer_study.py` to collect ratings.")
        return
    rows = list(csv.DictReader(open(csv_path)))
    if not rows:
        print("Responses CSV is empty.")
        return
    pids = sorted({r["participant_id"] for r in rows})
    sc_sim = np.array([float(r["stylecut_similarity"]) for r in rows])
    ba_sim = np.array([float(r["baseline_similarity"]) for r in rows])
    sc_wat = np.array([float(r["stylecut_watchability"]) for r in rows])
    ba_wat = np.array([float(r["baseline_watchability"]) for r in rows])
    prefs = [r["preferred"] for r in rows]
    print(f"Participants: {len(pids)} ({', '.join(pids)}), Total paired ratings: {len(rows)}")
    print(f"Style Similarity (1-5): StyleCut = {sc_sim.mean():.2f} +/- {sc_sim.std():.2f} | Baselines = {ba_sim.mean():.2f} +/- {ba_sim.std():.2f}")
    print(f"Watchability     (1-5): StyleCut = {sc_wat.mean():.2f} +/- {sc_wat.std():.2f} | Baselines = {ba_wat.mean():.2f} +/- {ba_wat.std():.2f}")
    print(f"Preference: StyleCut = {100*prefs.count('StyleCut')/len(prefs):.1f}%, Baseline = {100*prefs.count('Baseline')/len(prefs):.1f}%, Tie = {100*prefs.count('Tie')/len(prefs):.1f}%")
    for b in ("B1_silence", "B2_fixed", "B3_random"):
        br = [r for r in rows if r["baseline_method"] == b]
        if br:
            bp = [r["preferred"] for r in br]
            print(f"  vs {b:10s} (n={len(br):2d}): StyleCut pref = {100*bp.count('StyleCut')/len(bp):.1f}%, sim {np.mean([float(r['stylecut_similarity']) for r in br]):.2f} vs {np.mean([float(r['baseline_similarity']) for r in br]):.2f}")


def serve(port, per_participant=12):
    all_trials = discover_trials()

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if u.path == "/":
                body = HTML_PAGE.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif u.path == "/api/trials":
                qs = urllib.parse.parse_qs(u.query)
                pid = (qs.get("pid") or ["P01"])[0]
                subset = participant_subset(all_trials, pid, per_participant=per_participant)
                completed = 0
                if os.path.exists(RESPONSES_CSV):
                    completed = sum(1 for r in csv.DictReader(open(RESPONSES_CSV)) if r["participant_id"] == pid)
                body = json.dumps({"trials": subset, "completed": completed}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                super().do_GET()

        def do_POST(self):
            if urllib.parse.urlparse(self.path).path != "/api/submit":
                self.send_error(404)
                return
            ln = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(ln).decode("utf-8"))
            os.makedirs(os.path.dirname(RESPONSES_CSV), exist_ok=True)
            exists = os.path.exists(RESPONSES_CSV)
            with open(RESPONSES_CSV, "a", newline="") as f:
                wr = csv.DictWriter(f, fieldnames=FIELDNAMES)
                if not exists:
                    wr.writeheader()
                wr.writerow({k: data[k] for k in FIELDNAMES})
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok")

    print(f"Viewer study running at http://localhost:{port} ({len(all_trials)} pairs; {per_participant} balanced pairs per participant P01-P06)")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--per-participant", type=int, default=12)
    ap.add_argument("--summarize", action="store_true")
    a = ap.parse_args()
    if a.summarize:
        summarize()
    else:
        serve(a.port, per_participant=a.per_participant)
