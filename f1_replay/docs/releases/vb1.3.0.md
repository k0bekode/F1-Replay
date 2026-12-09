![F1 Replay vb1.3.0 Hamilton](https://github.com/k0bekode/F1-Replay/blob/main/f1_replay/docs/releases/banners/vb1.3.0-hamilton.webp?raw=true)

# vb1.3.0 · Hamilton: consistency

Everything in Farina and Villeneuve, finished and polished. Hamilton is the most complete build: replay files you can use in your own code, searchable saved races, race statistics, and feedback from inside the app.

## Highlights
- **`import f1r`: use replays in your own Python.**
  ```python
  import f1r
  replay = f1r.load("race.f1r")
  replay["race"]["VER"].speed_kmh      # every speed sample, missing values masked
  replay["race"].to_pandas()           # the whole session as a table
  ```
  The `f1r` package needs only NumPy. It also has `f1r info` and `f1r verify` on the command line.
- **Search your saved races** by driver, circuit or country, race name, air temperature or race control event (for example every saved race with a safety car):
  `f1-replay-db search --driver HAM --event-type SafetyCar`
- **Race statistics:** average speed per driver, top speed on every lap, and race control events per session:
  `f1-replay-db stats --season 2024 --round 1 --driver HAM`
- **Send feedback in one click** from **Settings → About**: it opens the beta feedback form.

## Fixed
- A replay file that had been opened in code could not be saved again.
- Two track geometry tests that failed with pytest 9. All 912 app tests and 92 `f1r` tests pass.

## What to test
1. Everything from Farina and Villeneuve: this build should do all of it.
2. Save a few races, then try the searches and statistics above.
3. Press **Send feedback** in **Settings → About**.
4. If you code: `pip install` the `f1r` package from `f1_replay/packages/f1r` and open an exported file.

**Replay keys:** Space play/pause · ←/→ step 5 s · Home reset · 1/2/3/4 speed 0.5×/1×/2×/4× · T gap/interval · D Driver View · P pause menu

## Download

| System | File | How to open |
|---|---|---|
| Windows | `F1-Replay-Windows.zip` | Unzip, run `F1 Replay\F1-Replay.exe`, then **More info → Run anyway** |
| macOS | `F1-Replay-macOS.zip` | Unzip, then follow [Opening the app on macOS](https://github.com/k0bekode/F1-Replay#opening-the-app) |
| Linux | `F1-Replay-Linux.tar.gz` | Extract, then run `F1 Replay/F1-Replay` |

The builds are not code-signed, so Windows and macOS warn the first time you open them. On Windows choose **More info → Run anyway**.

## Known issues
- The `f1r` package is not on PyPI yet. Install it from the repository for now.
- Search and statistics are command-line only for now.

Found a bug or have an idea? **[Fill in the beta feedback form](https://docs.google.com/forms/d/e/1FAIpQLSf09BTSeoq_Qb0ib8zTi19JoWhPaWUGei8m2_IYtSVQN3rVcA/viewform)**. It takes about 15 minutes.

---

F1 Replay is an independent, non-commercial educational project, not affiliated with Formula 1, the FIA or F1 TV. Race data comes through FastF1, needs your own F1 TV subscription, and is for personal, non-commercial use only.
