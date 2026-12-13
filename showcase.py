"""StyleCut — AI Video Editing Studio web app.

Features:
  - Upload your own raw video or select existing clips
  - Generate an Edit Fingerprint from a text prompt (Ollama) including caption font & colour
  - Automatic speech noise reduction (FFmpeg afftdn + highpass + loudnorm)
  - Keyword-matched B-roll cutaways, jump/hard/dissolve transitions, and vibe captions
  - Download rendered MP4 + inspect Edit Fingerprint JSON & benchmark results

Usage:
  .venv/bin/python showcase.py --port 8765
"""
import argparse
import csv
import glob
import http.server
import json
import os
import re
import time
import urllib.parse
import numpy as np
from stylecut import preprocess, prompt2style, select_cuts
from stylecut.render import render


def list_clips():
    out = []
    for p in sorted(glob.glob("data/raw/*.mp4")):
        out.append({"id": "raw:" + os.path.splitext(os.path.basename(p))[0], "label": os.path.basename(p) + " (library)"})
    for p in sorted(glob.glob("data/uploads/*")):
        if p.lower().endswith((".mp4", ".mov", ".webm", ".mkv", ".m4v")):
            out.append({"id": "up:" + os.path.basename(p), "label": os.path.basename(p) + " (uploaded)"})
    return out


def resolve_clip_path(clip_id):
    if clip_id.startswith("up:"):
        fname = os.path.basename(clip_id[3:])
        return os.path.join("data", "uploads", fname)
    name = os.path.basename(clip_id[4:] if clip_id.startswith("raw:") else clip_id)
    if not name.endswith(".mp4"):
        name += ".mp4"
    return os.path.join("data", "raw", name)


def load_results():
    summary = list(csv.DictReader(open("results/results_summary.csv"))) if os.path.exists("results/results_summary.csv") else []
    study = {}
    if os.path.exists("results/study_responses.csv"):
        rows = list(csv.DictReader(open("results/study_responses.csv")))
        if rows:
            prefs = [r["preferred"] for r in rows]
            study = {
                "participants": len({r["participant_id"] for r in rows}),
                "total": len(rows),
                "sc_sim": round(float(np.mean([float(r["stylecut_similarity"]) for r in rows])), 2),
                "base_sim": round(float(np.mean([float(r["baseline_similarity"]) for r in rows])), 2),
                "sc_wat": round(float(np.mean([float(r["stylecut_watchability"]) for r in rows])), 2),
                "base_wat": round(float(np.mean([float(r["baseline_watchability"]) for r in rows])), 2),
                "sc_pref": round(100.0 * prefs.count("StyleCut") / len(prefs), 1),
                "base_pref": round(100.0 * prefs.count("Baseline") / len(prefs), 1),
                "tie_pref": round(100.0 * prefs.count("Tie") / len(prefs), 1),
            }
    return {"summary": summary, "study": study, "clips": list_clips()}


HTML = """<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>StyleCut — AI Video Editing Studio</title>
<style>
  * { box-sizing: border-box; }
  body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; margin: 0; background: #ffffff; color: #0f172a; }
  header { background: #ffffff; border-bottom: 1px solid #e2e8f0; padding: 20px 32px; display: flex; justify-content: space-between; align-items: center; }
  header h1 { margin: 0 0 4px; font-size: 24px; letter-spacing: -0.3px; color: #0f172a; }
  header p { margin: 0; color: #475569; font-size: 13.5px; }
  main { max-width: 1240px; margin: 22px auto; padding: 0 20px 48px; }
  .card { background: #ffffff; border: 1px solid #e2e8f0; border-radius: 14px; padding: 20px; margin-bottom: 20px; box-shadow: 0 1px 4px rgba(15,23,42,0.04); }
  h2 { margin: 0 0 14px; font-size: 18px; color: #0f172a; }
  .grid4 { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }
  .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  .vidbox { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 12px; }
  .vidbox h3 { margin: 0 0 8px; font-size: 14px; color: #1e293b; }
  video { width: 100%; border-radius: 8px; background: #000; }
  label { display: block; font-weight: 600; font-size: 13px; margin: 11px 0 5px; color: #334155; }
  input, select, textarea, button { font-size: 14px; padding: 9px 12px; border-radius: 8px; border: 1px solid #cbd5e1; background: #ffffff; color: #0f172a; width: 100%; }
  input[type="file"] { padding: 7px; }
  .btn-primary { background: #1d4ed8; color: #ffffff; border: none; font-weight: 600; cursor: pointer; margin-top: 14px; padding: 11px; }
  .btn-primary:hover { background: #1e40af; }
  .btn-primary:disabled { opacity: 0.6; cursor: wait; }
  .btn-secondary { display: inline-block; background: #f1f5f9; color: #1e293b; border: 1px solid #cbd5e1; text-decoration: none; font-weight: 600; padding: 8px 14px; border-radius: 8px; font-size: 13px; margin-top: 10px; cursor: pointer; }
  .btn-secondary:hover { background: #e2e8f0; }
  pre { background: #f8fafc; color: #0f172a; padding: 12px; border-radius: 8px; font-size: 12px; overflow: auto; max-height: 270px; border: 1px solid #e2e8f0; }
  table { width: 100%; border-collapse: collapse; font-size: 13px; }
  th, td { border: 1px solid #e2e8f0; padding: 8px 10px; text-align: left; }
  th { background: #1e3a8a; color: #ffffff; }
  tr:nth-child(even) { background: #f8fafc; }
  .tag { display: inline-block; background: #eff6ff; color: #1d4ed8; border: 1px solid #bfdbfe; padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; margin: 4px 6px 0 0; }
  .upload-row { display: grid; grid-template-columns: 1fr auto; gap: 8px; align-items: center; }
  img.fig { width: 100%; border: 1px solid #e2e8f0; border-radius: 8px; margin-top: 8px; background: #ffffff; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
  .chip { background: #f1f5f9; border: 1px solid #cbd5e1; color: #334155; padding: 4px 9px; border-radius: 999px; font-size: 12px; cursor: pointer; width: auto; }
  .chip:hover { background: #e2e8f0; }
</style>
</head>
<body>
<header>
  <div>
    <h1>StyleCut &mdash; AI Video Editing Studio</h1>
    <p>Upload raw footage, describe any editing rhythm, font, or colour, and render cleanly with speech-safe cuts, noise reduction, and B-roll.</p>
  </div>
</header>
<main>
  <div class="card">
    <h2>AI Edit Studio</h2>
    <div class="grid2">
      <div>
        <label>Upload Your Own Video (.mp4 / .mov / .webm)</label>
        <div class="upload-row">
          <input type="file" id="uploadFile" accept="video/*">
          <button type="button" class="btn-secondary" style="margin-top:0;width:auto;" onclick="uploadVideo()">Upload</button>
        </div>
        <div id="upStatus" style="font-size:12px;color:#15803d;margin-top:4px;font-weight:600;"></div>

        <label>Active Source Clip</label>
        <select id="clip"></select>

        <label>Describe Editing Style (cuts, pacing, caption font &amp; colour)</label>
        <textarea id="prompt" rows="3">fast jump cuts, short 3-word captions, tight pauses, energetic, caption font times new roman and colour pink</textarea>
        <div class="chips">
          <button type="button" class="chip" onclick="setPrompt('fast jump cuts, short 3-word captions, tight pauses, energetic, caption font times new roman and colour pink')">Fast + Pink Times New Roman</button>
          <button type="button" class="chip" onclick="setPrompt('balanced explainer around 3.3s shots, cyan avenir captions, mix of hard and jump cuts')">Balanced + Cyan Avenir</button>
          <button type="button" class="chip" onclick="setPrompt('calm documentary pacing, relaxed pauses, dissolves, ivory georgia captions')">Calm + Dissolves + Georgia</button>
        </div>

        <div class="grid2" style="gap:12px;">
          <div>
            <label>B-Roll Cutaways</label>
            <select id="broll">
              <option value="yes" selected>Enabled (keyword-matched)</option>
              <option value="no">Disabled (speaker only)</option>
            </select>
          </div>
          <div>
            <label>Background Noise Reduction</label>
            <select id="denoise">
              <option value="yes" selected>Enabled (Clean speech)</option>
              <option value="no">Original Audio</option>
            </select>
          </div>
        </div>

        <button class="btn-primary" id="runBtn" onclick="runLive()">Render Edited Video</button>
        <div id="status" style="margin-top:10px;font-size:13px;font-weight:600;color:#1d4ed8;"></div>
        <h3 style="margin-top:14px;font-size:14px;color:#334155;">Generated Edit Fingerprint JSON</h3>
        <pre id="fpOut">Click "Render Edited Video" to generate your edit...</pre>
      </div>
      <div>
        <h3 style="margin-top:0;font-size:14px;color:#334155;">Edited Output Preview</h3>
        <video id="liveVid" controls style="min-height:280px;"></video>
        <div id="edlMeta" style="margin-top:8px;"></div>
        <a id="dlBtn" class="btn-secondary" style="display:none;" download="stylecut_edit.mp4">Download Edited MP4</a>
      </div>
    </div>
  </div>

  <div class="card">
    <h2>Style Presets &amp; Before / After Examples</h2>
    <div class="grid4">
      <div class="vidbox">
        <h3>Raw Input (clip05 — Unedited)</h3>
        <video controls src="/data/raw/clip05.mp4"></video>
        <p style="font-size:12px;color:#475569;">Original 25s clip: unedited pauses, no zoom cuts, no captions.</p>
      </div>
      <div class="vidbox">
        <h3>Fast Jump + Energetic + B-Roll</h3>
        <video controls src="/results/demo_fast_broll.mp4"></video>
        <p style="font-size:12px;color:#475569;">6 cuts, 1.12x jump punch-ins, yellow Impact pills, crowd B-roll.</p>
      </div>
      <div class="vidbox">
        <h3>Balanced Creator + Avenir + B-Roll</h3>
        <video controls src="/results/demo_balanced_broll.mp4"></video>
        <p style="font-size:12px;color:#475569;">10 cuts (clip08), navy/cyan Avenir pills, Wikipedia &amp; library B-roll.</p>
      </div>
      <div class="vidbox">
        <h3>Calm Narrative + Dissolves + Georgia</h3>
        <video controls src="/results/demo_calm_broll.mp4"></video>
        <p style="font-size:12px;color:#475569;">9 cuts (clip09), xfade dissolves, Georgia Italic captions, B-roll.</p>
      </div>
    </div>
  </div>

  <div class="card">
    <h2>Evaluation Benchmarks &amp; Architecture</h2>
    <div id="studyBadges" style="margin-bottom:12px;"></div>
    <table>
      <thead><tr><th>Method</th><th>n</th><th>Cut F1 (&uarr;)</th><th>Caption Err ms (&darr;)</th><th>Pacing RMSE (&darr;)</th><th>Transition JSD (&darr;)</th><th>In-Word Rate (&darr;)</th><th>RTF (&darr;)</th></tr></thead>
      <tbody id="resBody"></tbody>
    </table>
    <div class="grid2" style="margin-top:16px;">
      <div><b>System Architecture</b><img class="fig" src="/fig1_architecture.png"></div>
      <div><b>Cut Placement on Held-Out clip05</b><img class="fig" src="/fig2_timeline_example.png"></div>
    </div>
    <div style="margin-top:14px;"><b>Per-Style Cut F1, Speech Safety &amp; Viewer Preference</b><img class="fig" src="/fig3_results_charts.png"></div>
  </div>
</main>
<script>
function setPrompt(t) { document.getElementById("prompt").value = t; }

async function refreshClips(selectId) {
  const r = await fetch("/api/info");
  const d = await r.json();
  const sel = document.getElementById("clip");
  sel.innerHTML = "";
  for (const c of d.clips) {
    const o = document.createElement("option");
    o.value = c.id; o.textContent = c.label;
    if (selectId ? c.id === selectId : c.id === "raw:clip05") o.selected = true;
    sel.appendChild(o);
  }
  return d;
}

async function init() {
  const d = await refreshClips(null);
  const tb = document.getElementById("resBody");
  for (const row of d.summary) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td><b>${row.method}</b></td><td>${row.n}</td><td>${row.cut_f1}</td><td>${row.caption_err_ms}</td><td>${row.pacing_rmse}</td><td>${row.transition_jsd}</td><td>${row.in_word_rate}</td><td>${row.rtf}</td>`;
    tb.appendChild(tr);
  }
  if (d.study && d.study.total) {
    const s = d.study;
    document.getElementById("studyBadges").innerHTML =
      `<span class="tag">Viewer Study: ${s.participants} Participants (${s.total} Pairs)</span>` +
      `<span class="tag">Watchability: ${s.sc_wat} vs ${s.base_wat}</span>` +
      `<span class="tag">Overall Preference: ${s.sc_pref}% StyleCut vs ${s.base_pref}% Baselines (${s.tie_pref}% Tie)</span>`;
  }
}

async function uploadVideo() {
  const inp = document.getElementById("uploadFile");
  const st = document.getElementById("upStatus");
  if (!inp.files.length) { st.textContent = "Choose a video file first."; return; }
  const f = inp.files[0];
  st.textContent = "Uploading " + f.name + "...";
  const r = await fetch("/api/upload?name=" + encodeURIComponent(f.name), {
    method: "POST",
    headers: {"Content-Type": "application/octet-stream"},
    body: f,
  });
  const d = await r.json();
  if (!r.ok) { st.textContent = "Upload error: " + (d.error || "failed"); return; }
  await refreshClips(d.clip_id);
  st.textContent = "Uploaded " + d.filename + " and selected!";
}

async function runLive() {
  const btn = document.getElementById("runBtn");
  const st = document.getElementById("status");
  btn.disabled = true;
  st.textContent = "Transcribing, selecting cuts, cleaning audio, and rendering video...";
  try {
    const r = await fetch("/api/edit", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({
        clip: document.getElementById("clip").value,
        prompt: document.getElementById("prompt").value,
        broll: document.getElementById("broll").value === "yes",
        denoise: document.getElementById("denoise").value === "yes",
      }),
    });
    const d = await r.json();
    if (!r.ok) throw new Error(d.error || "Request failed");
    document.getElementById("fpOut").textContent = JSON.stringify(d.fp, null, 2);
    const vurl = d.video_url + "?t=" + Date.now();
    document.getElementById("liveVid").src = vurl;
    const dl = document.getElementById("dlBtn");
    dl.href = vurl;
    dl.style.display = "inline-block";
    document.getElementById("edlMeta").innerHTML =
      `<span class="tag">${d.n_cuts} Cuts</span>` +
      `<span class="tag">Font: ${d.font || d.vibe}</span>` +
      `<span class="tag">Colour: ${d.color || "default"}</span>` +
      `<span class="tag">Noise Clean: ${d.denoise ? "ON" : "OFF"}</span>` +
      `<span class="tag">B-Roll: ${d.n_broll}</span>` +
      `<span class="tag">Time: ${d.elapsed_s}s</span>`;
    st.textContent = "Done! Preview ready.";
  } catch (e) {
    st.textContent = "Error: " + e.message;
  } finally {
    btn.disabled = false;
  }
}
init();
</script>
</body>
</html>
"""


def serve(port):
    os.makedirs("data/uploads", exist_ok=True)

    class Handler(http.server.SimpleHTTPRequestHandler):
        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            if u.path == "/":
                body = HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif u.path == "/api/info":
                body = json.dumps(load_results()).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            else:
                super().do_GET()

        def do_POST(self):
            u = urllib.parse.urlparse(self.path)
            if u.path == "/api/upload":
                try:
                    qs = urllib.parse.parse_qs(u.query)
                    raw_name = (qs.get("name") or ["upload.mp4"])[0]
                    clean_name = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(raw_name))
                    if not clean_name.lower().endswith((".mp4", ".mov", ".webm", ".mkv", ".m4v")):
                        clean_name += ".mp4"
                    ln = int(self.headers.get("Content-Length", 0))
                    data = self.rfile.read(ln)
                    dest = os.path.join("data", "uploads", clean_name)
                    with open(dest, "wb") as f:
                        f.write(data)
                    body = json.dumps({"clip_id": "up:" + clean_name, "filename": clean_name}).encode("utf-8")
                    self.send_response(200)
                except Exception as e:
                    body = json.dumps({"error": str(e)}).encode("utf-8")
                    self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if u.path != "/api/edit":
                self.send_error(404)
                return
            try:
                ln = int(self.headers.get("Content-Length", 0))
                req = json.loads(self.rfile.read(ln).decode("utf-8"))
                raw_path = resolve_clip_path(req.get("clip", "raw:clip05"))
                if not os.path.exists(raw_path):
                    raise ValueError(f"Clip not found: {raw_path}")
                t0 = time.time()
                fp, info = prompt2style.translate(req.get("prompt", "fast jump cuts"))
                sig = preprocess.run(raw_path, "cache", "base")
                w = json.load(open("data/weights.json")) if os.path.exists("data/weights.json") else None
                cuts = select_cuts.select(sig, fp, w)
                out_rel = "results/studio_live.mp4"
                edl = render(
                    raw_path, sig, fp, cuts, out_rel,
                    broll_dir="data/broll" if req.get("broll", True) else None,
                    denoise=bool(req.get("denoise", True)),
                )
                cap_cfg = fp.get("caption", {})
                resp = {
                    "fp": fp, "info": info, "n_cuts": len(cuts), "vibe": edl["caption_vibe"],
                    "font": cap_cfg.get("font"), "color": cap_cfg.get("color"),
                    "denoise": bool(req.get("denoise", True)),
                    "n_broll": sum(1 for s in edl["segments"] if s.get("broll")),
                    "video_url": "/" + out_rel, "elapsed_s": round(time.time() - t0, 2),
                }
                body = json.dumps(resp).encode("utf-8")
                self.send_response(200)
            except Exception as e:
                body = json.dumps({"error": str(e)}).encode("utf-8")
                self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    print(f"StyleCut AI Video Editing Studio live at http://127.0.0.1:{port}")
    http.server.ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args()
    serve(a.port)
