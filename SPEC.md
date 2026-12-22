# developer tags: specification

**Status:** M0, M1 and M2 done: 0.1.0 is on PyPI (2026-12-10). Decisions: [docs/decisions.md](docs/decisions.md).

## 1. Concept

Rap producers open their tracks with a short spoken **tag** ("... on the beat!"). developer tags
gives developers the same moment on `git push`: every push that sends something plays a short,
hyped spoken line with the developer's name, picked at random from their **tag list**, e.g.
"Kaan on the stack!" or "Kaan made another one!". It is an open-source tool for any developer
(D1), on Windows, macOS and Linux (D2), and runs entirely on the developer's machine (D24).

The voice comes from a local text-to-speech model that can be told *how* to speak a line (D3,
D18). Lines are rendered once at setup and saved as clips, so a push only plays a file (D7).

**Non-goals** (D6): a GUI; server-side or CI sounds; sounds on commit, pull or any git event
other than push; recorded audio clips supplied by the user (D3); cloned voices of real people
and real producers' tag lines (D12).

Glossary (D28). Use these words in code, CLI output, docs and logs:

- **tag**: one spoken line template, with `{name}` where the developer's name goes, e.g.
  `"{name} on the stack!"`.
- **tag list**: the developer's tags, in the settings file.
- **style**: how a tag is spoken: a plain-words instruction to the engine, e.g. "Shouting with
  excitement, hype, like a rap producer tag."
- **voice**: one of the engine's built-in speakers, e.g. `vivian`.
- **engine**: the text-to-speech model that renders tags (Qwen3-TTS 1.7B CustomVoice).
- **render**: turn a tag, with the name, style and voice, into a clip.
- **clip**: one rendered WAV file in the cache folder.
- **hook**: the `pre-push` script git runs, installed by developer tags.
- **mute**: `developer-tags off`; the hook stays installed but plays nothing.

## 2. Architecture

One Python package, `developer-tags`, installed with `pipx install developer-tags` or
`uv tool install developer-tags` (D14). It has three parts:

| Part | Runs | Owns | When it is down |
|---|---|---|---|
| **CLI** (`developer-tags ...`) | when the developer runs it | settings, clips, the hook file, the `core.hooksPath` setting | nothing plays new tags; pushes work |
| **Engine** (Qwen3-TTS, inside the CLI's environment) | only during `setup` and `render` | the model weights, in the shared Hugging Face cache | no new clips; existing clips still play |
| **Hook** (shell script) | on every `git push` | nothing; reads the settings' mute flag and clips through `play` | the push behaves as if developer tags were not installed |

The push path never loads the engine (D7): the hook starts `developer-tags play --from-hook`
detached and returns. A push is never blocked, slowed by more than 300 ms or failed by
developer tags (D8). When setup has not run, or no clip exists, a push is silent (D8).

## 3. The hook

developer tags installs one global hooks folder and points git at it with
`git config --global core.hooksPath <config folder>/hooks` (D13). The folder holds POSIX shell
scripts; Git for Windows runs them with its bundled `sh` (D37). The setting replaces each repo's
whole `.git/hooks` folder, so besides `pre-push` there is a **pass-through** script for every other
hook, which runs the repo's own with the same arguments, input and exit code (D77). A script there
that developer tags didn't write is left alone. `pre-push`:

1. Reads git's pre-push input (one line per ref being pushed). Empty input means the push sends
   nothing ("Everything up-to-date"): it remembers not to play (D5, D37).
2. If the repo has its own hook at `$(git rev-parse --git-common-dir)/hooks/pre-push` and it is
   executable, runs it with the same arguments and the same input, and keeps its exit code
   (D13, D37). The common dir is used so worktrees find the main repo's hooks; git itself is only
   asked for it in a linked worktree or a submodule, because starting it is slow on Windows.
3. If the repo's hook passed (or there is none) and the input was not empty, starts
   `developer-tags play --from-hook` detached, with its output discarded (D36, D37).
4. Prints the stale-clips line if `<cache folder>/stale` exists (§4, D31).
5. Exits with the repo hook's exit code, or 0 when there is none (D25).

`setup` writes the script with the cache folder's path and the absolute path of developer tags'
own Python interpreter filled in (`<python> -P -m developer_tags play --from-hook`), so the hook
needs no Python for steps 1-4 and works whatever `PATH` git runs with (D41). `-P` keeps Python from
importing modules from the repo being pushed (§9). `render` rewrites installed scripts, so an
upgrade reaches them.

The tag plays when the push **starts**, not when it succeeds: a push the remote rejects still
plays one (D5). A push the repo's own pre-push hook stops plays nothing (D36).

**Limits** (D13, D77): `reference-transaction`, `post-index-change` and `push-to-checkout` have no
pass-through, so a repo's own don't run. A pass-through adds about 120 ms to a commit on Windows.
Tools that install hooks (`pre-commit install`, `git lfs install`) refuse while a global hooks
folder is set; the README says how to run them. A repo that sets its own `core.hooksPath` (husky and similar) overrides
the global one, so pushes from it are silent; the README says so. Per-repo install for those
repos is later work (§11).

If a `core.hooksPath` outside a repo (the user's git config, a file it includes, or the system's) is
already set to a folder developer tags did not create, `setup`
stops, changes nothing, and prints the line to add to the developer's own pre-push hook:
`developer-tags play --from-hook &` (D22).

## 4. Rendering

**Engines** (D69): `engine = "qwen"` (the default) or `"elevenlabs"`; setup asks.

**ElevenLabs** (D69-D72): `POST /v1/text-to-speech/<elevenlabs_voice>?output_format=wav_24000`
with `{"text": "<audio tag> <line>", "model_id": <elevenlabs_model>}`, through the standard
library. The key comes only from `ELEVENLABS_API_KEY`, read at setup and render and never written
(D70). Model `eleven_v4` by default. Each tag's style becomes a bracketed audio tag in front of
the line: the default style becomes `[excited] [shouting]`, a style already in brackets is kept, any
other is wrapped in brackets. Setup lists the account's voices (`GET /v2/voices`) and stores the
chosen voice ID. Rendering sends the lines with the name to ElevenLabs and uses the account's
credits.

**Qwen3-TTS** (D18), installed with the `qwen` extra (D71): Qwen3-TTS 1.7B CustomVoice, `Qwen/Qwen3-TTS-12Hz-1.7B-CustomVoice` on Hugging
Face, pinned to the repo commit current when M0 is built, loading safetensors files only (D25,
D39). About 4.3 GB, downloaded once into the shared Hugging Face cache (D10). It renders on an
NVIDIA GPU when one is present, otherwise on the CPU in float32 (D9, D39).

**Defaults** (D38): voice `vivian`; style "Shouting with excitement, hype, like a rap producer
tag."; language English. Any tag may set its own style.

**Speed** (measured on this project's Windows PC, 16 CPU threads, no GPU, D18): about 70 s to load
the model, then 4-8 s per tag; the ten tags of 0.3.0 rendered in about 50 s, so the 39 default tags (D75, D76) take about 4 minutes
after the load.

**Long renders** are kept as they are (D34): the engine occasionally runs on (one 2 s line came
out as 16.7 s). No length cap or retry.

**Clips** (D39): each clip is saved as `<cache folder>/clips/<hash>.wav`, where the hash covers the
tag text, the name, the style, the voice and the model revision (for ElevenLabs: the voice ID, the
audio tag and `elevenlabs:<model>`, so Qwen names are unchanged and switching engine re-renders). A clip whose inputs changed no
longer matches and is simply not played. `setup` and `render` render only the tags that have no
matching clip, and delete clips that match no tag with either engine (so going back to ElevenLabs
costs no credits, D79) and what an interrupted render left.

**Loudness** (D74): `setup` and `render` scale every clip so its loudest sample sits at -1 dB below
the maximum (16-bit PCM, standard library), clips rendered before included; a clip already there
is left alone. The engines leave clips 2 to 6 dB below the maximum and uneven, so this makes
`volume = 1` (§5) louder and the tags even. The file name doesn't change, so nothing re-renders;
after upgrading, `render` once evens out the old clips.

**Stale clips** (D31): the tag list is stale when some tag has no matching clip (after an upgrade
that changes the model revision, or an edit to the settings). Nothing re-renders on its own.
`play` then picks among the matching clips, or, when none match, among every clip in the folder
(the old ones), and writes the marker file `<cache folder>/stale`; `render` removes it. While the
marker exists, the hook prints one line to the push's output: `developer-tags: clips are stale:
run developer-tags render`. (The hook prints it, not `play`, because `play` runs detached with its
output discarded, D37.)

## 5. Playing

`developer-tags play` picks a random clip among those matching the current tag list, never the
one played last (D19); the last one is remembered in `<cache folder>/last`. It plays it with the
platform's own player, started detached so the hook can exit (D37):

- Windows (`powershell.exe` by its full path, not whatever the current folder holds): `powershell -NoProfile -c "(New-Object Media.SoundPlayer '<clip>').PlaySync()"` with
  `CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP` (not `DETACHED_PROCESS`: PowerShell then exits
  without playing).
- macOS: `afplay -v <volume> <clip>`.
- Linux: each of `paplay --volume=<volume × 65536>`, `pw-play --volume=<volume>`, `aplay` found on
  `PATH`, in that order, until one plays (`paplay` is often installed with no sound server
  running; `aplay` has no volume option).

**Volume** (`volume`, 0.01 to 1, default 1, D73): the tag's own volume, applied at play time, so a
change needs no render. Windows' player has no volume option: the detached helper always runs
there and sets the player's own volume (pycaw) once it opens its audio session, even at 100%,
because Windows remembers each app's last volume.

`--dry-run` prints the tag and clip it would play, and plays nothing (D21, D26).

The detached process is
`python -P -m developer_tags.detached [--music-only] [--duck LEVEL] [--volume V] <player...>`, which
does the checks below, runs the player and logs a player that fails (§9). It doesn't run in the
repo's folder, which Windows couldn't delete meanwhile. A push waits for none of it.

**Only while music plays** (`music_only = true`, D64-D66). A push plays its tag only while a media
player reports Playing: Windows asks its media controls (pywinrt); Linux asks every MPRIS player
over D-Bus (`gdbus`); macOS asks the Music and Spotify apps (AppleScript), only when already
running. A player that doesn't answer is logged and skipped. Paused media, games, calls and notification sounds don't count. When the check can't
tell or fails, the tag stays silent and the failure is logged (D65). A plain `play` always plays.

**Lowering other audio** (`duck = true`, D61-D63): other audio goes to `duck_level` of its
volume while the player runs, then back.

- Windows: every other app's audio sessions (WASAPI, through pycaw; an app can have several), except the tag's own player
  (`powershell.exe`), even one from an earlier tag still playing. Windows remembers each app's
  volume, so a lowered player would play every later tag quietly. Once the player opens its
  session, its volume is set to full, which also repairs one an earlier version left low.
- Linux: every PulseAudio or PipeWire stream (`pactl`) except the tag players' own (`paplay`,
  `pw-play`, `aplay`, whose streams are named `pacat`, `pw-cat` and `aplay`; PulseAudio also
  remembers their volumes); nothing without a sound server.
- macOS: the Music and Spotify apps' own volume (AppleScript), only when already running; other
  apps aren't lowered. The first use asks for Automation permission.

The volumes before lowering go to `<cache folder>/duck.json` before anything is lowered. A tag
starting while another is lowering doesn't save again; the last one to end restores. A tag that ends
while another seems to be playing waits for it, up to 60 s after that one started, in case it was
killed. A file left by a killed player (older than 60 s) is restored by the next tag, `duck off` and
`uninstall`. Each call to the OS gets 5 s; failing to lower or restore one app is logged and stops
neither the other apps nor the tag.

Test seams (D40): `DEVELOPER_TAGS_CONFIG_DIR` and `DEVELOPER_TAGS_CACHE_DIR` replace the two
folders; `DEVELOPER_TAGS_PLAYER` replaces the player with a command that gets the clip path as its
last argument; `DEVELOPER_TAGS_DUCK_LOG` replaces lowering and restoring with lines written to that
file; `DEVELOPER_TAGS_MUSIC` answers the music check (`playing` or anything else). The tests use them; they are not documented for users.
`--from-hook` writes errors to the log (§9) instead of the terminal and never exits non-zero.
When muted (`off`), `play --from-hook` does nothing; a plain `play` still plays.

## 6. Settings

One TOML file in the OS's config folder (D20), e.g. `~/.config/developer-tags/config.toml` on Linux,
`%LOCALAPPDATA%\developer-tags\config.toml` on Windows (D43). Clips, the last-played marker, the stale
marker and the log live in the OS's cache folder (`%LOCALAPPDATA%\developer-tags\Cache` on Windows). Exact paths come from the platform's standard folders.

```toml
version = 1
name = "Kaan"
engine = "qwen"                   # or "elevenlabs" (§4)
voice = "vivian"                  # the Qwen speaker
elevenlabs_voice = ""             # an ElevenLabs voice ID, picked at setup
elevenlabs_model = "eleven_v4"
style = "Shouting with excitement, hype, like a rap producer tag."
muted = false
duck = false        # lower other audio while a tag plays (§5)
duck_level = 0.3    # to 30% of its volume
volume = 1.0        # the tags' own volume, 0.01 to 1 (§5)
music_only = false  # pushes play a tag only while music is playing (§5)

[[tags]]
text = "{name} on the stack!"

[[tags]]
text = "{name} made another one!"
style = "Proud and smug, slow, deep, like a movie trailer narrator."
```

The settings file is a **public interface** (D30): `version` is required, and every later release
reads every earlier version. A file that can't be read, or has a wrong value (`volume` 0.01 to 1,
`duck_level` 0 to 1, true or false without quotes), stops every command with a message, `setup`
included: it never overwrites a file it can't read. Commands that change a setting keep the
developer's comments. The name is set only here (D4); `setup` asks for it, prefilled with
`git config user.name`.

**Default tag list** (D19, D75, D76), all original lines, written in the shape of real producer tags
(a name drop, a call and answer, a hype line) about pushing code:

1. `{name} on the stack!`
2. `{name} made another one!`
3. `{name} is cooking again!`
4. `{name}, ship it!`
5. `Straight from {name}'s keyboard!`
6. `Who pushed that? {name} pushed that!`
7. `Yo, {name}, you pushing again?`
8. `Tests green, {name} on the scene!`
9. `It compiles! {name} did that!`
10. `Somebody stop {name}!`
11. `Make some noise for {name}!`
12. `Ladies and gentlemen... {name}!`
13. `{name} in the building!`
14. `{name} back at it again!`
15. `{name} put that on main!`
16. `{name} just shipped it!`
17. `That's a {name} commit, baby!`
18. `{name} with the heat!`
19. `{name} going crazy on the keyboard!`
20. `Late night push from {name}!`
21. `{name} been coding all night!`
22. `{name} said ship it, so we ship it!`
23. `Straight to production! It's {name}!`
24. `Reviewers can't keep up with {name}!`
25. `No bugs, just {name}!`
26. `{name}, they not ready!`
27. `{name} don't miss!`
28. `Okay, {name}, I see you!`
29. `{name} pushed it, the servers felt it!`
30. `First try! {name} didn't even run the tests!`
31. `Coffee in, code out. {name}!`
32. `{name} turned the repo up!`
33. `{name} on the keys!`
34. `Merge conflicts fear {name}!`
35. `{name} cooked it, git served it!`
36. `Ain't no rollback, it's {name}!`
37. `One more for {name}!`
38. `Another day, another push from {name}!`
39. `Hold up... {name} pushed again!`

## 7. Commands

The CLI is `developer-tags` (D15, D21):

| Command | Does | Milestone |
|---|---|---|
| `setup [--name NAME] [--engine qwen\|elevenlabs] [--elevenlabs-voice ID] [--duck \| --no-duck] [--music-only \| --no-music-only] [--volume PERCENT]` | asks the name (prefilled from git; `--name` skips the question, D42), the engine and for ElevenLabs the voice (D69, D72) and, in a terminal, whether to lower other audio and whether to play only while music plays (default: the stored answers, else no; D63, D66) and the tags' volume in percent (default: the stored one, else 100; D73), writes the settings with the default tag list if none exist, installs the hook and `core.hooksPath` (or refuses, §3), downloads the model if needed, renders missing clips. Safe to run again: updates the name, renders only what is missing, re-checks the hook (D39). | M0 (refusal in M1) |
| `play [--dry-run] [--from-hook]` | §5 | M0 |
| `uninstall` | restores anything left lowered (§5), removes the hook folder, the `core.hooksPath` setting it added, the settings and the clips; keeps the model weights, printing their path and size (D23). Leaves git's config as it was before setup. | M0 |
| `render` | renders missing clips and deletes unmatched ones, after the developer edits the settings; updates the installed hook scripts (§3) | M1 |
| `off` / `on` | mute / unmute | M1 |
| `music-only on` / `music-only off` | pushes play a tag only while music is playing, or always (§5) | after M1 (D64) |
| `volume [PERCENT]` | show the tags' volume, or set it (1 to 100) (§5) | after M2 (D73) |
| `duck on` / `duck off` | lower other audio while a tag plays, or not (§5); `off` restores anything left lowered | after M1 (D61) |

## 8. Install, upgrade, uninstall

- **Install** (D71): `pipx install developer-tags` for ElevenLabs (no PyTorch);
  `pipx install "developer-tags[qwen]"` for the local voice, which downloads PyTorch with the package
  (about 1.2 GB on Windows, CPU build) and the model at the first setup (4.3 GB) (D10). Then
  `developer-tags setup`. Choosing qwen without the extra stops with that install line.
- **Release** (D68): publishing a GitHub release whose tag is `v<version>` runs
  `.github/workflows/publish.yml`: the gate on Ubuntu, `uv build`, and an upload to PyPI through
  trusted publishing (environment `pypi`; no stored token). Actions are pinned to commits (D78).
- **Upgrade:** `pipx upgrade developer-tags`, then `developer-tags render`, which updates the hook
  scripts (§3). A release that changes the model revision or render
  settings makes clips stale (§4); the developer runs `developer-tags render` (D31). A release
  that changes the settings format still reads the old one (D30).
- **Uninstall:** `developer-tags uninstall`, then `pipx uninstall developer-tags`. The model stays
  in the Hugging Face cache, which other tools may share (D23).

## 9. Data and trust

- **Data** (D24): the settings file (name, voice, styles, tags), the clips and a log. With Qwen,
  nothing leaves the machine except the one-time model download from Hugging Face. With
  ElevenLabs (D69), each render sends the tag lines with the name to ElevenLabs. No telemetry from developer
  tags; Hugging Face Hub telemetry is switched off (`HF_HUB_DISABLE_TELEMETRY=1`) before the engine loads.
  Nothing to back up or migrate beyond §6's versioning.
- **Trust** (D25): the model is fetched at a pinned commit, safetensors only. The hook reads no
  repository content (nor does Python import modules from it, or Windows find programs in it), sends nothing anywhere and never changes git's result: its exit code is the
  repo hook's, or 0. Errors from `play --from-hook` go to `<cache folder>/developer-tags.log`.
- **Never shipped** (D12): cloned voices of real people, or real producers' tag lines.

## 10. Code layout

All owned by track A in M0 (D35).

| Path | Owns |
|---|---|
| `src/developer_tags/cli.py` | the `developer-tags` commands (§7) |
| `src/developer_tags/config.py` | settings: paths, reading and writing `config.toml`, versions (§6) |
| `src/developer_tags/clips.py` | clip names per engine, the Qwen model id and its pinned revision, ElevenLabs audio tags (§4); shared by render and play |
| `src/developer_tags/render.py` | rendering with the chosen engine; the Qwen engine (model download, device); the only module that imports torch, and only for Qwen (§4) |
| `src/developer_tags/elevenlabs.py` | the ElevenLabs engine: its HTTP API, voices, model check (§4, D69-D72) |
| `src/developer_tags/play.py` | picking and playing a clip (§5); imports nothing heavy |
| `src/developer_tags/detached.py` | the detached player process (§5) |
| `src/developer_tags/media.py` | whether a media player is playing (§5, D64) |
| `src/developer_tags/duck.py` | lowering and restoring other audio, per OS (§5, D61) |
| `.github/workflows/publish.yml` | a published GitHub release goes to PyPI (§8, D68) |
| `.github/workflows/ci.yml` | the gate on every push and pull request, on each OS (§12, D78) |
| `src/developer_tags/hook.py` | the `pre-push` and pass-through scripts, installing and removing them and `core.hooksPath` (§3) |
| `tests/` | pytest; nothing here loads the model unless marked `model`; `fake_player.py` stands in for the audio player |
| `scripts/gate.py` | the gate (§12) |
| `scripts/pre-push` | the repo's own pre-push hook, which runs the gate; copy it to `.git/hooks/` once per clone |

## 11. Roadmap

**M0: a tag on push, on Windows** (D33)

- [x] `setup` on a throwaway git config renders every default tag (188084a; `test_render_default_tags`).
- [x] A push plays a clip, heard by the product owner, and the hook adds under 300 ms to the push
      (225 ms; heard on the first push to GitHub, 2026-12-10, 3f0e061).
- [x] The repo's own pre-push hook still runs, and its exit code still decides the push (188084a).
- [x] A push that sends nothing plays no clip (188084a).
- [x] `play --dry-run` names a valid clip, never the same one twice in a row (188084a).
- [x] `uninstall` leaves git's config and folders as they were before setup (188084a).

**M1: every platform, everyday use**

- [x] The tests pass on Linux (`devtags-linux`, with the model) and macOS (the Intel VM, without
      the model) (3f0e061, D56).
- [x] `render`, `off` / `on` (188084a, built early).
- [x] `setup` refuses when another global `core.hooksPath` exists (D22) (188084a, built early).
- [x] The stale-clips hint (D31) (188084a, built early).
- [x] Settings `version` handling, with a test reading a version-1 file (D30) (188084a, built early).
- [x] §13's open questions answered (D50-D55).

**M2: published** (D27)

- [x] README (including the husky limit, §3), LICENSE (MIT, D16; copyright Kaan, D59).
- [x] A public GitHub repo, with the product owner's go-ahead (2026-12-10):
      https://github.com/GamehunterKaan/developer-tags
- [x] A PyPI release of `developer-tags`, with the product owner's go-ahead (0.1.0, 2026-12-10):
      https://pypi.org/project/developer-tags/

**Later, unscheduled:** per-repo install for repos with their own hooks folder (D13); cloning the
developer's own voice from a sample (D12); other engines.

## 12. Verification

How each feature is proved, venue by venue: [docs/test-plan.md](docs/test-plan.md) (D26).

- **Automated, without ears**, before every push through `python scripts/gate.py`: ruff format
  check, ruff lint, pytest without the model. Tests use a throwaway git config
  (`GIT_CONFIG_GLOBAL`), throwaway repos and a fake player, so they never touch the developer's
  real git setup (D32). GitHub runs the same gate on Windows, Linux and macOS for every push to
  master and every pull request (D78), without the hook-overhead and real-player tests, which need
  a quiet machine and a sound device.
- **With the model** (`pytest -m model`): rendering every default tag; run by hand before a
  milestone closes.
- **By ear:** a listening checklist on each OS before a milestone closes (hands-on-checks skill).
- **Venues:** this Windows PC; the VirtualBox VM `devtags-linux` (Ubuntu 24.04, D53, D54); the
  macOS 15 VMware VM (Intel), restored to `tools-ready` before and after each use (D17, D52).

## 13. Open questions

1. **Linux install size.** Measured: PyPI's Linux torch brings 2.98 GB of wheels (2.44 GB of CUDA
   libraries); PyTorch's CPU index brings a 210 MB torch. Answered (D45, D50): the README tells
   Linux users without an NVIDIA GPU to install from the CPU index; on Ubuntu 24.04 that gives
   torch 2.15.0+cpu, no CUDA packages and a 1.9 GB environment.
2. **macOS.** On the macOS VM (Intel, D52) every test without the model passes and `afplay` plays
   detached. The model can't run there: PyTorch for Intel Macs stops at 2.2.2, below the 2.9 that
   developer tags needs, so developer tags can't be installed on an Intel Mac at all. Apple Silicon
   is unmeasured (no machine). Decided (D55): macOS means Apple Silicon only.
3. **Python versions.** Answered on Windows: 3.12, 3.13 and 3.14 pass every test including a model
   render (D46). Linux: 3.12 passes every test including the model. macOS: 3.12 without the model.
4. **Linux venue.** Settled: `devtags-linux`, a linked clone of another project's `BG-Linux` (D53, D54).
