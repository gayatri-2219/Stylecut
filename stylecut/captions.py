"""Stage 4: caption timing and placement transfer."""


def build_units(words, fp, gap_break=0.5):
    cap = fp["caption"]
    maxw = max(int(cap["max_words"]), 1)
    units, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        end_sentence = w["w"][-1:] in ".?!"
        gap = (words[i + 1]["start"] - w["end"]) if i + 1 < len(words) else 99
        if len(cur) >= maxw or end_sentence or gap > gap_break:
            units.append(cur)
            cur = []
    if cur:
        units.append(cur)
    out = []
    for u in units:
        onset = max(u[0]["start"] + cap["onset_offset_ms"] / 1000.0, 0.0)
        out.append({"text": " ".join(x["w"] for x in u), "onset": onset,
                    "word_end": u[-1]["end"], "y": cap["anchor_y"]})
    max_dur = max(cap["mean_duration_s"] * 1.5, 0.8)
    for a, b in zip(out[:-1], out[1:]):
        a["end"] = min(b["onset"] - 0.02, max(a["onset"] + max_dur, a["word_end"]))
    if out:
        out[-1]["end"] = max(out[-1]["onset"] + max_dur, out[-1]["word_end"])
    return out


def _ts(t):
    t = max(t, 0)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def write_ass(units, path, width, height):
    """units: list of {text,start,end,y} in OUTPUT time."""
    size = int(height * 0.045)
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: %d\nPlayResY: %d\n\n"
            "[V4+ Styles]\nFormat: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,"
            "Alignment,MarginL,MarginR,MarginV,Outline,Shadow\n"
            "Style: Default,Arial,%d,&H00FFFFFF,&H00000000,&H00000000,1,5,40,40,0,3,0\n\n"
            "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
            % (width, height, size))
    lines = []
    for u in units:
        x, y = int(width / 2), int(u["y"] * height)
        lines.append("Dialogue: 0,%s,%s,Default,,0,0,0,,{\\pos(%d,%d)}%s" %
                     (_ts(u["start"]), _ts(u["end"]), x, y, u["text"].replace("\n", " ")))
    open(path, "w", encoding="utf-8").write(head + "\n".join(lines) + "\n")


CAPTION_VIBES = {
    "energetic": {
        "fonts": (
            "/System/Library/Fonts/Supplemental/Impact.ttf",
            "/System/Library/Fonts/Supplemental/Arial Black.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ),
        "scale": 0.056,
        "fill": (255, 232, 30, 255),
        "stroke": (0, 0, 0, 255),
        "box_fill": (15, 15, 22, 190),
        "box_border": (255, 210, 40, 210),
        "uppercase": True,
    },
    "balanced": {
        "fonts": (
            "/System/Library/Fonts/Avenir Next.ttc",
            "/System/Library/Fonts/Supplemental/Trebuchet MS Bold.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ),
        "scale": 0.048,
        "fill": (255, 255, 255, 255),
        "stroke": (10, 14, 24, 255),
        "box_fill": (15, 22, 36, 225),
        "box_border": (95, 200, 255, 200),
        "uppercase": False,
    },
    "calm": {
        "fonts": (
            "/System/Library/Fonts/Supplemental/Georgia Italic.ttf",
            "/System/Library/Fonts/Supplemental/Georgia.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
        ),
        "scale": 0.044,
        "fill": (250, 243, 224, 255),
        "stroke": (20, 16, 12, 240),
        "box_fill": (24, 20, 18, 155),
        "box_border": None,
        "uppercase": False,
    },
}


FONT_MAP = {
    "times new roman": ("/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf", "/System/Library/Fonts/Supplemental/Times New Roman.ttf", "/System/Library/Fonts/Times.ttc"),
    "times": ("/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf", "/System/Library/Fonts/Times.ttc"),
    "impact": ("/System/Library/Fonts/Supplemental/Impact.ttf",),
    "arial black": ("/System/Library/Fonts/Supplemental/Arial Black.ttf",),
    "arial": ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"),
    "georgia": ("/System/Library/Fonts/Supplemental/Georgia Italic.ttf", "/System/Library/Fonts/Supplemental/Georgia.ttf"),
    "avenir": ("/System/Library/Fonts/Avenir Next.ttc",),
    "futura": ("/System/Library/Fonts/Supplemental/Futura.ttc",),
    "helvetica": ("/System/Library/Fonts/Helvetica.ttc",),
    "verdana": ("/System/Library/Fonts/Supplemental/Verdana Bold.ttf",),
    "trebuchet": ("/System/Library/Fonts/Supplemental/Trebuchet MS Bold.ttf",),
    "courier": ("/System/Library/Fonts/Courier.ttc",),
}

COLOR_MAP = {
    "pink": (255, 110, 199, 255),
    "hot pink": (255, 70, 165, 255),
    "yellow": (255, 232, 30, 255),
    "cyan": (80, 235, 255, 255),
    "blue": (95, 175, 255, 255),
    "green": (95, 240, 130, 255),
    "lime": (165, 255, 65, 255),
    "red": (255, 85, 85, 255),
    "orange": (255, 165, 45, 255),
    "purple": (205, 135, 255, 255),
    "gold": (255, 215, 70, 255),
    "white": (255, 255, 255, 255),
    "ivory": (250, 243, 224, 255),
}


def _resolve_color(name):
    if not name:
        return None
    s = str(name).strip().lower()
    if s in COLOR_MAP:
        return COLOR_MAP[s]
    if s.startswith("#") and len(s) == 7:
        try:
            return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16), 255)
        except ValueError:
            return None
    return None


def infer_caption_vibe(fp):
    """Select caption visual vibe from fp['caption']['style'] or shot/transition stats."""
    explicit = fp.get("caption", {}).get("style")
    if explicit in CAPTION_VIBES:
        return explicit
    mu = float(fp.get("mean_shot_s", 3.0))
    tr = fp.get("transitions", {})
    if mu <= 2.75 or tr.get("jump", 0.0) >= 0.5:
        return "energetic"
    if mu >= 3.8 or tr.get("dissolve", 0.0) >= 0.25:
        return "calm"
    return "balanced"


def _load_font(size, font_paths=None):
    from PIL import ImageFont
    for p in (font_paths or (
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/Library/Fonts/Arial Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    )):
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            pass
    return ImageFont.load_default()


def _wrap_text(draw, text, font, max_w, stroke_w):
    words = text.split()
    if not words:
        return ""
    lines, cur = [], words[0]
    for w in words[1:]:
        cand = cur + " " + w
        box = draw.textbbox((0, 0), cand, font=font, stroke_width=stroke_w)
        if box[2] - box[0] <= max_w:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return "\n".join(lines)


def _make_patch(text, y_frac, width, height, font, stroke_w, style_cfg):
    """Pre-render a vibe-styled caption unit as (bgr_array, alpha_array, x0, y0, pw, ph)."""
    import numpy as np
    from PIL import Image, ImageDraw
    clean = text.replace("\n", " ")
    if style_cfg.get("uppercase"):
        clean = clean.upper()
    dummy = Image.new("RGBA", (1, 1))
    ddraw = ImageDraw.Draw(dummy)
    wrapped = _wrap_text(ddraw, clean, font, int(width * 0.84), stroke_w)
    box = ddraw.multiline_textbbox((0, 0), wrapped, font=font, stroke_width=stroke_w, align="center")
    pad_x = stroke_w + 16
    pad_y = stroke_w + 10
    pw = max(box[2] - box[0] + 2 * pad_x, 2)
    ph = max(box[3] - box[1] + 2 * pad_y, 2)
    img = Image.new("RGBA", (pw, ph), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    if style_cfg.get("box_fill"):
        draw.rounded_rectangle(
            [0, 0, pw - 1, ph - 1], radius=min(14, ph // 3),
            fill=style_cfg["box_fill"],
            outline=style_cfg.get("box_border"),
            width=2 if style_cfg.get("box_border") else 0,
        )
    draw.multiline_text(
        (pad_x - box[0], pad_y - box[1]), wrapped, font=font,
        fill=style_cfg["fill"], stroke_width=stroke_w, stroke_fill=style_cfg["stroke"], align="center",
    )
    arr = np.array(img)
    bgr = arr[:, :, [2, 1, 0]].astype(np.float32)
    alpha = (arr[:, :, 3:4].astype(np.float32)) / 255.0
    x0 = max(0, min(width - pw, (width - pw) // 2))
    cy = int(max(0.08, min(0.92, y_frac)) * height)
    y0 = max(0, min(height - ph, cy - ph // 2))
    return bgr, alpha, x0, y0, pw, ph


def render_captions_on_video(in_video, units, out_path, width, height, vibe="balanced", font_name=None, color_name=None):
    """Burn `units` ({text, start, end, y} in output seconds) onto `in_video` via OpenCV + Pillow."""
    import subprocess
    import cv2
    style_cfg = dict(CAPTION_VIBES.get(vibe, CAPTION_VIBES["balanced"]))
    if font_name:
        fkey = str(font_name).strip().lower()
        for k, paths in FONT_MAP.items():
            if k in fkey:
                style_cfg["fonts"] = paths
                if k in ("times new roman", "times", "georgia"):
                    style_cfg["uppercase"] = False
                break
    rgba = _resolve_color(color_name)
    if rgba:
        style_cfg["fill"] = rgba
        style_cfg["box_border"] = (rgba[0], rgba[1], rgba[2], 210)
    size = max(int(height * style_cfg["scale"]), 18)
    stroke_w = max(2, size // 12)
    font = _load_font(size, style_cfg["fonts"])
    patches = [
        (u["start"], u["end"], *_make_patch(u["text"], u["y"], width, height, font, stroke_w, style_cfg))
        for u in units if u.get("text") and u["end"] > u["start"]
    ]
    cap = cv2.VideoCapture(in_video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    proc = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24",
         "-s", f"{width}x{height}", "-r", f"{fps:.6f}", "-i", "-", "-i", in_video,
         "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
         "-pix_fmt", "yuv420p", "-c:a", "copy", out_path],
        stdin=subprocess.PIPE,
    )
    idx, ptr = 0, 0
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                break
            t = idx / fps
            while ptr < len(patches) and patches[ptr][1] < t:
                ptr += 1
            for j in range(ptr, len(patches)):
                s_t, e_t, bgr, alpha, x0, y0, pw, ph = patches[j]
                if s_t > t:
                    break
                if s_t <= t <= e_t:
                    roi = frame[y0:y0 + ph, x0:x0 + pw].astype("float32")
                    frame[y0:y0 + ph, x0:x0 + pw] = (alpha * bgr + (1.0 - alpha) * roi).astype("uint8")
            proc.stdin.write(frame.tobytes())
            idx += 1
    finally:
        cap.release()
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise subprocess.CalledProcessError(ret, "ffmpeg caption mux")

