"""Stage 1: extract signals (words, pauses, shots, audio cues, motion) from a video.

Everything is cached as JSON so later stages (and re-runs) are fast.
"""
import json, os, subprocess, time
import numpy as np


def video_info(path):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate:format=duration",
        "-of", "json", path])
    j = json.loads(out)
    s = j["streams"][0]
    num, den = s["r_frame_rate"].split("/")
    return {"width": int(s["width"]), "height": int(s["height"]),
            "fps": float(num) / float(den), "duration": float(j["format"]["duration"])}


def extract_audio(video, wav, sr=16000):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-vn", "-ac", "1",
                    "-ar", str(sr), wav], check=True)


_MODELS = {}


def transcribe(wav, model_size="base", language=None):
    """Word-level timestamps with faster-whisper (CPU friendly)."""
    import librosa
    from faster_whisper import WhisperModel
    if model_size not in _MODELS:
        _MODELS[model_size] = WhisperModel(model_size, device="cpu", compute_type="int8")
    model = _MODELS[model_size]
    if isinstance(wav, np.ndarray):
        audio = wav.astype(np.float32)
    else:
        audio, _ = librosa.load(wav, sr=16000)
        audio = audio.astype(np.float32)
    segs, _ = model.transcribe(audio, word_timestamps=True, language=language)
    words = []
    for s in segs:
        for w in s.words or []:
            words.append({"w": w.word.strip(), "start": round(w.start, 3), "end": round(w.end, 3)})
    return words


def detect_pauses(y, sr, min_pause=0.15, top_db=35, words=None):
    """Silent gaps from acoustic energy drops merged with inter-word ASR gaps."""
    import librosa
    voiced = librosa.effects.split(y, top_db=top_db, frame_length=1024, hop_length=160)
    raw = []
    for (a0, a1), (b0, b1) in zip(voiced[:-1], voiced[1:]):
        s, e = a1 / sr, b0 / sr
        if e - s >= min_pause:
            raw.append((s, e))
    if words:
        for a, b in zip(words[:-1], words[1:]):
            s, e = a["end"], b["start"]
            if e - s >= min_pause:
                raw.append((s, e))
    if not raw:
        return []
    raw.sort()
    merged = [list(raw[0])]
    for s, e in raw[1:]:
        if s <= merged[-1][1] + 0.03:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    return [{"start": round(s, 3), "end": round(e, 3)} for s, e in merged]


def audio_cues(y, sr, words, pct=80):
    """Onsets and emphasis moments (word onsets with high energy or pitch deviation)."""
    import librosa
    hop = 160  # 10 ms at 16 kHz
    onsets = librosa.onset.onset_detect(y=y, sr=sr, hop_length=hop, units="time").tolist()
    rms = librosa.feature.rms(y=y, frame_length=640, hop_length=hop)[0]
    f0 = librosa.yin(y, fmin=70, fmax=400, sr=sr, frame_length=1024, hop_length=hop)
    f0 = np.where(np.isfinite(f0), f0, np.nan)
    med = np.nanmedian(f0) if np.isfinite(np.nanmedian(f0)) else 1.0
    energy, pitch_dev = [], []
    for w in words:
        a, b = int(w["start"] * 100), max(int(w["end"] * 100), int(w["start"] * 100) + 1)
        energy.append(float(np.mean(rms[a:b])) if a < len(rms) else 0.0)
        seg = f0[a:b]
        pitch_dev.append(float(np.nanmean(np.abs(seg - med)) / med) if seg.size and np.isfinite(seg).any() else 0.0)
    emph = []
    if words:
        te, tp = np.percentile(energy, pct), np.percentile(pitch_dev, pct)
        emph = [w["start"] for w, e, p in zip(words, energy, pitch_dev) if e >= te or p >= tp]
    return onsets, emph


def shot_boundaries(video, threshold=20.0):
    from scenedetect import detect, ContentDetector
    scenes = detect(video, ContentDetector(threshold=threshold))
    return [round(s[0].get_seconds(), 3) for s in scenes[1:]]


def motion_curve(video, fps_out=10):
    """Mean optical-flow magnitude, sampled at fps_out, normalised to [0,1]."""
    import cv2
    cap = cv2.VideoCapture(video)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    step = max(int(round(fps / fps_out)), 1)
    prev, vals, i = None, [], 0
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if i % step == 0:
            g = cv2.cvtColor(cv2.resize(frame, (160, 90)), cv2.COLOR_BGR2GRAY)
            if prev is not None:
                flow = cv2.calcOpticalFlowFarneback(prev, g, None, 0.5, 2, 15, 2, 5, 1.1, 0)
                vals.append(float(np.mean(np.linalg.norm(flow, axis=2))))
            else:
                vals.append(0.0)
            prev = g
        i += 1
    cap.release()
    v = np.array(vals) if vals else np.zeros(1)
    v = v / (v.max() + 1e-9)
    return {"fps": fps_out, "values": [round(float(x), 4) for x in v]}


def run(video, cache_dir="cache", whisper_model="base", words_json=None, language=None):
    """Return the signals dict for `video` (cached in cache_dir)."""
    import librosa
    os.makedirs(cache_dir, exist_ok=True)
    name = os.path.splitext(os.path.basename(video))[0]
    cache = os.path.join(cache_dir, name + ".signals.json")
    if os.path.exists(cache):
        return json.load(open(cache))
    t0 = time.time()
    info = video_info(video)
    wav = os.path.join(cache_dir, name + ".wav")
    extract_audio(video, wav)
    y, sr = librosa.load(wav, sr=16000)
    if words_json:                      # hand-corrected transcript (optional)
        words = json.load(open(words_json))
    else:
        words = transcribe(y, whisper_model, language)
    onsets, emph = audio_cues(y, sr, words)
    sig = {"video": video, **info, "words": words,
           "pauses": detect_pauses(y, sr, words=words), "onsets": onsets, "emphasis": emph,
           "shots": shot_boundaries(video), "motion": motion_curve(video)}
    sig["proc_seconds"] = round(time.time() - t0, 2)
    json.dump(sig, open(cache, "w"))
    return sig
