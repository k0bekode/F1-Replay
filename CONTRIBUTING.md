# Contributing to F1 Replay

Thank you for helping. Anyone can suggest a change. The maintainers review
every change and may accept it, ask for changes, adjust it themselves, or
decline it.

Everyone taking part follows the [code of conduct](CODE_OF_CONDUCT.md).

## Reporting a bug or idea

Open an issue and pick **Bug report** or **Feature request**; the form asks
for what is needed, including the F1 Replay version shown on the main menu
and in Settings.

Never post your F1 account details, database password or `connection.json`.

**Security problems are different:** report them privately as described in
[SECURITY.md](SECURITY.md), not as a public issue.

## Setting up

You need Python 3.12 or newer and git. From a clone of your fork:

```powershell
cd f1_replay
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .\packages\f1r -e ".[dev]"
.\.venv\Scripts\python.exe -m f1_replay
```

On macOS or Linux, use `.venv/bin/python` instead of
`.\.venv\Scripts\python.exe`.

The app depends on the `f1r` package in `f1_replay/packages/f1r`, which is not on PyPI yet,
so it is installed from the folder first.

You do **not** need PostgreSQL or an F1 account to run the tests. They use
fakes for both, and the one real-database test is skipped unless you enable
it. You only need them to try saved replays or download new races in the app.
See `f1_replay/README.md` for both.

## Sending a change

1. Fork the repository and create a branch from `main`, for example
   `fix/timing-tower-overlap`.
2. Make your change, and add or update tests for it.
3. Check it:

   ```powershell
   cd f1_replay
   .\.venv\Scripts\python.exe -m pytest -q
   .\.venv\Scripts\python.exe -m ruff check src tests
   ```

4. Add a line under `## [Unreleased]` in `CHANGELOG.md` saying what changed.
5. Commit with sign-off (see below) and open a pull request into `main`. The
   pull request form has a short checklist.

Do not change the version number or create tags. Maintainers do that when
they release, following [RELEASING.md](RELEASING.md).

A fix that should also reach the LTS version still goes into `main`. The
maintainers copy it to the LTS branch.

## What gets accepted

A change is more likely to be accepted when it:

- does one thing and keeps the pull request small;
- comes with tests and passes the full test suite;
- matches the existing code style;
- does not change the database layout or settings format without a
  discussion first, because that makes a new major version (see
  [RELEASING.md](RELEASING.md)).

## Licence and sign-off

F1 Replay is licensed under the [Apache License 2.0](LICENSE). By sending a
contribution, you agree it is licensed under the same terms (section 5 of the
licence).

Each commit must be signed off to confirm you wrote it, or otherwise have the
right to submit it, under the
[Developer Certificate of Origin](https://developercertificate.org/). Add the
sign-off with `-s`:

```powershell
git commit -s -m "Fix timing tower overlap"
```

This adds a line such as `Signed-off-by: Your Name <you@example.com>` to the
commit message, using your git name and email.

Do not include code, images or data you do not have the right to share, such
as Formula 1 logos or other people's artwork, unless their licence allows it.
Say where any third-party material comes from in the pull request.

## Data and accounts

F1 Replay gets session data through FastF1 and needs an F1 TV subscription to
download it. Do not add code that stores, logs or sends F1 account details,
and do not commit downloaded race data.

F1 Replay is an independent, non-commercial educational project and is not
affiliated with Formula 1, the FIA or F1 TV. The F1 data it uses is for
personal, non-commercial use only, so contributions must not add features
that sell, share or redistribute that data.
