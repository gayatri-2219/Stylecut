"""Batch-evaluate StyleCut's text-prompt translator against local Ollama qwen2.5:1.5b.
Logs first-try JSON validity, retry count, fallback usage, and generated fingerprints
to results/prompt_eval.json.
"""
import json
import os
import time
from pathlib import Path
from stylecut import prompt2style

PROMPTS = [
    ("fast_jump", "fast jump cuts, short 3-word captions, tight pauses, energetic"),
    ("balanced_creator", "balanced creator pacing, moderate pauses, concise 3-word lower captions, mix of hard and jump cuts"),
    ("calm_narrative", "calm narrative, longer shots, relaxed pauses, occasional dissolves"),
    ("unseen_podcast", "relaxed podcast clip, 4-second shots, gentle pauses around 0.6s, 5-word bottom captions, mostly hard cuts"),
    ("unseen_explainer", "brisk tech explainer, 2-second shots, punchy jump cuts, 3-word captions slightly before speech"),
    ("unseen_vlog", "energetic daily vlog, rapid 1.8s cuts, minimal pauses, bold short captions in the lower third"),
    ("unseen_tutorial", "steady tutorial walkthrough, 3.5s shots, clear pauses, 4-word captions aligned to speech, mostly hard cuts"),
    ("unseen_story", "slow thoughtful storytelling, 5s average shot length, long relaxed pauses, slow 6-word subtitles, some dissolves"),
]


def main():
    os.environ["STYLECUT_LLM_BACKEND"] = "ollama"
    model = os.environ.get("STYLECUT_OLLAMA_MODEL", "qwen2.5:1.5b")
    records = []
    for name, desc in PROMPTS:
        t0 = time.time()
        fp, info = prompt2style.translate(desc)
        dt = time.time() - t0
        errs = prompt2style.validate(fp)
        rec = {
            "name": name,
            "description": desc,
            "elapsed_s": round(dt, 3),
            "valid_first_try": info["valid_first_try"],
            "attempts": info["attempts"],
            "used_default": info["used_default"],
            "post_validate_errs": errs,
            "fingerprint": fp,
        }
        records.append(rec)
        print(f"{name:18s} | first_try={info['valid_first_try']} | attempts={info['attempts']} | "
              f"default={info['used_default']} | time={dt:.2f}s | mean_shot={fp['mean_shot_s']} | pause={fp['pause_target_s']}")

    summary = {
        "model": model,
        "n_prompts": len(records),
        "n_valid_first_try": sum(1 for r in records if r["valid_first_try"]),
        "n_valid_after_retry": sum(1 for r in records if not r["used_default"]),
        "n_used_default": sum(1 for r in records if r["used_default"]),
        "mean_elapsed_s": round(sum(r["elapsed_s"] for r in records) / len(records), 3),
        "records": records,
    }
    out_path = Path("results/prompt_eval.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, indent=2))
    print("\nSUMMARY:", json.dumps({k: v for k, v in summary.items() if k != "records"}, indent=2))


if __name__ == "__main__":
    main()
