# Security policy

## Supported versions

Security fixes go to the versions below. See [RELEASING.md](RELEASING.md)
for how release lines work.

| Version | Supported |
|---|---|
| Current stable (newest `v` release) | Yes |
| LTS line, while within its support period | Yes, for security, crash and data-loss fixes |
| Betas (`vb` releases) | No, upgrade to the newest beta or stable |
| Anything older | No |

## Reporting a vulnerability

Please report security problems privately. Do not open a public issue, pull
request or discussion about them.

Use GitHub's private reporting: open the repository's **Security** tab and
choose **Report a vulnerability**. Include:

- the F1 Replay version and your operating system;
- what the problem is and what an attacker could do with it;
- steps to reproduce it, or a proof of concept.

Never include real passwords, F1 account tokens or `connection.json`
contents in a report. Use made-up values.

## What happens next

- You should get a reply within 7 days confirming the report was received.
- The maintainers will assess it and keep you updated at least every 14 days
  until it is resolved.
- A fix is released for the supported versions above, and the release notes
  credit you unless you ask not to be named.
- Please keep the problem private until a fixed release is published.

F1 Replay is maintained by volunteers, so these times are targets, not
guarantees.

## How F1 Replay handles credentials and data

These rules apply to the code and to every contribution:

- **F1 account:** sign-in happens in your browser on FastF1's sign-in page.
  F1 Replay never sees your password. FastF1 stores the sign-in token on your
  computer; F1 Replay does not copy, log or send it anywhere else.
- **Database:** the PostgreSQL password is read from `connection.json` or the
  `F1_REPLAY_DB_PASSWORD` environment variable. `connection.json` is ignored
  by git and must never be committed.
- **Logs:** the desktop app writes output to
  `%LOCALAPPDATA%\F1Replay\logs\output.log` on Windows. Logs must not contain
  passwords or tokens.
- **Race data:** downloaded data is cached locally for personal,
  non-commercial use and is not sent anywhere by F1 Replay.

## Database connections

F1 Replay normally uses a PostgreSQL server on the same computer. If you point
it at a database on another machine:

- set `"sslmode": "verify-full"` in `connection.json` (or
  `F1_REPLAY_DB_SSLMODE=verify-full`), so the server's certificate is
  checked. The default, `prefer`, encrypts when it can but does not check who
  the server is;
- use a database role that only has the permissions F1 Replay needs, not a
  superuser;
- keep the password out of the project folder and change it if it may have
  been exposed.

## Downloads

Only download F1 Replay from this repository's Releases page. The desktop
builds are not yet code-signed, so Windows and macOS may warn when you first
open them.
