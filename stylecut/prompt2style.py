"""Text-prompt branch: description -> Edit Fingerprint with a language model.

`call_llm` is the only provider-specific part; replace it to use another LLM.
"""
import json, os, re

DEFAULT_FP = {"schema_version": "0.1", "cut_rate_per_s": 0.4, "mean_shot_s": 2.5, "shot_std_s": 1.0,
              "pause_target_s": 0.2, "emphasis": {"mean_offset_s": 0.0, "aligned_share": 0.5},
              "caption": {"onset_offset_ms": 0, "mean_duration_s": 1.2, "max_words": 4, "anchor_y": 0.78},
              "transitions": {"hard": 1.0, "jump": 0.0, "dissolve": 0.0},
              "pacing_profile": [0.4] * 6}

# Measured from reference videos via run_stylecut.py fingerprint.
EXAMPLES = [
    ("fast jump cuts, short 3-word captions, tight pauses, energetic",
     {"schema_version": "0.1", "cut_rate_per_s": 0.3667, "mean_shot_s": 2.5, "shot_std_s": 1.102,
      "pause_target_s": 0.36, "emphasis": {"mean_offset_s": -0.143, "aligned_share": 0.182},
      "caption": {"onset_offset_ms": -39, "mean_duration_s": 0.673, "max_words": 3, "anchor_y": 0.72},
      "transitions": {"hard": 0.2727, "jump": 0.7273, "dissolve": 0.0},
      "pacing_profile": [0.6, 0.2, 0.4, 0.4, 0.2, 0.4]}),
    ("calm narrative, longer shots, relaxed pauses, occasional dissolves",
     {"schema_version": "0.1", "cut_rate_per_s": 0.2, "mean_shot_s": 4.286, "shot_std_s": 1.745,
      "pause_target_s": 0.44, "emphasis": {"mean_offset_s": 0.123, "aligned_share": 0.0},
      "caption": {"onset_offset_ms": 29, "mean_duration_s": 1.791, "max_words": 5, "anchor_y": 0.84},
      "transitions": {"hard": 0.6667, "jump": 0.0, "dissolve": 0.3333},
      "pacing_profile": [0.2, 0.0, 0.2, 0.4, 0.2, 0.2]}),
]


def call_ollama(prompt, model=None, host=None):
    import requests
    host = (host or os.environ.get("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")
    model = model or os.environ.get("STYLECUT_OLLAMA_MODEL", "qwen2.5:1.5b")
    r = requests.post(
        f"{host}/api/generate",
        json={"model": model, "prompt": prompt, "stream": False, "options": {"temperature": 0.2}},
        timeout=120,
    )
    r.raise_for_status()
    return r.json()["response"]


def call_llm(prompt):
    backend = os.environ.get("STYLECUT_LLM_BACKEND", "").lower()
    if backend == "anthropic" or (backend != "ollama" and os.environ.get("ANTHROPIC_API_KEY")):
        import anthropic
        client = anthropic.Anthropic()
        msg = client.messages.create(model=os.environ.get("STYLECUT_LLM_MODEL", "claude-sonnet-5-5"),
                                     max_tokens=800, messages=[{"role": "user", "content": prompt}])
        return msg.content[0].text
    return call_ollama(prompt)


def validate(fp):
    """Return a list of problems (empty list = valid)."""
    errs = []
    try:
        if not 0.05 <= fp["cut_rate_per_s"] <= 2.0: errs.append("cut_rate_per_s out of range")
        if not 0.3 <= fp["mean_shot_s"] <= 15: errs.append("mean_shot_s out of range")
        if fp["shot_std_s"] < 0: errs.append("shot_std_s negative")
        if abs(fp["cut_rate_per_s"] - 1 / fp["mean_shot_s"]) > 0.25 * (1 / fp["mean_shot_s"]) + 0.05:
            errs.append("cut_rate_per_s should be close to 1/mean_shot_s")
        if not 0 <= fp["pause_target_s"] <= 1.5: errs.append("pause_target_s out of range")
        if abs(sum(fp["transitions"].values()) - 1) > 0.02: errs.append("transitions must sum to 1")
        c = fp["caption"]
        c["onset_offset_ms"]; float(c["mean_duration_s"])
        if not (1 <= c["max_words"] <= 12 and 0 <= c["anchor_y"] <= 1): errs.append("caption values out of range")
        if len(fp["pacing_profile"]) != 6: errs.append("pacing_profile needs 6 values")
        fp["emphasis"]["mean_offset_s"]; fp["emphasis"]["aligned_share"]
    except (KeyError, TypeError, ValueError) as e:
        errs.append(f"missing or wrong type: {e}")
    return errs


def _prompt(desc, feedback=""):
    ex = "\n".join(f"Description: {d}\nJSON: {json.dumps(f)}" for d, f in EXAMPLES)
    return (f"You convert a video-editing style description into a JSON Edit Fingerprint.\n"
            f"Answer with JSON only, using exactly the fields shown in the examples.\n\n{ex}\n\n"
            f"Description: {desc}\n{feedback}JSON:")


_FONTS = ("times new roman", "arial black", "times", "impact", "georgia", "avenir", "futura", "helvetica", "verdana", "trebuchet", "courier", "arial")
_COLORS = ("hot pink", "pink", "yellow", "cyan", "blue", "green", "lime", "red", "orange", "purple", "gold", "white", "ivory")


def _apply_caption_prefs(desc, fp):
    low = desc.lower()
    cap = fp.setdefault("caption", {})
    for f in _FONTS:
        if f in low:
            cap["font"] = f.title()
            break
    m_hex = re.search(r"#[0-9a-fA-F]{6}\b", desc)
    if m_hex:
        cap["color"] = m_hex.group(0)
    else:
        for c in _COLORS:
            if re.search(rf"\b{re.escape(c)}\b", low):
                cap["color"] = c
                break
    for v in ("energetic", "calm", "balanced"):
        if re.search(rf"\b{v}\b", low):
            cap["style"] = v
            break
    return fp


def translate(desc, retries=3, llm=call_llm):
    """Returns (fingerprint, info) where info records retries and whether the default was used."""
    feedback, info = "", {"attempts": 0, "used_default": False, "valid_first_try": False}
    for attempt in range(retries):
        info["attempts"] = attempt + 1
        try:
            raw = llm(_prompt(desc, feedback))
            fp = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
            errs = validate(fp)
        except Exception as e:
            errs = [f"could not parse JSON ({e})"]
        if not errs:
            info["valid_first_try"] = attempt == 0
            return _apply_caption_prefs(desc, fp), info
        feedback = "Your previous answer had these problems, please fix them: " + "; ".join(errs) + "\n"
    info["used_default"] = True
    return _apply_caption_prefs(desc, dict(DEFAULT_FP)), info
