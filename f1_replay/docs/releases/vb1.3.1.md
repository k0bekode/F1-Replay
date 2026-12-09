![F1 Replay vb1.3.1 Hamilton](https://github.com/k0bekode/F1-Replay/blob/main/f1_replay/docs/releases/banners/vb1.3.0-hamilton.webp?raw=true)

# vb1.3.1 · Hamilton: opening the app

A small update to Hamilton. The app is the same as vb1.3.0; this release explains how to open the downloads, and renumbers the betas.

## Changed
- **How to open the app.** The builds are not code-signed (that needs a paid Apple developer account), so macOS and Windows warn the first time. The steps are below and in the README under [Opening the app](https://github.com/k0bekode/F1-Replay#opening-the-app).
- **Beta numbers.** The betas are now vb1.1.0 Farina, vb1.2.0 Villeneuve and vb1.3.0 Hamilton (they were vb1.0.1, vb1.0.2 and vb1.0.3). Each one added features, so each is a minor version. This patch is vb1.3.1 and keeps the name Hamilton.

## Opening the app

### macOS
1. Unzip `F1-Replay-macOS.zip` and drag **F1-Replay.app** into **Applications**.
2. Double-click it. macOS says it cannot check the app; click **Done** (or **OK**).
3. Open **System Settings → Privacy & Security**, scroll down to the message about F1-Replay and click **Open Anyway**. Enter your password if asked, then click **Open Anyway** again.

If macOS says the app **"is damaged and can't be opened"**, run this in **Terminal**, then open the app again:

```
xattr -dr com.apple.quarantine /Applications/F1-Replay.app
```

### Windows
1. Unzip `F1-Replay-Windows.zip` (right-click → **Extract All**). Do not run it from inside the zip.
2. Open the `F1 Replay` folder and run `F1-Replay.exe`. If **Windows protected your PC** appears, click **More info**, then **Run anyway**.

### Linux
Extract `F1-Replay-Linux.tar.gz` and run `F1 Replay/F1-Replay`.

## What to test
1. Open the app on a Mac or Windows PC using only the steps above. Did any step not match what you saw?
2. Check the main menu and **Settings → About** show `vb1.3.1 · HAMILTON`.

## Download

| System | File | How to open |
|---|---|---|
| Windows | `F1-Replay-Windows.zip` | Unzip, run `F1 Replay\F1-Replay.exe`, then **More info → Run anyway** |
| macOS | `F1-Replay-macOS.zip` | Unzip, then follow the macOS steps above |
| Linux | `F1-Replay-Linux.tar.gz` | Extract, then run `F1 Replay/F1-Replay` |
