![F1 Replay vb1.2.0 Villeneuve](https://github.com/k0bekode/F1-Replay/blob/main/f1_replay/docs/releases/banners/vb1.2.0-villeneuve.webp?raw=true)

# vb1.2.0 · Villeneuve: raw speed

Everything in Farina, plus a completely new replay file format. Villeneuve is about speed: replay files are now a fraction of the size and open much faster.

## Highlights
- **36× smaller replay files.** The new `.f1r` v2 format stores a 20-driver race in **4.2 MiB instead of 152 MiB**, and loads it about **3.5× faster**.
- **Nothing is lost.** Every session of a weekend is kept, with timing, laps, pit stops, tyres, race control messages, weather and the track itself.
- **Missing data stays missing.** A gap in the data is no longer shown as 0 km/h or gear 0.
- **Checked on every open.** Every part of the file carries a SHA-256 check, so a damaged or edited file is caught before it is replayed.
- **Old files still work.** v1 `.f1r` files import as before and can be converted to v2.
- **VS Code preview.** A VS Code extension shows what is inside an `.f1r` file.

## What to test
1. Load a race and export it as `.f1r`. How big is the file?
2. Import that file again. Does it replay exactly the same?
3. Import an `.f1r` file from vb1.0.0 or vb1.1.0. Does it still open?
4. Try importing a file that isn't `.f1r`, or a broken one. Is the error message clear?

**Replay keys:** Space play/pause · ←/→ step 5 s · Home reset · 1/2/3/4 speed 0.5×/1×/2×/4× · T gap/interval · D Driver View · P pause menu

## Download

| System | File | How to open |
|---|---|---|
| Windows | `F1-Replay-Windows.zip` | Unzip, run `F1 Replay\F1-Replay.exe`, then **More info → Run anyway** |
| macOS | `F1-Replay-macOS.zip` | Unzip, then follow [Opening the app on macOS](https://github.com/k0bekode/F1-Replay#opening-the-app) |
| Linux | `F1-Replay-Linux.tar.gz` | Extract, then run `F1 Replay/F1-Replay` |

The builds are not code-signed, so Windows and macOS warn the first time you open them. On Windows choose **More info → Run anyway**.

## Known issues
- v1 files that contain repeated timestamps are accepted on import. When converted to v2, the repeats are dropped and the conversion says so.

Found a bug or have an idea? **[Fill in the beta feedback form](https://docs.google.com/forms/d/e/1FAIpQLSf09BTSeoq_Qb0ib8zTi19JoWhPaWUGei8m2_IYtSVQN3rVcA/viewform)**. It takes about 15 minutes.

---

F1 Replay is an independent, non-commercial educational project, not affiliated with Formula 1, the FIA or F1 TV. Race data comes through FastF1, needs your own F1 TV subscription, and is for personal, non-commercial use only.
