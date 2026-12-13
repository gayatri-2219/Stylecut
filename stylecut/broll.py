"""Keyword-matched B-roll cutaway assignment from a local broll/ library."""
import json
import os
import re

VIDEO_EXTS = (".mp4", ".mov", ".webm", ".mkv", ".m4v")

SYNONYMS = {
    "train": {"train", "trains", "station", "rail", "railway", "commute", "ticket", "travel", "subway", "metro"},
    "crowd": {"crowd", "crowds", "people", "group", "audience", "wisdom", "public", "everyone", "attend", "someone"},
    "wikipedia": {"wikipedia", "wiki", "article", "articles", "write", "writing", "writer", "writers", "editor", "edit", "knowledge"},
    "keyboard": {"keyboard", "typing", "type", "computer", "laptop", "software", "data", "information", "online", "digital"},
    "library": {"library", "book", "books", "learn", "learning", "read", "reading", "research", "study", "school", "regulatory", "law"},
    "city": {"city", "street", "streets", "urban", "address", "home", "building", "town", "london", "place"},
}


def _tokens(text):
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def load_library(broll_dir):
    """Return list of {path, name, keywords} from `broll_dir` (and optional index.json)."""
    if not broll_dir or not os.path.isdir(broll_dir):
        return []
    idx_path = os.path.join(broll_dir, "index.json")
    index = json.load(open(idx_path)) if os.path.exists(idx_path) else {}
    items = []
    for fn in sorted(os.listdir(broll_dir)):
        if not fn.lower().endswith(VIDEO_EXTS):
            continue
        p = os.path.join(broll_dir, fn)
        base = os.path.splitext(fn)[0]
        kws = set(index.get(fn, {}).get("keywords", [])) | _tokens(base.replace("_", " ").replace("-", " "))
        expanded = set(kws)
        for k in list(kws):
            for group in SYNONYMS.values():
                if k in group:
                    expanded |= group
        items.append({"path": p, "name": base, "keywords": expanded})
    return items


def assign_broll(segs, words, broll_dir, max_ratio=0.38, min_seg_s=1.2):
    """Annotate selected segments in `segs` with {"path", "matched"} from `broll_dir`."""
    lib = load_library(broll_dir)
    if not lib or len(segs) < 3:
        return segs

    scored = []
    for i, s in enumerate(segs):
        if i == 0:
            continue  # Keep opening shot on the speaker.
        dur = s["src_out"] - s["src_in"]
        if dur < min_seg_s:
            continue
        seg_words = [w["w"] for w in words if w["end"] >= s["src_in"] and w["start"] <= s["src_out"]]
        toks = _tokens(" ".join(seg_words))
        if not toks:
            continue
        for item in lib:
            hits = sorted(toks & item["keywords"])
            if hits:
                scored.append((len(hits), dur, i, item, hits))

    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    max_slots = max(1, int(round(len(segs) * max_ratio)))
    used_segs, used_clips = set(), set()

    for _, _, idx, item, hits in scored:
        if len(used_segs) >= max_slots:
            break
        if idx in used_segs or (idx - 1) in used_segs or (idx + 1) in used_segs:
            continue
        if item["path"] in used_clips and len(used_clips) < len(lib):
            continue
        segs[idx]["broll"] = {"path": item["path"], "name": item["name"], "matched": hits}
        used_segs.add(idx)
        used_clips.add(item["path"])
    return segs
