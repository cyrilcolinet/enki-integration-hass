# Release, trunk + release-please

## Flow

```
feat/fix/* ──PR──► main ──► CI (ruff, pytest, HACS, Hassfest)
                    │
                    └──► release-please (PR "chore: release X.Y.Z")
                              │
                         merge ──► tag vX.Y.Z + GitHub Release + enki.zip
```

| Step | Trigger | Result |
|------|---------|--------|
| Integration | Merge PR → `main` | CI green |
| Version | Merge release-please PR | Tag + GitHub Release + `CHANGELOG.md` + `manifest.json` bump |
| HACS asset | Same workflow (`publish-release` job) | `enki.zip` uploaded; thanks + install note appended via `append_body` |

Uses the default `GITHUB_TOKEN` only: no CI App secrets. release-please creates the GitHub Release; `softprops/action-gh-release` uploads the zip and appends the footer in one step.

The footer opens with a **Thanks** section naming first-time contributors. release-please builds the changelog from commit messages, which say nothing about who sent them, so the names come from GitHub's own `generateReleaseNotes`, which works them out from pull request authors. Someone who helped through an issue, a capture, a device profile, a log, will not appear there, and is worth thanking by hand.

## Workflows

| Workflow | Role |
|----------|------|
| **CI** | Lint, tests, HACS validation, Hassfest on PR and push `main` |
| **Release please** | Release PR, tag, GitHub Release, `enki.zip`, install note |

## Conventional Commits

PR titles / commits (English, imperative):

```
feat(light): add GDANSK BLE fallback
fix(telemetry): silence SDK admin capability gaps
```

release-please fills `CHANGELOG.md` and the GitHub Release body (Features / Bug Fixes sections).

Squash merges should keep a conventional PR title so the squash commit is parseable.

## release-please config

Files: `release-please-config.json`, `.release-please-manifest.json`.

| Option | Role |
|--------|------|
| `bootstrap-sha` | Start point for the changelog: only commits **after** this SHA are included |
| `exclude-paths` | Commits touching only `.github/`, `docs/`, `scripts/`, or `tests/` do not bump the version |
| `extra-files` | Bumps `custom_components/enki/manifest.json` → `version` |
| `label` / `release-label` | `pending release` → `released` after merge |

One-off version override: empty commit on `main` with `Release-As: 1.7.0` in the message (release-please honours the requested version).

After changing `bootstrap-sha`, close the open release PR and let release-please open a fresh one on the next `feat`/`fix`.

## Beta / pre-release (HACS)

Exploratory work ships as a **pre-release tagged from its PR branch**, so testers can install it
from HACS while `main` and the stable channel stay untouched. release-please is not involved: it runs
only on push to `main`, reads the version from `.release-please-manifest.json`, and ignores tags, so
a tag cut off a feature branch never triggers a stable release.

Mechanic:

1. On the feature branch, set `manifest.json` `version` to a beta string — PEP 440 `b` form, e.g.
   `1.43.0b1` (hassfest accepts it; AwesomeVersion orders it `1.42.0 < 1.43.0b1 < 1.43.0`). Keep the
   `beta` label on the PR. **Leave the PR open**: merging to `main` lets release-please cut a stable.
2. **Leave `.release-please-manifest.json` at the last stable** (`1.42.0`). That value, not the tag,
   is what the next stable calculation uses.
3. The maintainer cuts the pre-release in one gesture (tag = manifest version, no `v` prefix, so it
   sorts apart from the `vX.Y.Z` stable tags and stays clear of release-please's `v*` pattern):

   ```bash
   gh release create 1.43.0b1 --prerelease --target feat/mqtt-cloud-push \
     --title "1.43.0b1" \
     --notes "Beta of the MQTT cloud-push channel (#418): real-time node state over the Enki broker, polling kept as fallback. Install via HACS after enabling \"Show beta versions\" on the Enki repo, then restart Home Assistant. Feedback on #418."
   ```

   No `enki.zip` is needed: with no `zip_release`/`filename` in `hacs.json`, HACS installs an
   integration from the tag's **source zipball** (`…/archive/<tag>.zip`), extracting
   `custom_components/enki`. Do **not** add `zip_release`/`filename` — that would make a missing asset
   a hard failure.

4. Testers install it in HACS only after enabling **Show beta versions** on the Enki repo (repo
   3-dot menu); both the GitHub pre-release flag and that toggle are required, or HACS offers stable.
5. **Graduation to stable:** merge the PR to `main` as a normal `feat:`. release-please then opens its
   release PR, bumps to `1.43.0`, and overwrites `manifest.json` `version` (`b1` → `1.43.0`) — the
   normal stable flow above takes over.

## Manual zip re-upload

If `enki.zip` is missing from a release:

```bash
git checkout vX.Y.Z
cd custom_components/enki && zip -r enki.zip .
gh release upload vX.Y.Z enki.zip --clobber
```

## HACS

After the GitHub Release is published:

1. HACS shows an **Update** badge when a new release exists
2. Users click **Update**, then restart Home Assistant

See [HACS.md](HACS.md) and [MIGRATION.md](MIGRATION.md).
