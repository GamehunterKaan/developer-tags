# developer tags

Every `git push` that sends something plays a short, hyped spoken tag with your name, the way
rap producers open a track: *"Kaan on the stack!"*, *"Kaan made another one!"*.

The voice is rendered once and saved as short clips, so a push only plays a clip and stays fast.
Two engines render it:

- **Qwen3-TTS** ([1.7B](https://github.com/QwenLM/Qwen3-TTS)), locally and free. Nothing leaves
  your machine except the one-time model download.
- **ElevenLabs**, in its cloud, with your own API key. The tag lines, with your name, go to
  ElevenLabs once per render, and rendering uses your account's credits.

## Install

You need Python 3.12 or newer and git, on Windows, Linux or macOS.

**With the local voice (Qwen3-TTS):** about 6 GB of disk (PyTorch plus the 4.3 GB model); on a Mac,
Apple Silicon only (PyTorch has no recent build for Intel Macs).

```sh
pipx install "developer-tags[qwen]"        # or: uv tool install "developer-tags[qwen]"
developer-tags setup
```

On Linux without an NVIDIA GPU, PyTorch from PyPI brings about 3 GB of CUDA libraries; use the CPU
build instead (about 210 MB):

```sh
pipx install "developer-tags[qwen]" --pip-args="--extra-index-url https://download.pytorch.org/whl/cpu"
```

**With ElevenLabs:** a small install, and your [API key](https://elevenlabs.io/app/settings/api-keys)
in the `ELEVENLABS_API_KEY` environment variable when you run `setup` or `render` (developer tags
never stores it; pushes don't need it).

```sh
pipx install developer-tags
developer-tags setup        # choose elevenlabs, then one of your account's voices
```

`setup` asks your name (it suggests your git `user.name`) and the engine, installs a global git
pre-push hook and renders the tags. With the local voice on a CPU, the first time downloads the
4.3 GB model and then takes about 5 minutes.

Setup also asks the tags' volume (100% unless you say otherwise; `developer-tags volume 70` changes
it) and two things that are off unless you say yes:

- Lower other audio (music, videos) while a tag plays? `developer-tags duck on` / `off` change it.
- Play tags only while music is playing (Spotify, a YouTube tab, any player in your OS's media
  controls)? `developer-tags music-only on` / `off` change it. When developer tags can't tell,
  it stays silent.

On macOS both only see the Music and Spotify apps, and the first time macOS asks to let your
terminal control them.

If the voice says your name wrong, spell it the way it sounds: `developer-tags setup --name Kaahn`
re-renders the tags (the name is only ever spoken).

## Use

Push as usual. Other commands:

| Command | What it does |
|---|---|
| `developer-tags play` | play a random tag now (`--dry-run` prints which one) |
| `developer-tags off` / `on` | mute / unmute pushes |
| `developer-tags volume 70` | play tags at 70% (no number: show it) |
| `developer-tags duck on` / `off` | lower other audio while a tag plays, or not |
| `developer-tags music-only on` / `off` | play tags only while music is playing, or always |
| `developer-tags render` | render new clips after you edit your tags |
| `developer-tags setup` | run again to change your name |
| `developer-tags uninstall` | remove the hook, settings and clips (the model stays; it prints where) |

## Your tags

Edit `config.toml` (Windows: `%LOCALAPPDATA%\developer-tags\`, macOS: `~/Library/Application
Support/developer-tags/`, Linux: `~/.config/developer-tags/`), then run `developer-tags render`. Setup
writes it like this (the comments are added here):

```toml
version = 1
name = "Kaan"
engine = "qwen"                   # or "elevenlabs"
voice = "vivian"                  # the local voice's speaker
elevenlabs_voice = ""             # set by setup when you choose elevenlabs
elevenlabs_model = "eleven_v4"
style = "Shouting with excitement, hype, like a rap producer tag."
muted = false                     # developer-tags off / on
duck = false                      # lower other audio while a tag plays
duck_level = 0.3                  # to 30% of its volume
volume = 1.0                      # the tags' own volume (developer-tags volume 70)
music_only = false                # play only while music is playing

[[tags]]
text = "{name} on the stack!"

[[tags]]
text = "{name} made another one!"
style = "Proud and smug, slow, deep, like a movie trailer narrator."

# ... the rest of the 39 default tags
```

Changing `volume`, `muted`, `duck`, `duck_level` or `music_only` needs no render. The commands that change them keep
your own comments in the file.

`style` tells the model how to say a line, in plain words. Voices: `vivian`, `serena`, `ono_anna`,
`sohee`, `ryan`, `aiden`, `eric`, `dylan`, `uncle_fu`.

## How it works, and its limits

- `setup` points git's global `core.hooksPath` at developer tags' own hooks folder. Its pre-push
  hook first runs your repo's own `.git/hooks/pre-push`, and plays a tag only if that passes. The
  folder also holds small scripts that run your repos' other hooks (`pre-commit`, `commit-msg` and
  so on), because git would otherwise skip them.
- **Three rare hooks don't run while developer tags is installed:** `reference-transaction` and
  `post-index-change` (git runs them several times per commit, which would slow every commit) and
  `push-to-checkout`.
- **`pre-commit install` and `git lfs install` refuse to add hooks** while a global hooks folder is
  set. Run them once without it, and the hooks they add will run:
  `GIT_CONFIG_GLOBAL=/dev/null pre-commit install` (PowerShell:
  `$env:GIT_CONFIG_GLOBAL = "/dev/null"` in a new window, then `pre-commit install`).
- **After upgrading**, run `developer-tags render`: it also updates the installed hook.
- **Repos that set their own hooks folder** (husky and similar) override the global one, so pushes
  from them stay silent.
- **If you already use a global hooks folder**, `setup` changes nothing and prints the one line to
  add to your own pre-push hook.
- The tag plays when the push starts, so a push the remote rejects still plays one.
- **Run `setup` from a normal terminal, not from inside the Claude desktop app** (or another app
  installed from the Microsoft Store). Those apps keep a private copy of `%LOCALAPPDATA%`, so setup
  run from one of their sessions writes the hook there. Pushes from that app then use that copy
  instead of your real setup. Pushes from Claude sessions still play a tag when setup was run
  outside.


## License

MIT. The Qwen3-TTS model is Apache-2.0.
