# developer tags

An open-source tool for developers: every `git push` that sends something plays a short, hyped
spoken "producer tag" with your name ("Kaan on the stack!"), rendered once by a local
text-to-speech model (Qwen3-TTS, the `qwen` extra) or by ElevenLabs, and played from a cached clip.
Windows, macOS and Linux.

**Status:** M0, M1 and M2 done, 2026-12-10: 0.1.0 is on PyPI and the GitHub repo is public.
Since then: lowering other audio (D61-D63) and playing only while music plays (D64-D66), both in
0.1.0; 0.2.0 (2026-12-10), published by GitHub release (D68): ElevenLabs (D69-D72) and Qwen as
an extra (D71); 0.3.0 (2026-12-10): the tags' volume (D73) and normalized clips (D74). 0.4.0 (2026-12-17): 40 default
tags (D75); 0.4.1 (2026-12-17): 39 (D76), and setup without the engine's notices. Update this paragraph when the status changes.

## Read first

- **[SPEC.md](SPEC.md)**: the authoritative spec. Read the sections your task touches before
  writing code.
- **[docs/decisions.md](docs/decisions.md)**: why each decision was made. Read the relevant
  entries before proposing to change one.
- **[docs/lessons.md](docs/lessons.md)**: gotchas already paid for. Read before touching the hook,
  `core.hooksPath`, the engine or Python dependencies.
- **[docs/test-plan.md](docs/test-plan.md)**: which tests each feature needs, how often and where.
  Read before testing a feature, and add its rows in the same commit.

## Vocabulary

Use the SPEC glossary's words in code, UI, docs and logs: tag, tag list, style, voice, engine,
render, clip, hook, mute. The product is "developer tags"; the package and command are
`developer-tags`; the import is `developer_tags`.

## Build and check

- Python 3.12 to 3.14 (D46); ruff; pytest. Dev environment: `uv venv --python 3.12 .venv` then
  `uv pip install -e ".[dev]"`; the gate hook: `cp scripts/pre-push .git/hooks/pre-push`.
- Gate: `python scripts/gate.py` runs ruff format check, ruff lint and pytest without the model.
  It must pass before a push that changes more than docs; `scripts/pre-push` runs it as the repo's
  own pre-push hook.
- One test file: `pytest tests/test_hook.py`. Model tests: `pytest -m model` (loads Qwen3-TTS
  1.7B, about 70 s on this PC's CPU; run before a milestone closes, not per push).
- Tests use a throwaway git config (`GIT_CONFIG_GLOBAL`), throwaway repos and a fake player. Never
  run `developer-tags setup` against the real global git config from a test.

## How we work

- Design changes go to the product owner as a numbered question round, one recommended answer
  per question (decision-rounds skill). Record the outcome in docs/decisions.md and SPEC.md in the
  same commit.
- SPEC.md tracks behaviour: a behaviour change updates it in the same commit; a gap found in it is
  fixed or raised.
- A surprise that cost time goes into docs/lessons.md the same day.
- Small commits, pushed as work progresses once a remote exists.
- Self-contained or later work becomes an issue once the GitHub repo exists; until then, a line in
  SPEC §13 (open question) or §11 (later).

## Session protocols

- **Product owner:** the user. Design decisions are theirs; settled points and coordination are
  the main session's.
- **Decision log:** `docs/decisions.md`, entries `**D<n>. Title (who, date).**`
- **Spec:** `SPEC.md`.
- **Lessons:** `docs/lessons.md`.
- **Test plan and results:** `docs/test-plan.md`, `docs/test-results.md`.
- **Advisor session:** none (D32). Recommend yourself and say the recommendation is yours.
- **Main session:** the session the user names as main.
- **Shared notes folder:** `D:\Projects\developer-tags-notes\` (outside git).
- **Gate:** `python scripts/gate.py` must pass before a push that changes more than docs.
- **Push:** `git pull --rebase && git push` to the public repo GamehunterKaan/developer-tags.
- **Build parallelism on a shared machine:** one model render at a time (each loads about 4.3 GB).
- **Issues:** none (D57); remaining work lives in SPEC §11 and §13, a track's checklist in its file
  in the shared notes folder, e.g. `m0-track-a.md`.
- **Standing approvals:** downloading the pinned Qwen3-TTS model from Hugging Face into the shared
  cache. (Suspended 2026-12-10: starting the macOS VM after a snapshot restore. A restore would wipe
  40 GB of later changes on the VM; no session uses the VM until the product owner decides,
  docs/lessons.md.)
- **Never touch:** the user's real global git config (tests use `GIT_CONFIG_GLOBAL`); the Hugging
  Face cache's other models; the macOS VM's snapshots themselves; `.claude/`, `spike-audio/` and
  `skill-feedback.md` in this folder.
