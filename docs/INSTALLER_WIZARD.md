# The setup wizard (one installer for Windows and Mac)

A colleague downloads one file, answers a few questions, and gets the **latest** Den from GitHub.

| | File | Look |
|---|---|---|
| Windows | `Setup-The-Den-<version>.exe` | Classic wizard (like Git / VS Code): Welcome, **install folder**, **components**, shortcuts, sign-in name and password, **licence key**, summary, progress, Finish |
| Mac | `The-Den-Installer-<version>.dmg` → "The Den Installer" | Same steps as native Mac dialogs, with a real progress bar |

**Components people can switch off:** Claude Code + Git (installed only if missing), start at sign-in (Windows),
network sharing, Desktop shortcut. The Den itself is always installed. Python is installed automatically on
Windows (winget); on a Mac it must be 3.10+ already, and the wizard says so and links python.org if not.

## What happens inside
1. The wizard collects the answers (the password and key go to the installer through a private environment variable / private temp file, never on the command line).
2. `installer/bootstrap/bootstrap.(ps1|sh)` downloads the latest `main` from GitHub (`DEN_REF` can name a tag), deletes what a colleague doesn't need (`installer/bootstrap/prune.txt`), and runs the normal `install.ps1` / `install.sh` from that download. So **improving the installer is just a push to GitHub**; the wizard `.exe` / `.dmg` rarely needs rebuilding.
3. The Den starts, the login is created, and the licence key is activated (`den-license-install`).

## Licensing without a server (your Den checks people in)
The licence system already built into The Den does this: your Den answers check-ins on port **8791**.
- Make a key: run `den-license-create` with `{"name": "Asha"}`. The answer now contains **`key`**: one string starting `DEN1.`. Send that to the person.
- The key holds the signed licence, your public key and your Den's address. The Den checks it offline, then checks in with your Den.
- It keeps working offline for `max_offline_days` (default 30), then locks (it pauses work, never deletes anything). You can revoke any key at any time.
- **Your Den must be reachable from their computer.** The address in the key is your Mac's hostname, which only works on the same network. For colleagues elsewhere, use Tailscale (free) and give each person the Tailscale name, or the address can be set when the licence is created. Your Mac must be on and The Den running when they install.
- If your Den can't be reached at install time the install still succeeds; the Den shows "licence not active yet" and checks again by itself.

## Building the installers
- **Both, automatically:** push a tag (`git tag v2.1.0 && git push --tags`). GitHub Actions (`.github/workflows/build-installers.yml`) builds the `.exe` and `.dmg` and attaches them to a release.
- **Mac, by hand:** `bash installer/wizard/mac/build-mac.sh` → `dist/`.
- **Windows, by hand:** needs Windows with Inno Setup 6: `iscc /DAppVersion=2.1.0 installer\wizard\windows\TheDen.iss`.

## Known limits
- The installers are **not code-signed**, so Windows SmartScreen ("More info → Run anyway") and the Mac ("right-click → Open") warn once.
- The Windows wizard has not been run on a real Windows PC yet (it was written and checked on a Mac). Test it once before sharing.
- What GitHub `main` contains is what people get. Commit or remove half-finished work before sharing.
