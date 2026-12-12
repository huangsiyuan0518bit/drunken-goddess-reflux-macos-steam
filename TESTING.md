# Verification record

Date: 2026-12-12, Asia/Shanghai. One Apple M2 Pro Mac, macOS 26.2 (25C56).

## End-to-end observations on the original installation

- MacLauncher 0.8.5, Steam client bridge 1.0.4, Sikarugir Wine 11.
- Original video decoder patch retained; user confirmed normal game operation.
- Native Steam registered a real app manifest, showed Fully Installed / Play and launched the game through the native entry and MacLauncher.
- Native Steam updated the existing game files to build 27263398.
- Cloud log recorded successful uploads of GameData.sav (5810 bytes) and SystemData.sav (1871 bytes), batch result OK. Steam's own cache hashes matched the existing local saves. No Cloud cache was fabricated.
- Native read-only SDK probe read 35 achievement definitions.
- Four historical achievements were restored in a separately authorized, save-grounded experiment, with server success callback and UI readback. That procedure is **not** automatic game backfill and its mutation code and personal save evidence are **not included** in this project.

## Automated tests shipped here

Synthetic appinfo v29 fixtures contain this game plus an unrelated app. Tests cover metadata refresh recovery, repeated application, preserving the latest depot and unknown server fields, byte-identical unrelated app records, retaining Windows launch settings, uninstalling only owned rules, preserving an official macOS entry, rejecting conflicting Cloud overrides, rejecting corrupt/unsupported caches, refusing repairs while Steam runs, and refusing unknown process state.

No real Steam cache, credentials, personal saves or proprietary files are used as fixtures.

## Packaging/migration validation

- Generic installer compiled and ad-hoc signed the native launcher/probe on the test Mac.
- Protected runtime scripts and app were moved from Documents to Application Support.
- The earlier Documents-based background task was registered but failed with `Operation not permitted` before opening its Python script. A successful foreground Terminal check did not establish background success.
- Loading the migrated task from the Codex execution environment returned launchctl I/O error 5. Reload from normal Terminal and successful interval execution remain to be confirmed.
- Migration leaves live Steam files alone until Steam exits. The rebuilt generic entry has not yet been tested through a new game launch.

## Not established

- Fresh installation on a second Mac or another Steam account.
- Newly earned achievements submitted naturally by the running Wine game.
- Automatic backfill of historical achievements.
- Cloud restore on another device.
- Performance improvements or compatibility with other games/Intel Macs.
- Compatibility with future Wine, MacLauncher or Steam metadata formats.

Report game build, macOS, Wine/MacLauncher/bridge versions and the relevant redacted error when filing issues. Do not attach Steam config files, entire appinfo caches, saves or account/session data.
