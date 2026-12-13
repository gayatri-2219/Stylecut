"""Edit one raw video in a given style.

  # style from a reference video + your logged cuts (and optional captions)
  python run_stylecut.py fingerprint --ref ref.mp4 --cuts ref_cuts.csv [--captions ref_caps.csv] --out fp.json
  # style from a text prompt
  python run_stylecut.py prompt --text "fast cuts, bold captions" --out fp.json
  # apply a fingerprint to raw footage
  python run_stylecut.py edit --raw raw.mp4 --fp fp.json --out edited.mp4
"""
import argparse, json
from stylecut import preprocess, fingerprint, select_cuts, prompt2style
from stylecut.render import render

ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
f = sub.add_parser("fingerprint"); f.add_argument("--ref", required=True); f.add_argument("--cuts", required=True)
f.add_argument("--captions"); f.add_argument("--out", required=True); f.add_argument("--whisper", default="base")
p = sub.add_parser("prompt"); p.add_argument("--text", required=True); p.add_argument("--out", required=True)
e = sub.add_parser("edit"); e.add_argument("--raw", required=True); e.add_argument("--fp", required=True)
e.add_argument("--out", required=True); e.add_argument("--whisper", default="base")
e.add_argument("--no-captions", action="store_true")
e.add_argument("--broll-dir", default="data/broll"); e.add_argument("--no-broll", action="store_true")
e.add_argument("--denoise", action="store_true")
a = ap.parse_args()

if a.cmd == "fingerprint":
    sig = preprocess.run(a.ref, "cache", a.whisper)
    times, types = fingerprint.read_cuts_csv(a.cuts)
    caps = fingerprint.read_captions_csv(a.captions) if a.captions else None
    fingerprint.save(fingerprint.measure(sig, times, types, caps), a.out)
elif a.cmd == "prompt":
    fp, info = prompt2style.translate(a.text)
    json.dump(fp, open(a.out, "w"), indent=2); print(info)
else:
    sig = preprocess.run(a.raw, "cache", a.whisper)
    fp = fingerprint.load(a.fp)
    cuts = select_cuts.select(sig, fp)
    edl = render(a.raw, sig, fp, cuts, a.out, captions_on=not a.no_captions, broll_dir=None if a.no_broll else a.broll_dir, denoise=a.denoise)
    n_broll = sum(1 for s in edl["segments"] if s.get("broll"))
    print(f"{len(cuts)} cuts, {n_broll} b-roll cutaways, vibe={edl['caption_vibe']} -> {a.out}")
