"""Stage 5: Edit Decision List (EDL) + FFmpeg rendering.

Cuts are placed in pauses (shortened to fp["pause_target_s"]).
Transitions follow fp["transitions"] (hard, jump with 1.12x punch-in alternation,
and dissolve rendered via FFmpeg xfade + acrossfade).
"""
import json
import os
import subprocess
from . import broll as br
from . import captions as cap


def _allocate_transitions(n, shares):
    """Assign `n` boundary transition types matching `shares` via even interleaving."""
    if n <= 0:
        return []
    names = ("hard", "jump", "dissolve")
    weights = [max(float(shares.get(k, 0.0)), 0.0) for k in names]
    tot = sum(weights)
    if tot <= 0:
        return ["hard"] * n
    probs = [w / tot for w in weights]
    raw = [p * n for p in probs]
    counts = [int(x) for x in raw]
    rem = n - sum(counts)
    for idx in sorted(range(3), key=lambda i: raw[i] - counts[i], reverse=True)[:rem]:
        counts[idx] += 1
    # Spread minority transitions evenly rather than clumping at start/end.
    order = ["hard"] * n
    positions = list(range(n))
    for k, name in ((1, "jump"), (2, "dissolve")):
        cnt = counts[k]
        if cnt <= 0 or not positions:
            continue
        chosen = []
        step = len(positions) / cnt
        for j in range(cnt):
            chosen.append(positions[min(int((j + 0.5) * step), len(positions) - 1)])
        chosen_set = set(chosen)
        for pos in chosen_set:
            order[pos] = name
        positions = [p for p in positions if p not in chosen_set]
    return order


def build_edl(cuts, words, T, pause_target, transitions=None):
    """Return a list of segments {src_in, src_out, zoom, transition_after, dissolve_s}."""
    bounds = []
    for c in sorted(cuts):
        gap = next(((a["end"], b["start"]) for a, b in zip(words[:-1], words[1:])
                    if a["end"] <= c <= b["start"]), None)
        if gap and gap[1] - gap[0] > pause_target:
            out_t, in_t = gap[0] + pause_target / 2, gap[1] - pause_target / 2
        else:
            out_t = in_t = c
        bounds.append((out_t, in_t))
    segs, start = [], 0.0
    for out_t, in_t in bounds:
        segs.append({"src_in": round(start, 4), "src_out": round(out_t, 4)})
        start = in_t
    segs.append({"src_in": round(start, 4), "src_out": round(T, 4)})
    segs = [s for s in segs if s["src_out"] - s["src_in"] > 0.08]
    if not segs:
        segs = [{"src_in": 0.0, "src_out": round(T, 4)}]

    n_trans = len(segs) - 1
    tr_list = _allocate_transitions(n_trans, transitions or {"hard": 1.0})
    zoom = 1.0
    segs[0]["zoom"] = zoom
    for i in range(n_trans):
        tr = tr_list[i]
        d_cur = segs[i]["src_out"] - segs[i]["src_in"]
        d_nxt = segs[i + 1]["src_out"] - segs[i + 1]["src_in"]
        dissolve_s = 0.0
        if tr == "dissolve":
            cand_d = round(min(0.28, 0.35 * min(d_cur, d_nxt)), 3)
            if cand_d >= 0.08:
                dissolve_s = cand_d
            else:
                tr = "hard"
        elif tr == "jump":
            zoom = 1.12 if zoom == 1.0 else 1.0
        segs[i]["transition_after"] = tr
        segs[i]["dissolve_s"] = dissolve_s
        segs[i + 1]["zoom"] = zoom
    segs[-1]["transition_after"] = None
    segs[-1]["dissolve_s"] = 0.0

    out_cursor = 0.0
    for s in segs:
        s["out_start"] = round(out_cursor, 4)
        out_cursor += (s["src_out"] - s["src_in"]) - s["dissolve_s"]
    return segs


def transition_shares(segs):
    """Actual transition proportions produced in `segs`."""
    trs = [s["transition_after"] for s in segs[:-1] if s.get("transition_after")]
    if not trs:
        return {"hard": 1.0, "jump": 0.0, "dissolve": 0.0}
    return {k: round(trs.count(k) / len(trs), 4) for k in ("hard", "jump", "dissolve")}


def to_output_time(t, segs):
    for s in segs:
        out_start = s.get("out_start", 0.0)
        if t < s["src_in"]:
            return out_start
        if t <= s["src_out"]:
            return out_start + (t - s["src_in"])
    last = segs[-1]
    return last.get("out_start", 0.0) + (last["src_out"] - last["src_in"])


def _has_libass():
    out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
    return " subtitles " in out


def render(video, sig, fp, cuts, out_path, work_dir="out", captions_on=True, broll_dir="data/broll", denoise=False):
    os.makedirs(work_dir, exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    W, H, T = sig["width"], sig["height"], sig["duration"]
    fps = float(sig.get("fps") or 30.0)
    segs = build_edl(cuts, sig["words"], T, fp["pause_target_s"], fp.get("transitions"))
    if broll_dir:
        br.assign_broll(segs, sig["words"], broll_dir)
    units = []
    if captions_on:
        for u in cap.build_units(sig["words"], fp):
            st = to_output_time(u["onset"], segs)
            en = to_output_time(u["end"], segs)
            if en > st + 0.02:
                units.append({**u, "start": round(st, 3), "end": round(en, 3)})
    vibe = cap.infer_caption_vibe(fp)
    edl = {"video": video, "segments": segs, "transitions_used": transition_shares(segs),
           "caption_vibe": vibe, "captions": units, "fingerprint": fp}
    base = os.path.splitext(os.path.basename(out_path))[0]
    json.dump(edl, open(os.path.join(work_dir, base + ".edl.json"), "w"), indent=2)

    broll_paths = []
    for s in segs:
        bp = (s.get("broll") or {}).get("path")
        if bp and bp not in broll_paths:
            broll_paths.append(bp)
    broll_idx = {bp: i + 1 for i, bp in enumerate(broll_paths)}
    ff_inputs = ["-i", video]
    for bp in broll_paths:
        ff_inputs += ["-stream_loop", "-1", "-i", bp]

    parts = []
    for i, s in enumerate(segs):
        d = s["src_out"] - s["src_in"]
        bp = (s.get("broll") or {}).get("path")
        if bp:
            in_i = broll_idx[bp]
            v = (f"[{in_i}:v]trim=start=0:end={d:.3f},setpts=PTS-STARTPTS,"
                 f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},"
                 f"fps={fps:.3f},format=yuv420p,setsar=1,settb=AVTB")
        else:
            v = f"[0:v]trim=start={s['src_in']:.3f}:end={s['src_out']:.3f},setpts=PTS-STARTPTS"
            if s["zoom"] > 1.0:
                v += f",crop=iw/{s['zoom']}:ih/{s['zoom']},scale={W}:{H}"
            v += f",fps={fps:.3f},format=yuv420p,setsar=1,settb=AVTB"
        a = (f"[0:a]atrim=start={s['src_in']:.3f}:end={s['src_out']:.3f},asetpts=PTS-STARTPTS,"
             f"aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,"
             f"afade=t=in:d=0.01,afade=t=out:st={max(d - 0.01, 0):.3f}:d=0.01")
        parts += [f"{v}[v{i}]", f"{a}[a{i}]"]

    cur_v, cur_a = "[v0]", "[a0]"
    cur_dur = segs[0]["src_out"] - segs[0]["src_in"]
    for i in range(1, len(segs)):
        d_cur = segs[i]["src_out"] - segs[i]["src_in"]
        ov = segs[i - 1]["dissolve_s"]
        if ov > 0:
            offset = max(cur_dur - ov, 0.0)
            parts.append(f"{cur_v}[v{i}]xfade=transition=fade:duration={ov:.3f}:offset={offset:.3f},settb=AVTB[vx{i}]")
            parts.append(f"{cur_a}[a{i}]acrossfade=d={ov:.3f}[ax{i}]")
            cur_dur = cur_dur + d_cur - ov
        else:
            parts.append(f"{cur_v}[v{i}]concat=n=2:v=1:a=0,settb=AVTB[vx{i}]")
            parts.append(f"{cur_a}[a{i}]concat=n=2:v=0:a=1[ax{i}]")
            cur_dur = cur_dur + d_cur
        cur_v, cur_a = f"[vx{i}]", f"[ax{i}]"

    if denoise:
        parts.append(f"{cur_a}highpass=f=95,lowpass=f=7500,afftdn=nr=22:nf=-25,loudnorm[aout]")
        cur_a = "[aout]"

    graph = ";".join(parts)
    maps = ["-map", cur_v, "-map", cur_a]
    use_pil_caps = False
    if units:
        ass = os.path.join(work_dir, base + ".ass")
        cap.write_ass(units, ass, W, H)
        if _has_libass():
            graph += f";{cur_v}subtitles={ass}[vout]"
            maps = ["-map", "[vout]", "-map", cur_a]
        else:
            use_pil_caps = True

    render_target = os.path.join(work_dir, base + "_nocap.mp4") if use_pil_caps else out_path
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ff_inputs, "-filter_complex", graph,
                    *maps, "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                    "-c:a", "aac", render_target], check=True)
    if use_pil_caps:
        cap_cfg = fp.get("caption", {})
        cap.render_captions_on_video(
            render_target, units, out_path, W, H,
            vibe=vibe, font_name=cap_cfg.get("font"), color_name=cap_cfg.get("color"),
        )
        if os.path.exists(render_target):
            os.remove(render_target)
    return edl
