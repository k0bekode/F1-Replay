# Releasing F1 Replay

This file explains how F1 Replay is versioned and released. Anyone can read it
so contributors know where their change will land, but only maintainers
create release tags and publish releases.

## Version numbers

F1 Replay uses [semantic versioning](https://semver.org/): `MAJOR.MINOR.PATCH` (`M.M.P.`).
The version lives in one place, `__version__` in
`f1_replay/src/f1_replay/__init__.py`.

| Change                                                                                                | Bump  | Example       |
| ----------------------------------------------------------------------------------------------------- | ----- | ------------- |
| Bug fixes only. No new features, no database changes, saved replays still open.                       | PATCH | 1.0.0 → 1.0.1 |
| New features that do not break anything. Database migrations may only add tables, columns or indexes. | MINOR | 1.0.1 → 1.1.0 |
| Anything that breaks existing users (see below).                                                      | MAJOR | 1.4.2 → 2.0.0 |

A change is **breaking**, and needs a MAJOR version, if it:

- changes or removes database tables or columns, so saved replays need
  migrating or no longer open;
- changes the `connection.json` format or the settings file format;
- removes a feature, screen or command-line tool;
- needs a new major version of FastF1 or Python.

When one release contains several kinds of change, the biggest one decides
the bump.

## Release channels

| Channel | Tag                    | App and release title show | Built from    | Shown on GitHub as |
| ------- | ---------------------- | -------------------------- | ------------- | ------------------ |
| Beta    | `vb1.1.0`, `vb1.1.0.2` | vb1.1.0                    | `main`        | Pre-release        |
| Current | `v1.1.0`               | v1.1.0                     | `main`        | Latest             |
| LTS     | `v1.0.3`               | LTS v1.0.3                 | `release/1.0` | Release            |

### Beta

Every MINOR and MAJOR version is released as at least one beta first.
Patches skip beta.

Beta tags start with `vb`, followed by the version the beta leads to. The
first beta has no extra number; later betas of the same version add one:

| Beta                 | `__version__` | Tag         | App shows |
| -------------------- | ------------- | ----------- | --------- |
| First beta of 1.1.0  | `"1.1.0b1"`   | `vb1.1.0`   | vb1.1.0   |
| Second beta of 1.1.0 | `"1.1.0b2"`   | `vb1.1.0.2` | vb1.1.0.2 |
| Stable 1.1.0         | `"1.1.0"`     | `v1.1.0`    | v1.1.0    |

`__version__` uses the `1.1.0b1` form because Python packaging requires it.
`release_tag()` in the same file turns it into the tag, and the app, the
release workflow and the tests all use that function.

A beta becomes the stable release when all of these are true:

- no known bug is marked as blocking the release;
- the full test suite passes;
- the packaged app has been opened on Windows, a race loaded and sign-in tried;
- no new bug has been reported against the latest beta for 7 days.

### Current

The newest stable version. It receives every fix, as PATCH releases.

### LTS (long-term support)

When a new MAJOR version becomes stable, the last MINOR version of the
previous major becomes the LTS line (for example `1.4` when `2.0.0` ships).

- It lives on a `release/<major>.<minor>` branch.
- On that branch, `LTS = True` in `f1_replay/src/f1_replay/__init__.py`, so
  the app and the GitHub release title show `LTS v1.0.3`. The tag stays
  `v1.0.3`, because tags cannot contain spaces. `LTS` is always `False` on
  `main`, and a beta is never labelled LTS.
- It only receives fixes for crashes, data loss and security problems,
  copied from `main` with `git cherry-pick`.
- It is supported for 6 months after the next major release, then ends.
- There is at most one LTS line at a time.

## Public-release checks

Before changing repository visibility or publishing a desktop build:

- Remove private coursework from every published branch and tag, not just the current tree. Keep a private backup and verify the rewritten remote before making it public.
- Record the sources, redistribution permissions and required notices for bundled fonts, videos, artwork and car models in `f1_replay/ACKNOWLEDGEMENTS.md`.
- Use a fresh environment, run the app and standalone-reader tests, extension tests, dependency audit, and the disposable PostgreSQL integration test.
- Build from the reviewed revision. The executable workflow now requires the reusable Tests workflow to pass, including its dependency audit. Hosted workflow execution still needs verification after these changes are pushed.
- Smoke-test the packaged application on each advertised platform, including sign-in, a race load, replay controls, import/export, and save/reopen. Record failures and limitations before publication.
- Keep the package copies of `f1_replay/LICENSE` and `f1_replay/NOTICE` synchronized with the repository-root originals.

The Python application wheel does not include repository-level runtime artwork; use the full checkout or packaged desktop build to run the UI. The standalone `f1r` wheel does not need that artwork.

## Publishing a release (maintainers)

1. Make sure the release meets the rules above.
2. Set `__version__` to the new version, for example `"1.1.0b1"`.
3. Add a section headed with the tag, such as `## [vb1.1.0] - YYYY-MM-DD`, to
   `CHANGELOG.md`, moving entries from `## [Unreleased]`.
4. Commit, then from the repository root:

   ```powershell
   git tag vb1.1.0
   git push origin main vb1.1.0
   ```

The **Build executables** workflow checks that the tag matches `release_tag()`,
builds Windows, macOS and Linux, and saves a **draft** GitHub release with that
changelog section as its notes. Nothing is public until a maintainer checks the
draft and presses **Publish release** (or runs
`gh release edit vb1.1.0 --draft=false`).

Longer release notes, with a banner, can be kept in
`f1_replay/docs/releases/<tag>.md` and pasted over the draft's notes:

```powershell
gh release edit vb1.1.0 --notes-file f1_replay/docs/releases/vb1.1.0.md
```

### Keeping old versions

Before `__version__` moves on, the commit of the version being replaced gets a
branch named `vb/X.Y.Z` (or `v/X.Y.Z` for stable), for example `vb/1.2.0`.
`main` always holds the newest version. The slash keeps branch names apart from
the `vbX.Y.Z` tags.

### Build names

Betas can have a nickname and colour, set in `BUILD_NAMES` in
`src/f1_replay/__init__.py`. The main menu and **Settings → About** show it
next to the version. The betas so far are vb1.1.0 Farina, vb1.2.0 Villeneuve and
vb1.3.0 Hamilton.

For an LTS release, push the branch instead of `main`:

```powershell
git switch release/1.0
git cherry-pick <fix commit>
git tag v1.0.4
git push origin release/1.0 v1.0.4
```

## Who decides

The maintainers listed in `.github/CODEOWNERS` decide what goes into each
release, when a beta becomes stable, and when an LTS line starts and ends.

Two GitHub rulesets enforce this, and are kept in `.github/rulesets/`:

- `protect-branches.json`: `main`, `release/*` and the old-version branches
  (`vb/*`, `v/*`) cannot be deleted or force-pushed, and changes need a pull
  request approved by a code owner.
- `protect-release-tags.json`: only maintainers can create, move or delete
  `v*` tags, so only maintainers can publish a release.

Repository admins can bypass both. Both are active on GitHub. After editing
one of the files, update the live ruleset under **Settings > Rules >
Rulesets**, or create them again on a new repository from the repository root:

```powershell
gh api -X POST repos/k0bekode/F1-Replay/rulesets --input .github/rulesets/protect-branches.json
gh api -X POST repos/k0bekode/F1-Replay/rulesets --input .github/rulesets/protect-release-tags.json
```

Or import each file under **Settings > Rules > Rulesets > New ruleset >
Import a ruleset**.
