# developer tags

Every `git push` that sends something plays a short, hyped spoken tag with your name, the way
rap producers open a track: *"Kaan on the stack!"*, *"Kaan made another one!"*.

The voice is rendered once, on your machine, by a local text-to-speech model
([Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) 1.7B), and saved as short clips. A push only
plays a clip, so it stays fast. Nothing leaves your machine except the one-time model download.

> Not released yet: this README describes the first release (M2 in [SPEC.md](SPEC.md)).

## Install

You need Python 3.12 or newer, git, and about 6 GB of disk (PyTorch plus the 4.3 GB model).
Windows, Linux, and macOS on Apple Silicon; Intel Macs aren't supported (PyTorch has no recent
build for them).

```sh
pipx install developer-tags        # or: uv tool install developer-tags
developer-tags setup
```

**Linux without an NVIDIA GPU:** PyTorch from PyPI on Linux comes with CUDA libraries (about 3 GB
of downloads). Use the CPU build instead (about 210 MB):

```sh
pipx install developer-tags --pip-args="--extra-index-url https://download.pytorch.org/whl/cpu"
```

`setup` asks your name (it suggests your git `user.name`), installs a global git pre-push hook
and renders the tags. On a laptop CPU that takes a couple of minutes the first time.

Setup also asks two things, both off unless you say yes:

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
| `developer-tags duck on` / `off` | lower other audio while a tag plays, or not |
| `developer-tags music-only on` / `off` | play tags only while music is playing, or always |
| `developer-tags render` | render new clips after you edit your tags |
| `developer-tags setup` | run again to change your name |
| `developer-tags uninstall` | remove the hook, settings and clips (the model stays; it prints where) |

## Your tags

Edit `config.toml` (Windows: `%LOCALAPPDATA%\developer-tags\`, macOS: `~/Library/Application
Support/developer-tags/`, Linux: `~/.config/developer-tags/`), then run `developer-tags render`.

```toml
version = 1
name = "Kaan"
voice = "vivian"
style = "Shouting with excitement, hype, like a rap producer tag."
muted = false

[[tags]]
text = "{name} on the stack!"

[[tags]]
text = "{name} made another one!"
style = "Proud and smug, slow, deep, like a movie trailer narrator."
```

`style` tells the model how to say a line, in plain words. Voices: `vivian`, `serena`, `ono_anna`,
`sohee`, `ryan`, `aiden`, `eric`, `dylan`, `uncle_fu`.

## How it works, and its limits

- `setup` points git's global `core.hooksPath` at developer tags' own hooks folder. Its pre-push
  hook first runs your repo's own `.git/hooks/pre-push`, and plays a tag only if that passes.
- **Repos that set their own hooks folder** (husky and similar) override the global one, so pushes
  from them stay silent.
- **If you already use a global hooks folder**, `setup` changes nothing and prints the one line to
  add to your own pre-push hook.
- The tag plays when the push starts, so a push the remote rejects still plays one.
- The model sometimes runs on and renders a long clip. Delete that clip from the cache folder and
  run `developer-tags render`.

## License

MIT. The Qwen3-TTS model is Apache-2.0.
