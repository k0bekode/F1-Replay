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
builds Windows, macOS and Linux, and publishes the GitHub release with that
changelog section as its notes.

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

- `protect-branches.json`: `main` and `release/*` cannot be deleted or
  force-pushed, and changes need a pull request approved by a code owner.
- `protect-release-tags.json`: only maintainers can create, move or delete
  `v*` tags, so only maintainers can publish a release.

Repository admins can bypass both. Rulesets only work on a public repository
or with GitHub Pro. To turn them on, from the repository root:

```powershell
gh api -X POST repos/k0bekode/F1-Replay/rulesets --input .github/rulesets/protect-branches.json
gh api -X POST repos/k0bekode/F1-Replay/rulesets --input .github/rulesets/protect-release-tags.json
```

Or import each file under **Settings > Rules > Rulesets > New ruleset >
Import a ruleset**.
