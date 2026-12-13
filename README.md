# StyleCut starter code

Pipeline: preprocess -> Edit Fingerprint -> rule-based cut selection (DP) -> captions -> EDL -> FFmpeg.

## Setup
    pip install -r requirements.txt     # FFmpeg (with libass) must be on PATH
First run downloads the Whisper model (`--whisper base`; use `small` for better accuracy).

## Quick use
    # 1. fingerprint from a reference video + your logged cuts
    python run_stylecut.py fingerprint --ref ref.mp4 --cuts ref_cuts.csv --captions ref_caps.csv --out fp_fast.json
    # 2. or from a text prompt (needs ANTHROPIC_API_KEY, or edit call_llm in stylecut/prompt2style.py)
    python run_stylecut.py prompt --text "fast cuts, bold captions, short pauses" --out fp_prompt.json
    # 3. edit new footage
    python run_stylecut.py edit --raw raw.mp4 --fp fp_fast.json --out edited.mp4

`ref_cuts.csv`:  `time,type` (type = hard | jump | dissolve; seconds in the reference video)
`ref_caps.csv`:  `start,end,text,y_frac`

## Experiment (gives the numbers for the paper)
Folder layout:

    data/raw/clip01.mp4 ...
    data/fingerprints/<style>.json            fingerprint of each style
    data/targets/<style>/clip01.json          {"cuts":[...], "captions":[{"start":..}], "transitions":{"hard":1.0}}

IMPORTANT: target cut and caption times are on the RAW clip timeline: while hand-editing, note
the raw-clip timestamp of each cut and of each caption start.

    python tune.py --data data --train-clips train_clips.txt          # tune weights on TRAIN clips only
    python run_experiment.py --data data --out results --test-clips test_clips.txt --render

Outputs `results/results_summary.csv` (mean +/- std per method -> Table II) and
`results_per_clip.csv`. Rendered edits are in `results/videos/` (use them for the viewer study).
Make fingerprints from training edits/reference videos, never from the test clips.

## Be honest in the paper: what this code actually does
- Cuts are **jump cuts in pauses**: the pause is shortened to `pause_target_s`, and the picture
  alternates between normal and a 1.12x punch-in. Dissolves are NOT rendered, so the transition
  JSD is trivial (all hard cuts) - drop that metric or implement dissolves.
- Word times come from faster-whisper (not WhisperX). Say so in the paper.
- The pacing profile is used for evaluation only; selection uses mean/spread of shot length,
  emphasis offset, pauses, onsets and motion.
- Reference cuts are logged by hand (PySceneDetect misses jump cuts).
- Replace the two EXAMPLES in `prompt2style.py` with fingerprints you measured.

# Stylecut
