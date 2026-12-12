# Drunken Goddess Reflux: native Mac Steam integration

Experimental community integration for **PUKEY GODDESS SHOT TRICK / Drunken Goddess Reflux**, Steam AppID **4150720**, on Apple silicon. It combines an existing Sikarugir/Wine installation and MacLauncher's Steam client bridge with a native Steam launch entry and a local AutoCloud path override.

**Status: 0.1.0-alpha. One M2 Pro installation has been tested.** This is a source release for people who already have a working Wine game installation. It is not a complete game downloader or a universal one-click installer.

中文简介：复用已有的免费 Sikarugir + MacLauncher 环境，让原生 Mac Steam 显示已安装并启动本游戏，将云存档映射到真实 Wine 存档位置。只分发源码，不分发游戏、运行库、个人存档或 Steam 账号数据。

## What was verified

| Component | Result |
| --- | --- |
| Game picture and gameplay on M2 Pro | User confirmed normal operation |
| Native Mac Steam library | Fully Installed / Play; launch reached the game |
| Steam Cloud upload | GameData.sav and SystemData.sav uploaded successfully |
| Achievement reads | 35 achievement definitions read through native Steam |
| New achievements earned naturally in Wine | **Not tested** |
| Automatic recovery of old achievements | **Not verified**; this release does not unlock achievements |
| Metadata repair | Synthetic refresh, unrelated-app preservation, idempotence and fail-closed tests pass |
| Background maintenance | Program moved outside Documents; activation after migration still needs confirmation |
| Cross-device Cloud restore / second Mac | **Not tested** |

The working installation used macOS 26.2, MacLauncher 0.8.5, Steam bridge 1.0.4, Sikarugir Wine 11 and game build 27263398. See [TESTING.md](TESTING.md) for scope and limitations. The generalized installer has compiled its launcher on the test Mac; a clean installation on another Mac has not been tested.

## Requirements and preparation

1. Own the game on the Steam account signed into the native Mac Steam client.
2. Install Rosetta 2, Xcode Command Line Tools (Python 3.9+, clang and codesign), [Sikarugir](https://github.com/Sikarugir-App/Sikarugir), and [MacLauncher](https://github.com/procrastinine/maclauncher/releases).
3. Obtain the Windows game through your legitimate Steam installation or MacLauncher's supported Steam download. Keep the original `steam_api64.dll` and the game's `appmanifest_4150720.acf`. This repository does not supply or download either.
4. Get the game working in a Sikarugir environment first. The existing [DALLI-KAKTUS video fix](https://github.com/DALLI-KAKTUS/drunken-goddess-reflux-macOS) addresses the video freeze/invisible character issue. This is upstream work, not a new patch invented here.
5. Import the existing Shipping.exe into MacLauncher, select the Sikarugir environment containing your save, and configure its Steam client bridge and genuine Windows Steam client files using [MacLauncher's Windows Steam instructions](https://github.com/procrastinine/maclauncher/blob/master/docs/runtimes/WINDOWS_STEAM.md). Confirm **Play with Steam** works there before continuing. MacLauncher settings remain authoritative for graphics and Wine.

No paid compatibility app is required for this path. Required runtimes remain subject to their own licenses. This project does not bundle Wine, D3DMetal, MacLauncher, Steam, Steam client DLLs, Steam SDK libraries or any game content.

## Install the native Steam entry

Quit Steam normally first. Replace the example paths with your own existing installation:

```sh
python3 install.py \
  --game "/path/to/PUKEY_GODDESS_SHOT_TRICK/PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" \
  --prefix "/path/to/Wrapper.app/Contents/SharedSupport/prefix" \
  --wine-user "your-wine-user" \
  --manifest "/path/to/steamapps/appmanifest_4150720.acf"
```

`--manifest` is needed only if the native Steam library has no manifest for this game. `--maclauncher` defaults to `~/Applications/MacLauncher.app`; set it if your app is under `/Applications`. `--user-data` defaults to MacLauncher's normal user data directory. Use `python3 install.py --help` for paths.

The installer compiles an arm64 native launcher and a read-only achievement probe, signs the local app ad hoc, and installs them under:

```
~/Library/Application Support/DrunkenRefluxMaintenance/
```

It links to the existing game files rather than copying the game. The outer Steam `common/PUKEY_GODDESS_SHOT_TRICK` directory must be a real directory, with child links to the existing files. It only imports a manifest describing a complete installation of AppID 4150720; it refuses conflicting files.

The native launcher delegates to MacLauncher's installed backend CLI with the saved game settings, `--offline --wait`. Here `--offline` means the backend uses already installed runtimes; it does not disable the native Steam client's network connection. Steam client connectivity is still required for online features. A separate post-exit diagnostic reads achievements; no achievement mutation APIs are shipped.

After installation, reopen Steam and launch from the game's **Play** button. Check Cloud status after exiting the game. If Steam requests a normal game update, let it finish. Local metadata changes do not guarantee that Steam will always retain the same library display during a live session.

## Update recovery

A per-user LaunchAgent checks every 30 seconds. While Steam runs it only inspects the cache. Once Steam is completely stopped and its cache is stable, it can reapply:

- macOS platform flags and the native launch entry for AppID 4150720;
- `WinAppDataLocalLow` → `MacHome` plus your existing Wine LocalLow path;
- the link to the protected native launcher if that link was deleted.

Steam updates remain enabled. Repair preserves the latest depot/build/manifest metadata and every other app record. It never restores an old whole-cache snapshot over a newer cache, modifies saves, submits achievements, or forcibly quits Steam. Actual cache repairs retain at most three recent backups.

If Steam overwrites its metadata while running, **quit and reopen Steam** to let the repair take effect. The tool cannot refresh Steam's in-memory state. Unexpected cache formats, conflicting Cloud rules and unknown process state stop repair with `needs-review`.

The task and its program must remain outside Documents/Desktop. macOS can prevent background processes from opening scripts stored there even when the same script works in Terminal. Game saves may remain in their existing location; the agent records that path as text and does not open the saves. Steam itself needs access to that save location for Cloud.

Activate/reload the installed task from a normal Terminal if automatic loading failed:

```sh
launchctl bootout gui/$(id -u)/com.codex.drunkenreflux.maintenance
launchctl bootstrap gui/$(id -u) "$HOME/Library/LaunchAgents/com.codex.drunkenreflux.maintenance.plist"
```

The first command may report that no previous task was loaded. Verify `launchctl print gui/$(id -u)/com.codex.drunkenreflux.maintenance`, the support directory's `status.json`, and `maintenance-error.log`. **Registration alone does not prove successful execution.** A successful exited interval job will normally be shown as `not running`, with `last exit code = 0`.

Read-only inspection:

```sh
/usr/bin/python3 "$HOME/Library/Application Support/DrunkenRefluxMaintenance/maintenance.py"
```

Manual repair with Steam closed:

```sh
/usr/bin/python3 "$HOME/Library/Application Support/DrunkenRefluxMaintenance/maintenance.py" --apply
```

`--maintenance-only` on the installer migrates an existing working integration without writing live Steam files. Link migration is deferred until Steam exits. Keep the support folder in place.

## Remove

Disable only automatic maintenance, keeping the working launch entry:

```sh
python3 uninstall.py
```

With Steam closed, also remove this tool's native launch metadata, Cloud override and launcher link:

```sh
python3 uninstall.py --remove-integration
```

The game, original manifest, saves, support backups and server achievements remain. Removing the Cloud override stops this local integration's Cloud path mapping. Backups are for deliberate recovery; do not replace a current `appinfo.vdf` with an old backup indiscriminately.

## Development and credits

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

- Video patch: [DALLI-KAKTUS/drunken-goddess-reflux-macOS](https://github.com/DALLI-KAKTUS/drunken-goddess-reflux-macOS), MIT. Its unmodified script and license are under `third_party/`.
- Runtime and bridge: Sikarugir, Wine, [MacLauncher](https://github.com/procrastinine/maclauncher) and [MacLauncher Builds](https://github.com/procrastinine/maclauncher-builds).
- Appinfo format and editing references: [SteamAppInfo](https://github.com/xPaw/SteamAppInfo), [SteamCloudFileManager](https://github.com/Fldicoahkiin/SteamCloudFileManager) and [Steam Metadata Editor](https://github.com/tralph3/Steam-Metadata-Editor).

New integration code is MIT licensed. Third-party software retains its own license. This project is not affiliated with Valve, the game's developer, CodeWeavers, Sikarugir or MacLauncher. Steam's local binary cache is an internal format and may change.
