# Test plan

Every test developer tags needs, when it runs, and where. SPEC.md says *how* things are verified;
this file says *which tests at which step*. Add a row whenever a feature lands, in the same commit.

## Where tests run

| Venue | What it is | Use it for | It can't do |
|---|---|---|---|
| **LOCAL** | the product owner's Windows PC (16 threads, no GPU), Git for Windows 2.55, Python 3.12 | everything one machine can prove: the hook against throwaway repos and a throwaway git config, play with a fake player, settings, clip names, model renders | Linux or macOS players and shells; hearing |
| **LAB** | The VirtualBox VM `devtags-linux` (Ubuntu 24.04, SSH on 127.0.0.1:2290, D54); the macOS 15 VMware VM (`C:\macos-vm\vm\macOS 15\macOS 15.vmx`, Intel: no model, D55), restored to `tools-ready` before and after use (D52) | Linux and macOS: the hook under their `sh`, their players, install with pipx, render speed without a GPU | a real Mac; GPU rendering |
| **HW** | the product owner's ears, at the keyboard of a venue above | that a clip actually plays and sounds right | automation; keep it to a checklist (hands-on-checks skill) |

There is no CLOUD venue (D29). Rules of thumb: anything about which hook runs, exit codes, timing or
files runs **LOCAL** with a fake player; anything about a platform's shell or player runs **LAB**
on that platform; anything about sound runs **HW**. Everything else runs **LOCAL** first; the others
only confirm.

## When tests run

| Cadence | Who starts it | What runs | Venue | Time / cost |
|---|---|---|---|---|
| **Before every push** | the repo's pre-push hook (track A adds it in M0) | `python scripts/gate.py`: ruff format check, ruff lint, pytest without the model | LOCAL | under a minute |
| **When the hook, play or install changes** | the session that changed it | the hook and play tests on the other platforms | LAB (from M1) | minutes |
| **Before a milestone closes** | the main session, with the product owner for HW | `pytest -m model`; the listening checklist on each OS the milestone covers | LOCAL, LAB, HW | ~2 min model load and render per venue, plus listening |

GitHub runs the gate on Windows, Linux and macOS for every push to master and every pull request
(D78). There is no daily or weekly run. Record each run other
than the push gate in [test-results.md](test-results.md).

## Tests per milestone

Venue in bold is where the test *must* pass; others are optional confirmations.

### M0: a tag on push, on Windows

| Test | Proves | Venue |
|---|---|---|
| `test_hook_silent_on_empty_push`: pre-push input empty → no play started | SPEC §3, D5, D37 | **LOCAL** |
| `test_hook_chains_repo_hook`: the repo's own pre-push runs with the same arguments and input; its non-zero exit code is the hook's exit code | SPEC §3, D13, D37 | **LOCAL** |
| `test_hook_plays_only_after_repo_hook_passes`: repo hook exits 1 → no play; exits 0 or absent → play | SPEC §3, D36 | **LOCAL** |
| `test_hook_uses_common_dir_in_worktree`: a push from a worktree chains to the main repo's hook | SPEC §3, D37 | **LOCAL** |
| `test_hook_overhead`: a push with the hook installed takes under 300 ms longer than without (median of 10) | SPEC §2, D8 | **LOCAL** |
| `test_hook_survives_play_failure`: `developer-tags` missing or crashing → push succeeds, error in the log | SPEC §9, D8, D25 | **LOCAL** |
| `test_play_dry_run_no_repeat`: 50 dry runs over the default tag list never pick the same clip twice in a row | SPEC §5, D19, D21 | **LOCAL** |
| `test_play_silent_without_clips`: no clips → `play --from-hook` exits 0, plays nothing | SPEC §2, D8 | **LOCAL** |
| `test_clip_name_inputs`: changing tag text, name, style, voice or model revision changes the clip name; nothing else does | SPEC §4, D39 | **LOCAL** |
| `test_settings_defaults`: a fresh setup writes `version = 1`, the name, `vivian`, the default style and the 39 default tags | SPEC §6, D19, D30, D38 | **LOCAL** |
| `test_setup_uninstall_roundtrip`: with a throwaway `GIT_CONFIG_GLOBAL`, setup then uninstall leaves git config and folders byte-identical; the model cache is untouched | SPEC §7, D23, D32 | **LOCAL** |
| `test_setup_rerun`: a second setup changes the name, renders only missing clips, leaves one hook | SPEC §7, D39 | **LOCAL** |
| `test_hook_survives_missing_interpreter`: the hook's Python is gone → the push still succeeds | SPEC §3, D8, D41 | **LOCAL** |
| `test_hook_prints_stale_line`: stale marker present → the push output says to run render | SPEC §4, D31, D37 | **LOCAL** |
| `test_install_refuses_other_hooks_folder` and `test_setup_refuses_other_hooks_folder`: another global hooks folder → nothing changes, the line to add is printed | SPEC §3, D22 | **LOCAL** |
| `test_setup_prefills_git_name`: an empty answer takes git's user.name | SPEC §6, D4 | **LOCAL** |
| `test_play_from_hook_muted`, `test_off_on`: muted → the hook plays nothing; plain `play` still does | SPEC §5, D21 | **LOCAL** |
| `test_stale_clips_still_play_and_mark`: after a name change the old clips play and the stale marker is written | SPEC §4, D31 | **LOCAL** |
| `test_settings_reads_version_1_file`, `test_settings_rejects_unknown_version` | SPEC §6, D30 | **LOCAL** |
| `test_play_without_setup_fails_cleanly`: `play` explains; `play --from-hook` exits 0 | SPEC §5, D8 | **LOCAL** |
| `test_render_default_tags` (`-m model`): setup renders all 39 default tags to playable WAVs | SPEC §4, D18, D34 | **LOCAL** |
| `test_real_player_outlives_the_push` (Windows): a real push with the real player on 4 s silent clips; the player is still running 2 s in | SPEC §5, D8, D37 | **LOCAL** |
| `test_end_to_end_push_plays_rendered_clip` (`-m model`): setup renders with the model, a real push starts the player on a rendered clip, uninstall cleans up | SPEC §2-§5, D6 | **LOCAL** |
| `test_lowers_while_playing_and_restores`, `test_restores_when_the_player_fails`: other audio is lowered while the player runs and restored after, even when the player fails | SPEC §5, D61, D62 | **LOCAL** |
| `test_overlapping_tags_keep_the_first_volumes`, `test_leftover_from_a_killed_player_is_restored`, `test_duck_off_restores_a_leftover` | SPEC §5, D62 | **LOCAL** |
| `test_push_with_duck_on_lowers_and_restores`: a real push with `duck = true` runs the detached helper, which lowers, plays and restores (recording seam) | SPEC §5, D61 | **LOCAL** |
| `test_windows_never_lowers_the_player_and_raises_it`, `test_linux_backend_lowers_and_restores_streams` (skips the players' own streams) | SPEC §5 | **LOCAL** |
| `test_quiet_hides_prints_and_a_childs_stderr`: what's printed while `qwen_tts` imports, a child's stderr included, stays out of the terminal | SPEC §4 | **LOCAL** |
| `tests/test_normalize.py`: quiet and loud clips end at -1 dB, a second run changes nothing, silence and 8-bit WAVs are left alone, `render` normalizes old clips without re-rendering and logs broken ones | SPEC §4, D74 | **LOCAL** |
| `tests/test_volume.py`: the command and its range, setup's flag and question, the file's range, `afplay -v`, Windows always passing `--volume`, the helper setting it; `test_linux_player_tries_each_found_player` (`--volume`) | SPEC §5-§7, D73 | **LOCAL** |
| The tag volume for real, when the players or `duck.py` change: a tag at 50% then one at 100%, the player's session volume sampled with pycaw (Windows); `afplay -v` heard on a Mac; `paplay --volume` read with `pactl` (Linux) | SPEC §5, D73 | **LOCAL** (Windows), **HW** (Mac), **LAB** (Linux) |
| `test_setup_duck_flag_and_no_question_without_a_terminal`, `test_duck_on_off`, `test_settings_without_duck_keys_default_off` | SPEC §6, §7, D63 | **LOCAL** |
| `test_linux_backend_lowers_and_restores_streams`: `pactl` calls with a fake `pactl` | SPEC §5, D61 | **LOCAL** |
| Lowering for real, when `duck.py` changes: a silent "other" stream at 100% → 30% during a silent tag → 100% after (Windows: Spotify or another app that isn't PowerShell, sampled with pycaw during the tag; the tag's `powershell.exe` session must reach 100% even if it starts lower; Linux: PulseAudio null sink, the other stream under its own app name) | SPEC §5, D61 | **LOCAL**, **LAB** (Linux) |
| `test_push_plays_while_music_plays`, `test_push_is_silent_without_music`, `test_music_only_with_lowering`, `test_plain_play_ignores_music_only` | SPEC §5, D64, D66 | **LOCAL** |
| `test_failed_check_counts_as_silent_and_is_logged`, `test_linux_asks_every_mpris_player`, `test_music_only_on_off_and_setup_flag` | SPEC §5, §7, D64-D66 | **LOCAL** |
| The music check for real, when `media.py` changes: a silent media player playing → true, paused → false, none → false (Windows: a WinRT `MediaPlayer`; Linux: mpv with mpv-mpris on a D-Bus session) | SPEC §5, D64 | **LOCAL**, **LAB** (Linux) |
| `test_render_with_elevenlabs`, `test_voices_reads_every_page`, `test_no_key_stops_before_anything_changes` (fake API) | SPEC §4, D69, D70, D72 | **LOCAL** |
| `test_qwen_clip_names_are_unchanged`, `test_elevenlabs_clip_names_follow_engine_voice_and_model`, `test_audio_tag` | SPEC §4, D69, D72 | **LOCAL** |
| `test_setup_with_elevenlabs_flags`, `test_setup_elevenlabs_without_voice_saves_nothing`, `test_qwen_without_the_extra_names_the_install_line`, `test_unknown_engine_is_refused` | SPEC §6-§8, D69, D71 | **LOCAL** |
| The light install: `pip install -e ".[dev]"` without PyTorch, then the gate (what the release workflow runs) | SPEC §8, D68, D71 | **LAB** (Linux), and the workflow itself on each release |
| ElevenLabs for real, when `elevenlabs.py` changes: setup with the product owner's key lists the account's voices, renders the default tags, a push plays one | SPEC §4, D69-D72 | **HW** (the product owner's key and ears) |
| `test_the_repos_other_hooks_still_run` (also from a worktree), `test_a_repos_failing_pre_commit_stops_the_commit`, `test_a_push_to_a_local_remote_runs_its_hooks`, `test_another_tools_hook_in_our_folder_is_left_alone`, `test_render_refreshes_an_older_versions_hook` | SPEC §3, D77 | **LOCAL** |
| `test_install_refuses_a_hooks_folder_set_elsewhere` (included file, system config), `test_a_repos_own_hooks_folder_does_not_stop_install`, `test_a_config_folder_outside_ascii` | SPEC §3, D22, D77 | **LOCAL** |
| `test_a_push_runs_no_code_from_the_repo`, `test_the_player_is_not_looked_up_in_the_repo`, `test_the_player_does_not_run_in_the_repo` | SPEC §9, D25 | **LOCAL** |
| `test_setup_keeps_a_file_it_cannot_read`, `test_settings_refuses_a_wrong_value`, `test_settings_file_encodings`, `test_changing_a_setting_keeps_the_comments` | SPEC §6, D30 | **LOCAL** |
| `test_setup_without_a_terminal_asks_nothing`, `test_setup_without_a_terminal_or_name`, `test_git_name_outside_ascii`, `test_a_name_the_terminal_cannot_print` | SPEC §7 | **LOCAL** |
| `test_failing_halfway_through_lowering_still_restores`, `test_one_app_failing_stops_neither_lowering_nor_restoring`, `test_a_tag_killed_moments_ago_does_not_keep_audio_low`, `test_windows_lowers_every_session_of_a_process`, `test_uninstall_goes_on_when_restoring_fails` | SPEC §5, D62 | **LOCAL** |
| `test_a_failing_player_is_logged`, `test_one_broken_player_does_not_hide_the_others` | SPEC §5, §9 | **LOCAL** |
| `test_telemetry_is_off_before_the_engine_is_imported`, `test_render_clears_what_an_interrupted_one_left`, `test_switching_engine_keeps_the_paid_clips`, `test_a_lost_connection_is_a_clear_error`, `test_a_streamed_wav_gets_its_real_length` | SPEC §4, §9, D24, D79 | **LOCAL** |
| Hook tools for real, when the pass-through changes: `pre-commit install` and `git lfs install` with the README's workaround, then a commit runs the check | SPEC §3, D77 | **LOCAL** |
| Lowering on macOS: Music running → its volume drops during a tag and comes back | SPEC §5, D61 | **HW** (a Mac with a GUI; not possible over SSH, docs/lessons.md) |
| Listening: push in a test repo → a tag plays within a second, in vivian, with the name right | SPEC §1, D6, D38 | **HW** (on LOCAL) |
