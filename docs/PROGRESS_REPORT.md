# The Den: Shareable Edition — Progress Report

Written 2026-10-25. This is an audit only. No code was changed.

## The short answer

About **a third of the way there**. The hard "engine" parts exist: licences, installers, usage counting and email sending. But they are **not connected** to each other, and nothing runs on a central server yet.

Today, you make each licence **by hand** on your own Mac and send it to the person yourself. The goal is that this happens **by itself** when someone signs up.

## Status of each item

| Item | Status | What exists | What is missing |
|---|---|---|---|
| Installers (Windows and Mac) | **Built** | `installer/build.py`, `installer/windows/install.ps1`, `installer/mac/install.sh`, `docs/INSTALL.md`, `dist/TheDen-Windows.zip`, `dist/TheDen-Mac.zip` | Not signed, so users see a warning. They are zip files, not one-click installers. |
| GitHub release | **Missing** | The repo exists: `github.com/Tusshar420/The-Den`. | No release is published (the release list is empty). Zips sit only on your Mac in `dist/`. |
| First-open sign-up screen | **Missing** | Only a "welcome tour" (`static/den/DenSystem.dc.html`) and the install-time name and password. | No name and email screen. Nothing is shown "once after install". |
| Automatic license email | **Missing** (parts exist) | The licence system works: `modules/den_license/license.py` and `module.py`. A licence can be made, locked to one computer, switched off, and limited by tool. | A person pastes a licence by hand (`Activate-Licence.bat` in `dist/Palak-Gupta/`). Nothing creates a licence on sign-up or emails it. |
| Account emails | **Partly built** | `mailer.py` and `email_templates.py` send neat HTML emails. 12 or so events exist (restarts, projects, and so on). Each has an on/off switch. | They only go to **you**, through your own Gmail (`DEFAULT_TO` in `mailer.py`). There is no welcome or licence email. A central sender to other people is missing. |
| Central server | **Partly built** | Two small servers run **inside your Den**: the licence check-in (`license.py`, port 8791) and the update server (`modules/den_updates`). | It only works while your Mac is on and reachable. There is no cloud server, no sign-up endpoint, no database of users. |
| Usage counts | **Partly built** | `modules/den_usage/module.py` counts which section is open and for how long. It stores only section names and seconds, never content. `modules/den_analytics` builds reports. | The counts stay on each person's own computer. They are never sent to you. They are not tied to a name or email. |
| Admin usage view | **Partly built** | An Analytics page for **your own** Den. It lists installs that check in: name, version, last seen (`report.py`, `_installs`). | It does not show email, join date, or top features **per person**. It needs the central data first. |
| Owner progress report | **Built** | This file. | — |

## Details that matter

**Licences (strong).** Licences are signed so they cannot be faked. The first computer a licence appears on is the only one allowed. You can revoke one at any time. A copy that cannot reach the server locks itself after 30 days (default) and never deletes anything. Tests: `tests/test_den_license.py`.

**Sharing (`den_collab`).** This lets you invite guests into a project or chat. It is **not** what the brief needs. Guests use your Den, but the brief says each colleague runs their own Den. Nothing here needs changing now. See `docs/SHARING.md`.

**Updates.** `modules/den_updates` already lets a Den update itself, with signed versions. It fetches from your Mac, not from GitHub. Moving this to GitHub or the new server is a later decision.

**Privacy.** The usage counter is already built the right way: section names and seconds only. We must keep it that way when it starts sending data.

**Big risk.** Licence check-in and updates point at your Mac. If your Mac is off or the address changes, every colleague's Den cannot check in. Moving check-in to the central server fixes this.

## Recommended next steps

1. **You suggest hosting options.** We pick one cheap one. Everything below depends on it.
2. **Decide who sends the emails.** Send from the central server with a mail service, not from your Gmail. This is needed so mail goes to colleagues.
3. **Write the plan.** `docs/plan.md` shows how the pieces fit.
4. **Design the sign-up screen** and the licence email wording. Two fields and one button.
5. **Agree the data rules.** The Den sends only: feature name, number of uses, last-used time.
6. **Then build, in order:** the central server (sign-up, licence, email, counts, admin view). After that, the sign-up screen in the Den. Then move licence check-in to the server. Then publish the first GitHub release.
7. **Test with 2 or 3 colleagues** before sharing the link with everyone.
