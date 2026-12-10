# Lessons

What this project taught us: choices that worked and should be kept, and gotchas that cost real
time. Add to this file whenever something surprises you; a gotcha recorded once saves the next
session the same afternoon.

## What worked: keep doing it

- **Measure git and engine behaviour in a throwaway repo before designing around it.** The
  interview's spikes (D5, D8, D11, D13, D18) each took minutes and changed the design.

## Gotchas

### Git hooks

- **A global `core.hooksPath` silences every repo's `.git/hooks`.** Our hook must chain to
  `$(git rev-parse --git-common-dir)/hooks/pre-push` itself (D13, D37).
- **A repo-level `core.hooksPath` (husky) overrides the global one**, so our hook never runs there (D13).
- **`reference-transaction` is no success signal on its own:** it also fires on a push that sends
  nothing. `pre-push` input is empty in that case (D5).

### Engines and Python environments

- **Chatterbox crashes on load in a fresh environment** (`TypeError: 'NoneType' object is not
  callable` at `perth.PerthImplicitWatermarker()`): its watermarker imports `pkg_resources`, which
  only `setuptools<81` provides (D11).
- **Chatterbox and qwen-tts can't share an environment:** they pin `transformers==5.2.0` and
  `==4.57.3` (D18).
- **Qwen3-TTS 1.7B sometimes runs on:** one 2 s line rendered as 16.7 s. Kept as is by D34; don't
  "fix" it with a cap without a new decision.
- **Model weights land in the shared Hugging Face cache** (`~/.cache/huggingface/hub`), outside the
  project: 4.3 GB for Qwen 1.7B. Tests that render reuse it; never delete it from a test (D23).
