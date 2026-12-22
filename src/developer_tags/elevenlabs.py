"""The ElevenLabs engine (SPEC §4, D69-D72): its HTTP API through the standard library.

The API key comes only from ELEVENLABS_API_KEY and is never written anywhere (D70).
"""

from __future__ import annotations

import http.client
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from importlib.metadata import version
from pathlib import Path

from .clips import Clip
from .config import Settings
from .render import RenderError

API = "https://api.elevenlabs.io"
TIMEOUT = 60


class ElevenLabsError(RenderError):
    """No key, or ElevenLabs refused the request."""


def api_key() -> str:
    key = os.environ.get("ELEVENLABS_API_KEY", "").strip()
    if not key:
        raise ElevenLabsError(
            "the ElevenLabs engine needs your API key in the ELEVENLABS_API_KEY environment "
            "variable (developer tags never stores it)"
        )
    return key


def _request(path: str, key: str, body: dict | None = None) -> bytes:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method="POST" if body else "GET")
    req.add_header("xi-api-key", key)
    req.add_header("User-Agent", f"developer-tags/{version('developer-tags')}")
    if body is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        raise ElevenLabsError(f"ElevenLabs answered {e.code}: {detail}") from e
    except (OSError, http.client.HTTPException) as e:  # URLError, a timeout, a dropped connection
        raise ElevenLabsError(f"can't reach ElevenLabs: {getattr(e, 'reason', e)}") from e


def voices(key: str) -> list[tuple[str, str]]:
    """The account's voices as (voice ID, name)."""
    found, token = [], None
    while True:
        query = {"page_size": 100}
        if token:
            query["next_page_token"] = token
        page = json.loads(_request("/v2/voices?" + urllib.parse.urlencode(query), key))
        found += [(v["voice_id"], v.get("name", v["voice_id"])) for v in page["voices"]]
        token = page.get("next_page_token")
        if not page.get("has_more") or not token:
            return found


def check_model(key: str, model: str) -> None:
    """Stop early when the account can't use the model for speech (D72)."""
    usable = [
        m["model_id"]
        for m in json.loads(_request("/v1/models", key))
        if m.get("can_do_text_to_speech", True)
    ]
    if model not in usable:
        raise ElevenLabsError(
            f"ElevenLabs model {model!r} isn't available to your account; set elevenlabs_model in "
            f"config.toml to one of: {', '.join(usable)}"
        )


def writer(settings: Settings) -> Callable[[Clip, Path], None]:
    """Renders one clip per call into a WAV file."""
    key = api_key()

    def write(clip: Clip, path: Path) -> None:
        body = {"text": f"{clip.style} {clip.text}", "model_id": settings.elevenlabs_model}
        path.write_bytes(
            _request(f"/v1/text-to-speech/{clip.voice}?output_format=wav_24000", key, body)
        )

    return write
