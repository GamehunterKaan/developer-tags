# Decision log

Why developer tags is built the way it is. SPEC.md says *what*; this file says *why*, so nobody
re-argues a settled choice without knowing its reason.

- Read the relevant entries before proposing to change a decision.
- Decisions are made with the product owner in numbered question rounds. Append the outcome here
  and update SPEC.md in the same commit.
- To reverse a decision, add an entry naming the one it supersedes; the old one stays.

D1-D39 come from the start-project interview (2026-12-10): six rounds of questions (Q1-Q45) and
three spikes run on the product owner's Windows PC. The recommendations were the interviewing
session's own; no advisor was used (D32). Numbers: D40-D49 belong to track A, D50 and up to the main
session (D35).

**D1. developer tags is published for other developers (the product owner, 2026-12-10).** Q1: just
the product owner, or published? *Decision:* published, open source, for any developer who wants it.
*The price:* install, uninstall, compatibility of the settings file and the README all matter from
the start (D14, D23, D30); a private script could have skipped them.

**D2. It runs on Windows, macOS and Linux; Windows first (the product owner, 2026-12-10).** Q2.
*Decision:* all three. M0 is Windows only (this PC); M1 brings Linux and macOS (D33). *The price:*
three audio players to support and test; macOS only through a VM (D17).

**D3. A list of tag lines, spoken by a local text-to-speech model that can sound emotional (the
product owner, 2026-12-10).** Q3 offered system TTS, user-supplied clips or both; the answer was
none of them: "list of template lines, with local and voice models that can simulate emotions".
*Decision:* the developer writes tags; a local model renders them with a style (D18). No
user-supplied audio clips. *The price:* a multi-GB model download (D10) and a minutes-long setup,
instead of a flat but instant system voice.

**D4. The name comes from the settings file only (the product owner, 2026-12-10).** Q4 offered git
`user.name`, the settings, or the commit author. *Decision:* the settings file's `name` (Q4 b).
`setup` prefills its prompt with `git config user.name` (Q42), but after that only the settings
count. *The price:* a developer who changes their git name must change it here too.

**D5. The tag plays when a push starts, via pre-push (the product owner, 2026-12-10).** Spike: on git
2.55.0.windows.3, `pre-push` fires on every push, including a push the remote rejects
(non-fast-forward); its input is empty when the push sends nothing. `reference-transaction` fires
(`committed` on `refs/remotes/...`) only after a successful push, but also on a push that sends
nothing. *Decision:* play from `pre-push` (Q5 a); skip when its input is empty. *The price:* a push
the remote rejects still plays a tag. Success-only would need two hooks and state between them;
not planned.

**D6. First release: on every push that sends something, a random tag with your name, without
slowing the push (the product owner, 2026-12-10).** Q6. *Decision:* that sentence; non-goals: a
GUI, server-side or CI sounds, sounds on commit or pull. "From any repo on this machine" was
narrowed by D13. *The price:* none beyond the non-goals.

**D7. The push path never loads the model; tags are rendered once and cached (the product owner,
2026-12-10).** Stated as settled in round 2; the product owner did not object. Follows from D4 (the
name is fixed, so every clip can be rendered ahead) and from model load times of 10-70 s (D11,
D18). *Decision:* `setup` and `render` render clips; a push only plays one. *The price:* editing the
tag list needs a render step before the new tags play.

**D8. developer tags never blocks, slows or fails a push; without clips it is silent (the product
owner, 2026-12-10).** Stated as settled in round 2. Spike: a hook that starts a detached child
process returned and the push finished in about 390 ms; the child kept running after git exited.
Starting the Windows player detached from Python returned in 34 ms. *Decision:* the hook adds under
300 ms; any developer-tags failure leaves the push untouched. *The price:* failures are silent at
push time; they go to a log (D25).

**D9. Rendering must work on a CPU-only laptop (the product owner, 2026-12-10).** Q7 a. *Decision:*
CPU must work; a GPU is used when present (D39). *The price:* setup takes minutes on CPU (D18).

**D10. A one-time download of a few GB is acceptable (the product owner, 2026-12-10).** Q8 a.
*Decision:* PyTorch plus model weights, several GB, once. *The price:* first setup is slow on a slow
connection.

**D11. Spike: Chatterbox runs on this CPU (the product owner asked for the spike now, 2026-12-10).**
Q9 a: test now rather than in M0. Measured on the product owner's Windows PC (16 threads, no
GPU), `chatterbox-tts` 0.1.7, PyTorch 2.6.0+cpu, Python 3.11: original model load 13.2 s, renders
6.5 s for a ~1.2 s line (16.3 s for the first); Turbo load 10.5 s, renders 2.8-6.4 s for 1.3-3.4 s
lines. Weights about 3 GB (original) and 4 GB (Turbo). Gotchas: it crashed until `setuptools<81`
was installed (its watermarker imports `pkg_resources`); it pins `transformers==5.2.0` and adds an
inaudible watermark to every clip; the project was retired in August 2026. *Decision:* Chatterbox
is viable on CPU; the engine choice is D18. *The price:* the spikes left about 7 GB of
Chatterbox weights and 6.7 GB of Qwen weights in the product owner's Hugging Face cache.

**D12. Only the engine's built-in voices; no cloned real people, no real producers' tags (the
product owner, 2026-12-10).** Q10 a. *Decision:* built-in voices only in the first release; never
ship a cloned voice of a real person or a real producer's tag line. *The price:* developers can't
use their own voice yet; cloning their own voice is later work.

**D13. One global hooks folder that chains to each repo's own hook; repos with their own hooks
folder stay silent (the product owner, 2026-12-10).** Spike (git 2.55): with a global
`core.hooksPath`, a repo's `.git/hooks/pre-push` no longer runs; a repo that sets its own
`core.hooksPath` (husky-style) overrides the global one and the global hook does not run. Q11 a.
*Decision:* global `core.hooksPath`; our hook runs the repo's own `pre-push` (D37). Amends D6's
"from any repo on this machine". *The price:* husky-style repos play nothing; per-repo install
(Q11 c) is later work.

**D14. Installed as a Python package with pipx or uv (the product owner, 2026-12-10).** Q12 a. Every
candidate engine is Python. *Decision:* `pipx install developer-tags` or `uv tool install
developer-tags`. *The price:* needs Python on the machine; the environment carries PyTorch (about
1.2 GB on Windows).

**D15. The tool is called developer tags: package and command `developer-tags` (the product owner,
2026-12-10).** Q13 (the product owner's own name), Q17 b. `developer-tags` was free on PyPI on
2026-12-10. *Decision:* package `developer-tags`, command `developer-tags`, import
`developer_tags`. *The price:* a long command to type; only `setup` and `render` are typed often.

**D16. MIT licence (the product owner, 2026-12-10).** Q14 a. *Decision:* MIT. *The price:* none;
compatible with the engine's Apache-2.0 code and weights (D18).

**D17. Test machines: this Windows PC, WSL Ubuntu, and the macOS 15 VMware VM (the product owner,
2026-12-10).** Q15, Q18: "its already set up you can just use it". Found: `C:\macos-vm\vm\macOS
15\macOS 15.vmx`, guest `darwin24-64`, 6 vCPUs, 16 GB, HD audio, NAT, two snapshots; WSL has
Ubuntu (WSL 2). *Decision:* these are the venues; the VM is restored to a snapshot before and
after use (D32). *The price:* no real Mac and no GPU on macOS, so Mac speed is measured in a VM.

**D18. Engine: Qwen3-TTS 1.7B CustomVoice (the product owner, 2026-12-10).** Research (2026-12-10):
of the local models with emotion control, Chatterbox (MIT, retired) and Qwen3-TTS (Apache-2.0,
maintained, official support CUDA only) fit a published, permissive, CPU-capable tool; others had
non-commercial weights, no emotion control, or no CPU path. Spike, same PC, `qwen-tts` 0.1.1,
PyTorch 2.15.0+cpu, Python 3.12: 0.6B load 43.6 s (first load, includes download), renders
4.5-5.2 s for 2.0-2.3 s lines, 2.4 GB; 1.7B load 68.2 s, renders 4-8 s for 1.2-2.5 s lines, 4.3 GB;
one 1.7B render ran on to 16.7 s for a 2 s line. The two engines can't share one environment
(`transformers==5.2.0` against `==4.57.3`). Q16 chose Chatterbox Turbo "right now but lets try qwen
too"; Q28 chose Qwen 1.7B; after hearing ten tags from each, the product owner confirmed "Qwen 1.7B,
vivian". *Decision:* Qwen3-TTS 1.7B CustomVoice, one engine. *The price:* the largest download and
slowest load of the candidates, an occasional long clip (D34), and no CPU support promised by
the vendor.

**D19. Ten original default tags, played at random, never the same twice in a row (the product
owner, 2026-12-10).** Q19 a, Q41. *Decision:* the ten tags in SPEC §6, plus any the developer
adds. *The price:* with one tag in the list the "never twice" rule can't hold; it then repeats.

**D20. Settings in one TOML file in the OS's config folder; clips in its cache folder (the product
owner, 2026-12-10).** Q20 a. *Decision:* `config.toml` under the platform's config folder; clips,
the last-played marker and the log under its cache folder. *The price:* paths differ per OS; the
docs must list them.

**D21. The CLI: setup, render, play, off/on, uninstall (the product owner, 2026-12-10).** Q21.
*Decision:* exactly these, with `play --dry-run` printing its pick without playing. *The price:*
editing tags means editing TOML by hand; no `add` command.

**D22. setup refuses when another global hooks folder exists (the product owner, 2026-12-10).**
Q22 a. *Decision:* change nothing and print the line to add to the developer's own pre-push hook
(`developer-tags play --from-hook &`). Never edit files developer tags didn't create. *The price:*
those developers wire it up by hand, without the chaining and empty-push check of our hook.

**D23. uninstall keeps the model weights (the product owner, 2026-12-10).** Q23 a. *Decision:*
remove the hook, the git setting, the settings and the clips; keep the weights in the shared
Hugging Face cache, printing their path and size. *The price:* 4.3 GB stays until the developer
deletes it.

**D24. Everything stays on the machine; no telemetry (the product owner, 2026-12-10).** Q24.
*Decision:* local files only; the only network use is the model download, with Hugging Face
telemetry off. *The price:* no usage data, ever.

**D25. Trust: pinned model, safetensors only, a hook that reads nothing and never changes git's
result (the product owner, 2026-12-10).** Q25. *Decision:* SPEC §9. *The price:* a model update
needs a developer-tags release that moves the pin (and re-renders, D31).

**D26. Proof: automated tests without ears before every push; model and listening checks before a
milestone closes (the product owner, 2026-12-10).** Q26 a, Q37 a. *Decision:* `python
scripts/gate.py` (ruff format, ruff lint, pytest without the model) before every push; `pytest -m
model` and a listening checklist per OS by hand before a milestone closes; no CI for now. *The
price:* a regression in rendering can land between milestone closes.

**D27. Published as a public GitHub repo and a PyPI release in M2 (the product owner,
2026-12-10).** Q27 a. *Decision:* both, each with the product owner's go-ahead at the time.
*The price:* none until M2.

**D28. Glossary: tag, tag list, style, voice, engine, render, clip, hook, mute (the product owner,
2026-12-10).** Q29. *Decision:* SPEC §1's definitions. *The price:* none.

**D29. No deadline and no budget (the product owner, 2026-12-10).** Q30. *Decision:* a hobby
project at the product owner's pace; everything runs locally at $0. *The price:* nothing paid can
be planned in (cloud test machines, a real Mac).

**D30. The settings file is a public interface with a version (the product owner, 2026-12-10).**
Q31 a. *Decision:* `version = 1` is required; every later release reads every earlier version.
*The price:* format changes need a reader for each old version.

**D31. After an upgrade, stale clips keep playing and the hook says to run render (the product
owner, 2026-12-10).** Q32 a. *Decision:* old clips still play; one line, "clips are stale: run
developer-tags render", in the push output; nothing re-renders on its own. *The price:* until the
developer runs render, new or changed tags don't play.

**D32. One building session, no advisor, notes outside git, the real git config off-limits (the
product owner, 2026-12-10).** Q33, with "advisor is not needed in this project". *Decision:* the
product owner decides design; one session builds; no advisor session (sessions recommend
themselves and say so); shared notes in `D:\Projects\developer-tags-notes\`; tests never touch the
real global git config (they use `GIT_CONFIG_GLOBAL`), and the macOS VM is used only between
snapshot restores. *The price:* no second opinion on design questions.

**D33. Milestones: M0 a tag on push on Windows; M1 every platform; M2 published (the product
owner, 2026-12-10).** Q34. *Decision:* SPEC §11. *The price:* nobody else can install it until M2.

**D34. Long renders are kept as they are (the product owner, 2026-12-10).** Q35 offered a 6 s cap
with up to three re-renders. *Decision:* no cap, no retry (Q35 b); M0's first acceptance box no
longer checks clip length. *The price:* now and then a tag runs on (16.7 s was seen); the developer
deletes the clip and runs render, or lives with it.

**D35. M0 is one track, A, owning the whole repo (the product owner, 2026-12-10).** Q36.
*Decision:* track A owns `src/developer_tags/`, `tests/`, `scripts/`; critical path hook and play →
render → setup/uninstall; numbers D40-D49 for track A, D50 and up for the main session. *The
price:* no parallel work in M0.

**D36. The tag plays only after the repo's own pre-push hook passes (the product owner,
2026-12-10).** Q38 a. *Decision:* run the repo's hook first; play only if it exits 0. *The price:*
a slow repo hook delays the tag.

**D37. The hook is a POSIX shell script that chains, then starts play detached (the product
owner, 2026-12-10).** Q39. *Decision:* SPEC §3: read the input, skip when empty, run
`$(git rev-parse --git-common-dir)/hooks/pre-push` with the same input and arguments, start
`developer-tags play --from-hook` detached, exit with the repo hook's code. *The price:* depends on
`sh` (Git for Windows bundles it); the stale-clips line has to be printed by the script, since
`play` runs detached (SPEC §4; the interviewing session's reading of D31 with D37).

**D38. Default voice vivian, default style "Shouting with excitement, hype, like a rap producer
tag." (the product owner, 2026-12-10).** Q40 changed to a female voice; the product owner heard
serena, vivian, ono_anna and sohee, then ten tags in vivian, and chose vivian. *Decision:* those
defaults; any tag may set its own style. *The price:* vivian is not a native English voice on
paper; other voices are one settings line away.

**D39. Clips named by a hash of their inputs; GPU if present, else CPU; setup safe to re-run (the
product owner, 2026-12-10).** Q43, Q44, Q45. *Decision:* clip name = hash of tag text, name, style,
voice, model revision; render on CUDA when available, else CPU float32; model pinned to the commit
current when M0 is built; re-running setup updates the name, renders only what's missing and
re-checks the hook. *The price:* a changed style or name re-renders the affected clips.

**D40. Test seams: three environment variables replace the folders and the player (provisional
(main session), track A, 2026-12-10).** The hook tests push for real, so `play --from-hook` runs in
a separate process that must find throwaway folders and a silent player. *Decision:*
`DEVELOPER_TAGS_CONFIG_DIR`, `DEVELOPER_TAGS_CACHE_DIR` and `DEVELOPER_TAGS_PLAYER` (a command that
gets the clip path as its last argument); not documented for users (SPEC §5). *The price:* three
environment variables anyone could set; the README stays silent about them.

**D41. The hook calls developer tags' own Python by absolute path (provisional (main session),
track A, 2026-12-10).** Git runs hooks with whatever `PATH` it inherited; a pipx shim may not be on
it. *Decision:* `setup` writes `<sys.executable> -m developer_tags play --from-hook` into the hook.
*The price:* if the environment moves (a reinstall into another path), the hook fails silently
(logged nowhere, since the interpreter itself is missing) until `setup` runs again.

**D42. `setup --name NAME` skips the question (provisional (main session), track A, 2026-12-10).**
Needed for tests and scripted installs. *Decision:* optional flag; without it, setup asks as D4
says. *The price:* one more option on a public command.

**D43. Settings and cache folders on Windows are under `%LOCALAPPDATA%` (provisional (main
session), track A, 2026-12-10).** SPEC §6 first said `%APPDATA%` (roaming). platformdirs' default
config folder on Windows is the local one, and clips (100s of KB each) shouldn't roam. *Decision:*
`%LOCALAPPDATA%\developer-tags\config.toml`; cache `%LOCALAPPDATA%\developer-tags\Cache`.
*The price:* settings don't follow a roaming Windows profile.

**D44. Requires Python 3.12 or newer and PyTorch 2.9 or newer (provisional (main session), track
A, 2026-12-10).** Only 3.12 with PyTorch 2.15 CPU is tested (open question 3). *Decision:*
`requires-python = ">=3.12"`, `torch>=2.9`, `qwen-tts==0.1.1` pinned. *The price:* 3.13 and 3.14 are
declared but untested until M1.

**D45. Linux users without an NVIDIA GPU install PyTorch from its CPU index (provisional (main
session), 2026-12-10).** Measured from PyPI metadata (no Linux machine ran): the default Linux
torch 2.15.0 pulls 15 nvidia packages and triton, 2.98 GB of wheels, 2.44 GB of them CUDA; the CPU
build is 210 MB. *Decision:* the README tells those users to add
`--pip-args="--extra-index-url https://download.pytorch.org/whl/cpu"` to `pipx install`; the
package itself doesn't pin an index. *The price:* one more install line for Linux users; whether pip
picks the `+cpu` build with that flag is reasoned, not tried on Linux.

**D46. Python 3.12, 3.13 and 3.14 are supported (provisional (main session), 2026-12-10).** Every
test, including a model render, passed on each in fresh environments on Windows (docs/test-results.md).
*Decision:* keep `requires-python = ">=3.12"`; D44's "untested" price no longer holds on Windows.
*The price:* Linux and macOS still unchecked.

**D50. The product owner's review of the overnight provisional decisions (2026-12-10).** Seven
items, D40-D46; the answer: "confirmed". All stand as written.
1. **D40 confirmed:** test seams `DEVELOPER_TAGS_CONFIG_DIR`, `DEVELOPER_TAGS_CACHE_DIR`,
   `DEVELOPER_TAGS_PLAYER`, undocumented for users.
2. **D41 confirmed:** the hook calls developer tags' own Python by absolute path.
3. **D42 confirmed:** `setup --name NAME`.
4. **D43 confirmed:** settings and clips under `%LOCALAPPDATA%` on Windows.
5. **D44 confirmed:** Python 3.12 or newer, PyTorch 2.9 or newer, `qwen-tts==0.1.1`.
6. **D45 confirmed:** Linux users without an NVIDIA GPU install PyTorch from its CPU index.
7. **D46 confirmed:** Python 3.12-3.14 supported.

**D51. The listening check waits until developer tags is on GitHub (the product owner,
2026-12-10).** The brief asked the product owner to hear a tag to close M0; the answer: "i will do
it once we publish to github". *Decision:* M0's listening box moves to M2, after the GitHub repo
exists; M0 closes on its other boxes. *The price:* nobody hears a real tag through the real hook
before publishing; until then the silent real-player test (`test_real_player_outlives_the_push`)
is the only check of the player.

**D52. The macOS VM may be restored to a snapshot (the product owner, 2026-12-10).** The brief
said a restore would wipe 40 GB written after the newest snapshot (`tools-ready`, 2026-11-17); the
answer: "you may restore it". *Decision:* the VM may be restored to `tools-ready` before and after
use. *The price:* the VM's changes since 2026-11-17 are lost at the first restore.

**D53. Linux is tested in a VirtualBox VM, not WSL (the product owner, 2026-12-10).** WSL can't
start on this PC; the answer: "use a vm in virtualbox". *Decision:* a VirtualBox VM is the Linux
venue. Which VM is open: every Ubuntu VM there belongs to another project (SPEC §13).
*The price:* none yet.

**D54. The Linux VM is `devtags-linux`, a linked clone of another project's `BG-Linux` (the main session's
recommendation, taken by the product owner, 2026-12-10).** Settles D53's open point. *Decision:*
`VBoxManage clonevm BG-Linux --snapshot clean --options link --name devtags-linux`, on plain NAT
(not that project's NAT network) with SSH forwarded to 127.0.0.1:2290, reached as root with that project's
lab key and a known_hosts file of its own. `BG-Linux` and that project's network are never changed.
*The price:* the Linux venue depends on another project's base image and key; if that project replaces
`BG-Linux`'s `clean` snapshot, the clone is recreated. Rejected: a fresh Ubuntu VM (a 3 GB download
and a manual install).

**D55. macOS support means Apple Silicon only (the main session's recommendation, taken by the
product owner, 2026-12-10).** Measured on the macOS VM: PyTorch for Intel Macs stops at 2.2.2,
below the 2.9 developer tags needs. *Decision:* the README says Intel Macs aren't supported; the
Intel VM keeps testing the hook and the player without the model. *The price:* no Intel Mac users,
and the model on macOS stays unmeasured until someone runs it on Apple Silicon.

**D56. Linux and macOS are covered by tests, not by listening (the product owner, 2026-12-10).**
M1 asked for the listening checklist on each OS and the model on Apple Silicon; the answer: "if
linux tests pass thats all needed". *Decision:* M1 needs the tests on `devtags-linux` (all, with
the model) and on the macOS VM (without the model); nobody listens on Linux or macOS, and the
model on Apple Silicon is not run before release. *The price:* a Linux desktop's or a Mac's sound
path is checked only up to the player process outliving the push.

**D57. No GitHub issues (the product owner, 2026-12-10).** The answer: "we dont need em its almost
complete anyways". *Decision:* remaining work stays in SPEC §11 and §13. *The price:* none worth
naming at this size.

**D58. A name the voice says wrong is fixed by spelling it as it sounds (the product owner's pick,
2026-12-10).** The model said "Kaan" wrong. Nine samples (spellings and voices) were rendered; the
product owner picked vivian saying "Kaahn". *Decision:* the `name` setting is only ever spoken, so
it holds the spelling that sounds right (`setup --name Kaahn`); the README says so. A separate
spoken-name setting (the main session's first idea) was dropped: nothing shows the name.
*The price:* users find a working spelling by trial; `play --dry-run` prints the respelled name.

**D59. The LICENSE names Kaan as copyright holder (the product owner, 2026-12-10).** The draft said
"developer tags contributors"; the answer: "Kaan". *Decision:* `Copyright (c) 2026 Kaan`, MIT.
*The price:* outside contributions later keep their own copyright under the same license.

**D60. Another project's name is removed from the public repo and its history (the product owner,
2026-12-10).**
Asked whether only "BG" was mentioned; it wasn't. *Decision:* reword it ("another project") in
every commit and force-push. *The price:* every commit hash from 16db934 (now 3f0e061) on changed; old hashes
quoted anywhere outside the repo no longer resolve.

**D61. Lowering other audio while a tag plays: Windows, Linux and macOS (the product owner,
2026-12-10).** *Decision:* Windows lowers every other app's audio session (pycaw, WASAPI); Linux
lowers every other PulseAudio/PipeWire stream (`pactl`), and does nothing without a sound server;
macOS lowers the Music and Spotify apps' own volume through AppleScript, only when they're already
running. Lowering, playing and restoring all happen in the detached player process, so a push
waits for none of it. *The price:* a new Windows-only dependency (pycaw); on macOS other apps are
not lowered, and the first use asks for Automation permission.

**D62. Other audio goes to 30% of its volume (the main session's recommendation, taken by the
product owner, 2026-12-10).** *Decision:* `duck_level = 0.3` in config.toml, changeable there.
The volumes before lowering are saved to a file in the cache folder and restored when the tag
ends; a leftover file (a player killed mid-tag) is restored on the next play, on `duck off` and on
`uninstall`. A tag that starts while another is lowering doesn't save again, so the second can't
save 30% as the original. *The price:* if the player is killed, other audio stays low until the
next tag or `duck off`.

**D63. Setup asks whether to lower other audio; off by default (the product owner, 2026-12-10).**
*Decision:* setup asks once ("Lower other audio while a tag plays? [y/N]") when run in a terminal
and no `--duck` / `--no-duck` was given; a re-run keeps the stored answer as its default.
`developer-tags duck on` / `duck off` change it later. The setting doesn't change any clip.
*The price:* one more question at setup.

**D64. A tag can be limited to when music is playing; "music" means a media player reporting
Playing (the main session's recommendation, taken by the product owner, 2026-12-10).**
*Decision:* `music_only = true` makes a push play its tag only while a media player is playing:
Windows asks its media controls (pywinrt, `GlobalSystemMediaTransportControlsSessionManager`),
Linux asks every MPRIS player over D-Bus (`gdbus`), macOS asks the Music and Spotify apps
(AppleScript) when they're running. Paused media, games, calls and notification sounds don't
count. The check runs in the detached player process, so a push waits for none of it. *The price:*
three more Windows-only packages (pywinrt); on macOS a browser or other player is invisible, so
the tag stays silent there.

**D65. When the check can't tell, the tag stays silent (the product owner, 2026-12-10).** Asked
whether to play when there's no media-controls support or the check fails; the answer: stay
silent. *Decision:* anything but a confirmed Playing means no tag; a failed check is logged.
*The price:* on a machine where the check can't work (no D-Bus session on Linux, a Mac playing
from a browser), `music_only` silences every tag.

**D66. `music_only` is off by default; setup asks, like lowering audio (the product owner,
2026-12-10).** *Decision:* setup asks once in a terminal ("Play tags only while music is playing?
[y/N]"), `--music-only` / `--no-music-only` skip the question, and `developer-tags music-only on` /
`off` change it later. It applies only to pushes: a plain `developer-tags play` always plays, as
when muted. *The price:* a second question at setup.

**D67. The first PyPI release is 0.1.0 (the main session's choice, 2026-12-10).** The product owner
asked to publish to PyPI. *Decision:* version 0.1.0, author "Kaan" (no email), MIT, the sdist
limited to `src`, `tests`, README, LICENSE and pyproject (the working folder holds untracked notes
and audio), tagged `v0.1.0` on GitHub. The upload uses the product owner's own PyPI token, typed
by them at twine's prompt. *The price:* a version number on PyPI can never be reused, even after
deleting it.

**D68. Publishing a GitHub release publishes to PyPI (the product owner, 2026-12-10).** The ask:
"when i create a release in github it automatically publishes"; read as publishing to PyPI.
*Decision:* `.github/workflows/publish.yml` runs on a published release: it checks that the tag is
`v<version from pyproject.toml>`, runs the gate on Ubuntu, builds with uv and uploads with PyPI's
trusted publishing (OIDC, GitHub environment `pypi`), so no token is stored anywhere. The product
owner adds the trusted publisher once on pypi.org. *The price:* the gate runs on Linux only there;
the Windows player test runs only locally.

**D69. ElevenLabs is a second engine; setup asks which (the product owner, 2026-12-10).**
*Decision:* `engine = "qwen"` (default) or `"elevenlabs"` in config.toml; setup asks in a
terminal, `--engine` skips the question. ElevenLabs renders through its HTTP API with the
standard library (no SDK) and asks for WAV directly. Clips are named per engine, so switching
re-renders and Qwen clip names don't change. The README says ElevenLabs sends the tag lines, with
the name, to ElevenLabs and uses the account's credits. *The price:* "nothing leaves your machine"
holds only for the Qwen engine.

**D70. The ElevenLabs API key comes only from `ELEVENLABS_API_KEY` (the main session's
recommendation, taken by the product owner, 2026-12-10).** *Decision:* read at render time and
at setup (to list voices), never written anywhere. Pushes play cached clips and never need it.
*The price:* the developer sets the variable before `setup` or `render`.

**D71. Qwen becomes an install extra (the product owner, 2026-12-10).** *Decision:*
`pipx install developer-tags` installs the light core (ElevenLabs, playing, the hook);
`pipx install "developer-tags[qwen]"` adds PyTorch, qwen-tts and soundfile for the local voice.
Choosing qwen without the extra stops with the install line. *The price:* the documented install
for the local voice changes from 0.1.0; a 0.1.0 install upgraded in place keeps its packages.

**D72. ElevenLabs uses an emotion-tag model, the voice picked at setup (the main session's
recommendation, taken by the product owner, 2026-12-10).** The product owner chose "Model v3";
ElevenLabs' prompting guide now calls v4 "a net upgrade over Eleven v3" with the same audio tags.
*Decision:* `elevenlabs_model = "eleven_v4"` by default (config.toml can set `eleven_v3`); each
tag's style goes in front of its line as a bracketed audio tag (the default style becomes
`[excited] [shouting]`); setup lists the account's voices and stores the chosen `elevenlabs_voice`
ID. *The price:* v4 instead of the v3 the product owner picked, on ElevenLabs' advice; a style
written for Qwen may read oddly as a tag.

**D73. A volume for the tags, asked at setup, applied at play time (the product owner, 2026-12-10;
play time was the main session's recommendation).** *Decision:* `volume` in config.toml, 0.01 to
1, default 1; setup asks it in percent (`--volume` skips the question) and `developer-tags volume
[PERCENT]` shows or sets it. The player plays at that volume: `afplay -v` on macOS, `paplay
--volume` / `pw-play --volume` on Linux, and on Windows the detached helper sets the PowerShell
player's own volume once it plays, every time (Windows remembers it). A change needs no render.
*The price:* on Windows every tag goes through the detached Python helper; `aplay` (Linux without
a sound server) ignores the volume.

**D74. Clips are normalized to -1 dB peak (the product owner, 2026-12-10; the main session's
recommendation).** The product owner wanted a tag louder than the system volume allows at
`volume = 1`; the clips on their PC peaked 1.7 to 5.6 dB below the maximum and differed by 5 dB.
*Decision:* `setup` and `render` scale every clip in place so its peak is -1 dBFS, with the
standard library (no numpy in the light install), clips from before included; the name doesn't
change, so nothing re-renders and ElevenLabs credits aren't spent again. Raising the system
volume during a tag was rejected: a killed player could leave it raised. *The price:* still capped
at the system volume; peak normalization evens the maximum, not perceived loudness.

**D75. Forty default tags, written in the shape of real producer tags (the product owner,
2026-12-17).** The ask: "lot more tags", good ones, "not sounding like slop", using real producer
tags for ideas. *Decision:* the default tag list grows from ten to 40 (SPEC §6). The lines borrow
the shapes of real tags (the name drop of "Southside on the track", the call of "Yo Pi'erre, you
wanna come out here?", the "made another one" of Jetsonmade, the crowd line of DJ Khaled) and put
pushing code in them; none copies a real tag's words, so D19's "all original lines" holds. The
five strongest of the ten stay; five flat ones go ("Pushed by {name}!", "It's {name} in the
repo!", "Another commit from {name}!", "Fresh from {name}!", "{name} on the branch!"). Only new
settings files get the list: an existing tag list is the developer's and is not touched.
*The price:* a first `setup` renders four times as many clips: about 4 minutes after the model
load on a CPU, and four times the ElevenLabs credits; `pytest -m model` takes as long.

**D76. "{name} on the commit, yeah!" leaves the default tags (the product owner, 2026-12-17).**
At the listening check of 0.4.0 the line came out badly twice in a row with Qwen's `vivian`: sung
the first time, with a strong accent the second. *Decision:* drop it; the default tag list has 39
lines (SPEC §6). It added little next to "{name} on the keys!" and "{name} on the stack!".
"Who pushed that? {name} pushed that!" also came out badly once and stays: its second take sounded
fine. Existing settings keep the line until their owner removes it (D75).

D77-D79 come from a full code review (2026-12-22). The product owner's answer to its findings was
"verify and then fix them all"; how each is fixed was the main session's recommendation.

**D77. The hooks folder passes every other hook through to the repo's own (the main session's
recommendation, 2026-12-22).** Found: with D13's folder holding only `pre-push`, a repo's
`pre-commit`, `commit-msg` and every other hook silently stopped running after `setup`.
*Decision:* `setup` writes a pass-through script for each hook; `render` updates an installed
folder. Left out: `reference-transaction` and `post-index-change` (git runs them several times per
commit; about 250 ms more per commit on Windows) and `push-to-checkout` (its mere presence turns off
git's own checkout update). `setup` also refuses when the other hooks folder is set in an included
file or in the system's git config (extends D22). Rejected: git's hooks in the config
(`hook.<name>.command`), which would leave the repo's folder alone and also work with husky, but
needs a very recent git and plays the tag before the repo's own hook has passed (D36).
*The price:* about 120 ms per commit on Windows (51 ms to 173 ms); those three hooks don't run;
`pre-commit install` and `git lfs install` need a workaround (README).

**D78. GitHub runs the gate on every push and pull request, on three OSes (the main session's
recommendation, 2026-12-22).** Supersedes D26's "no CI for now": the repo is public, and until now
Windows and macOS code was only tested on the product owner's machines. *Decision:*
`.github/workflows/ci.yml` on Windows, Linux and macOS with Python 3.12 and 3.14; both workflows pin
their actions to commits. *The price:* the hook-overhead and real-player tests still run only
locally; pinned actions have to be updated by hand.

**D79. The other engine's clips are kept (the main session's recommendation, 2026-12-22).** Amends
D39: `render` deleted every clip the current engine doesn't use, so trying Qwen and going back to
ElevenLabs paid for every tag twice. *Decision:* a clip goes only when it matches no tag with either
engine. *The price:* up to twice the clips on disk (a few MB).
