# Test results

One row per one-off or milestone run from [test-plan.md](test-plan.md), newest first. The
before-push gate is not recorded here: the pre-push hook enforces it. Rows are never edited
afterwards; a fix gets the row of the run that checks it.

| Date | Commit | Run | Venue | Result | Notes |
|---|---|---|---|---|---|
| 2026-12-10 | none (before the first commit) | **Spike: Qwen3-TTS on CPU** (`qwen-tts` 0.1.1, PyTorch 2.15.0+cpu, Python 3.12; 0.6B and 1.7B CustomVoice; then 4 female voices and 10 tags in vivian, D18, D38) | LOCAL | 20 of 20 renders produced audio; 1.7B load 68.2 s, renders 3.9-11.3 s, plus one of 52.1 s that ran on (16.7 s of audio for a 2 s line) | Run-on kept as is by D34. Scripts were in the session scratchpad; samples in `spike-audio/` (not committed). |
| 2026-12-10 | none | **Spike: Chatterbox on CPU** (`chatterbox-tts` 0.1.7, PyTorch 2.6.0+cpu, Python 3.11; original and Turbo, D11) | LOCAL | first run 0 of 5: crash on load; after `setuptools<81`, 15 of 15 renders produced audio; original load 13.2 s, renders 6.5-16.3 s; Turbo load 10.5 s, renders 2.8-6.4 s | Crash cause in docs/lessons.md. Not chosen (D18). |
| 2026-12-10 | none | **Spike: git hooks on push** (git 2.55.0.windows.3; throwaway bare remote; D5, D8, D13) | LOCAL | pre-push fired on 3 of 3 pushes that reached the remote (accepted, no-op, rejected), with empty input on the no-op; reference-transaction fired on success and no-op, not on reject; global hooksPath skipped `.git/hooks`; repo hooksPath overrode global; detached child: push 390 ms, child finished after | Decided D5, D8, D13. |
