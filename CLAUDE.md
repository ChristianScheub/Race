# Rules for all sessions in this repo

First read `docs/KONZEPT.md`, `docs/ARCHITEKTUR.md` and your package in `docs/ARBEITSPAKETE.md`.
For tracks generated from real roads, read `docs/TRACKS_FROM_DATA.md` instead of a package.

## Mandatory

- **Never wait for the owner.** Do not ask questions (no `AskUserQuestion` either); decide yourself and record the decision. If something is blocked, take another route and tell the coordination session.
- Nothing that costs money. Allowed are models, textures, HDRIs and sounds under **CC0 or CC-BY**; record source, author and licence in `docs/ASSET_QUELLEN.md`, and CC-BY also on the credits screen. No rips from games, no third-party add-ons.
- The goal is maximum photorealism, see `docs/KONZEPT.md`. A low-poly look is rejected.
- No real car brands, logos, or replicas of real vehicles or race tracks. Exception requested by the owner: public roads generated from open geodata, with the sources and licences listed in `docs/TRACKS_FROM_DATA.md`.
- The repo is public: no keys, tokens or personal data.
- Work only in the directories of your package. Do not change interfaces without agreement.
- No Git LFS. Keep binaries small (budgets in `ARCHITEKTUR.md`).
- **Write everything in the repo in English**: code, comments, commits, pull requests and documents. Older German documents may stay until they are reworked. In-game texts follow the game's own languages.

## Tools

- Godot 4.8: `https://github.com/godotengine/godot-builds/releases/download/4.8-stable/`
- Blender: `pip install bpy` (Python 3.13) or `apt-get install blender`
- Tests: `godot --headless --path . --script res://tests/run_tests.gd`

## UX approval (required for all UI and Blender assets)

1. Put preview images or screenshots into your own branch under `docs/previews/<area>/` and push.
2. Send branch and file paths to the UX session with `send_message`.
3. Improve until it answers `UX-Freigabe: JA`. The verdict is also posted as a comment on the pull request.
4. A package is finished only with that approval. The coordination session may merge intermediate states with open UX points so that a playable app exists early; the points stay open.

## Workflow

- Own branch `claude/<topic>`, pull request against `main`. Do not merge yourself: the coordination session squash-merges.
- Commit large binaries only in their final state, not every intermediate version.
- Before the pull request, check it yourself: tests run, screenshots or previews looked at.
- State honestly in the pull request what has not been checked.
