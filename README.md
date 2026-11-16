# F1 Replay review folder

This folder contains the current replay application, its tests, shared runtime resources and current write-up. It was reorganised on 28 September 2026. Earlier prototypes, backups, supporting references and development notes are preserved in `D:\CS NEA`, using their original relative paths.

## Start here

- [Run and check the application](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/README.md>)
- [Current components and their responsibilities](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/docs/COMPONENTS.md>)
- [Source and assistance acknowledgements](<D:/Users/Kobbie/Documents/Education/Computer Science NEA/f1_replay/docs/ACKNOWLEDGEMENTS.md>)
- [Detailed revision and code-understanding guides](<D:/CS NEA/code_understanding/README.md>)
- [What moved and how the result was checked](<D:/CS NEA/CLEANUP_REPORT.md>)

## What remains

| Folder | Why it is needed |
| --- | --- |
| `f1_replay` | Python source, SQL migrations, relevant tests, package settings and the working Python environment. |
| `assets` | Runtime images, SVGs, fonts, video and historical driver-number data. Asset choices vary by event, year and driver. |
| `data` | Curated event lap and weather metadata used by race selection. |
| `database` | Local connection settings, prepared/provider caches and runtime output folders. The live PostgreSQL server stores its own data elsewhere. |
| `nea_docs/writeup/current` | Current assessment write-up, left in place while open in Word. |

Keep these runtime folders together. Asset and handmade-data loaders search the application's parent directories. The application's selected database project folder should still point here, not at the archive.
