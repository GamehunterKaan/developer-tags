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

- **A global `core.hooksPath` silences every hook, not only the one you add** (`pre-commit`,
  `commit-msg`, ...), and hooks in local bare repos too. Found by review two weeks after release;
  the spike had only looked at `pre-push` (D77, 2026-12-22).
- **A hook runs in the pushed repo's folder, and `python -m` imports from the current folder first:**
  a `platformdirs.py` in a repo ran on push. Windows also looks for programs there first. Use
  `python -P` and full paths (2026-12-22). To see the Windows case, unset
  `NoDefaultCurrentDirectoryInExePath`, which Claude's own shell sets.
- **`git config --global --get` ignores included files and the system config.** Use
  `git config --show-scope --get-all` and filter by scope (2026-12-22).
- **Git prints UTF-8; `subprocess` with `text=True` decodes with the system's code page on
  Windows.** "Kağan" came back garbled and "李" crashed. Pass `encoding="utf-8"` (2026-12-22).

### Engines and Python environments

- **`HF_HUB_DISABLE_TELEMETRY` is read when `huggingface_hub` is first imported**, which importing
  `qwen_tts` does; set after that it has no effect (0.2.0 to 0.4.1; 2026-12-22).

- **Chatterbox crashes on load in a fresh environment** (`TypeError: 'NoneType' object is not
  callable` at `perth.PerthImplicitWatermarker()`): its watermarker imports `pkg_resources`, which
  only `setuptools<81` provides (D11).
- **Chatterbox and qwen-tts can't share an environment:** they pin `transformers==5.2.0` and
  `==4.57.3` (D18).
- **Qwen3-TTS 1.7B sometimes runs on:** one 2 s line rendered as 16.7 s. Kept as is by D34; don't
  "fix" it with a cap without a new decision.
- **Model weights land in the shared Hugging Face cache** (`~/.cache/huggingface/hub`), outside the
  project: 4.3 GB for Qwen 1.7B. Tests that render reuse it; never delete it from a test (D23).
- **`snapshot_download` of the whole model repo fails on Windows without symlink rights**
  (`OSError: [WinError 1314]` creating `snapshots/<rev>/README.md`), even though huggingface_hub
  0.36.2 reports symlinks as unsupported. Download only what the model needs
  (`allow_patterns=["*.json", "*.txt", "*.safetensors"]`), as `render._load_model` does.
- **`import qwen_tts` prints SoX and flash-attn notices, and not only to stdout.** Harmless, but
  hiding them took three tries: the extra check in `_qwen_writer` imported `qwen_tts` before
  `_load_model`'s `redirect_stdout`, so the notices showed in every setup up to 0.4.0; the sox
  package runs `os.popen('sox -h')`, and the shell's "'sox' is not recognized" goes to the
  process's own stderr, past `sys.stderr`; and transformers logs "Setting `pad_token_id`" once
  per clip. `render._quiet()` swaps file descriptor 2 for the import, and `_load_model` sets
  transformers' logging to errors (2026-12-17).

### Windows

- **Line endings:** with `core.autocrlf`, shell scripts checked out on Windows get CRLF and `sh`
  fails on them. `.gitattributes` pins `scripts/pre-push` and `*.sh` to LF; the hook developer tags
  writes is written with `newline="\n"`. (Not hit yet; pinned up front.)
- **The hook adds about 225 ms per push on Windows** (median 208 ms → 433 ms over 10 pushes):
  Git for Windows' `sh` startup and its emulated fork are most of it. The budget is 300 ms (D8);
  look here first if a change pushes it over.
- **PowerShell started with `DETACHED_PROCESS` exits at once and plays nothing** (exit 0 after
  0.06 s on a 2 s clip; 2.25 s without the flag). Every test used a fake player, so this hid until
  a silent clip was played for real. Use `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP`;
  `test_real_player_outlives_the_push` guards it. Rule: a fake in tests needs one real run.

- **`sys.stdin.isatty()` is true for `NUL`**, so a script's `setup` asked questions and crashed.
  Only a real console answers `GetConsoleMode` (`cli._interactive`, 2026-12-22).

### Test venues

- **`paplay` and `pw-play` are links to `pacat` and `pw-cat`**, and a stream's
  `application.process.binary` is the link's target (both read `/proc/self/exe`). The exclusion by
  link name never matched, and the fake `pactl` in the test had the same wrong name (2026-12-22).
- **Back-to-back pushes make the hook look slow** (680 ms against 220 ms): tags still starting slow
  the next push. `test_hook_overhead` waits for each tag to finish (2026-12-22).

- **WSL can't start on this PC:** "virtualization is not enabled ... enable Virtual Machine
  Platform" (`Wsl/Service/CreateInstance/CreateVm/HCS/HCS_E_SERVICE_NOT_AVAILABLE`). Linux tests
  need the product owner to enable it (a system setting, then a reboot).
- **The Claude desktop app has a private copy of `%LOCALAPPDATA%`** (it's a packaged Windows app;
  the copy lives under `%LOCALAPPDATA%\Packages\Claude_...`). `developer-tags setup` run from a
  Claude session wrote the settings, clips and hook there, but `core.hooksPath` into the real
  `~/.gitconfig`. Outside the app that path didn't exist, so git ran no pre-push hook in any repo,
  silently, and `developer-tags play` found no settings (2026-12-10). Run setup, play and uninstall
  against the real machine from the user's own terminal, never from a Claude session's shell.
  The private copy also shadows the real folder for the app's own sessions: once setup had run
  outside, pushes from Claude sessions still ran the stale private hook, which started a deleted
  `.venv` and failed silently. Moving the private `developer-tags` folder away let sessions read
  the real one, and their pushes played (2026-12-11).
- **`paplay` can be installed with no sound server running** (a headless Ubuntu with
  `pulseaudio-utils`): it fails with "Connection refused" at once. Picking the first player on
  `PATH` played nothing; the player now tries each one found until one plays (2026-12-10).
- **PulseAudio remembers a volume per app name** (module-stream-restore). Lowering one `paplay`
  stream made the next `paplay` stream, the tag's own, start at 30% too. Real music apps have
  their own names, so only a test whose "other media" is also `paplay` sees it: give it its own
  name (`paplay -n other`) (2026-12-10).
- **Windows remembers each app's volume, too.** Lowering every session caught the tag player
  (`powershell.exe`) of a tag still playing; it exited before the restore, so Windows kept the
  lowered volume, and after three rounds every tag played at 3% (0.3³): silent. Never lower the
  player itself. The real check had used a second PowerShell player as the "other app", which hid
  it (2026-12-10).
- **The release gate runs without the qwen extra; this PC's venv has it.** A setup check for the
  extra passed every local run and failed five tests on GitHub. Reproduce with
  `sys.modules["qwen_tts"] = None` in a pytest plugin (`-p`) (2026-12-10).
- **`pipx upgrade` minutes after a release said "already at latest version"**, twice, even with
  `--pip-args=--no-cache-dir`, while PyPI's index and `pip index versions` in the same venv already
  listed the new one. `pipx runpip developer-tags install --upgrade --no-cache-dir
  "developer-tags[qwen]==X"` upgraded at once (2026-12-10).
- **After `pipx runpip ... install`, `pipx list` still shows the old version**: it reads its own
  `pipx_metadata.json`, which `runpip` doesn't update (it said 0.2.0 with 0.4.0 installed). Check
  with `pipx runpip developer-tags show developer-tags` instead (2026-12-17).
- **AppleScript to an app over SSH hangs on a Mac**: the first Apple Event from a new parent needs
  Automation permission, and an SSH session can't show the prompt. `osascript` printed nothing and
  never returned; lowering on macOS can only be checked at the Mac's own screen (2026-12-10).
- **The macOS VM is an Intel Mac, and PyTorch for Intel Macs stops at 2.2.2.** developer tags needs
  2.9 or newer, so only the tests without the model run there (install with `--no-deps`).
- **The macOS VM's current disk carries weeks of changes after its newest snapshot**
  (`macOS 15-000002.vmdk`, 40 GB, last written 2026-12-05; snapshot `tools-ready` from 2026-11-17).
  Restoring a snapshot (the rule in D17/D32) would wipe them. Don't restore without the product
  owner's say.
