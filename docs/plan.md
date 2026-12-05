# Plan: The Den, Shareable Edition

Written 2026-10-25. This is the design for the build phases that follow. No code is written yet. See `docs/PROGRESS_REPORT.md` for what already exists, and `docs/SHAREABLE_PLAN.md` for the exact API, data model and licence flow.

## The idea in one picture

```
 Colleague's computer (own Den)                 Central server (small, cloud)
 ------------------------------                 -----------------------------
 Installer (from GitHub Releases)
 First-open sign-up screen  ---- name, email --->  /signup
                                                    - saves the user
                                                    - makes a licence (signed)
                                                    - sends welcome + licence email
 Licence module  <---- licence (token) ----------   (also in the email)
 Licence check-in  ---- "still valid?" ---------->  /checkin
 Usage counter  ---- feature, count, last-used -->  /usage
                                                    Admin page (owner only)
```

## Tech stack: keep it simple

- **The Den stays the base.** New Den features are **modules** (`modules/<name>/`), so no restart is needed (see `CLAUDE.md`).
- **Central server:** one small Python program in a new folder, `server/`. Use **FastAPI**, since The Den already uses Python and FastAPI-style APIs. It is easy to host on any cheap option.
- **Database:** **SQLite**, one file, backed up daily. It is enough for hundreds of colleagues. Move to Postgres only if we outgrow it.
- **Email sending:** a mail service (for example Resend, Postmark or Amazon SES), reached through plain SMTP (Python's built-in `smtplib`), so switching service is a settings change. Final pick after the owner's hosting suggestions. The server holds the key, never the Den.
- **Licences:** reuse `modules/den_license/license.py` (signing, machine lock, revoke). Do not write a second licence system. The signing key moves to the server.
- **Installers:** keep `installer/build.py`. Upload its two zips to **GitHub Releases**. Code signing is later, if wanted.
- **Admin view:** one plain page served by the central server, protected by a password and a key. It is owner-only. It matches the dashboard look.

## Folder structure (to be created in the build phases)

```
server/                     central server (new)
  app.py                    the web program and its endpoints
  db.py                     the SQLite tables
  licensing.py              uses den_license/license.py to make licences
  mail.py                   sends emails through the mail service
  templates/                email wording (welcome, licence)
  admin/                    owner-only usage page
  tests/
modules/den_signup/         first-open screen logic in the Den (new)
modules/den_usage/          exists; later gets a "send counts" step
modules/den_license/        exists; later checks in with the central server
static/den/                 the sign-up screen page (new file, no restart)
docs/                       this plan, the report, install steps
```

Nothing is created yet. Folders appear when their build phase starts.

## Data rules (private by design)

| Goes to the server | Never goes to the server |
|---|---|
| Name and email (typed by the user at sign-up) | Chats, files, projects, client names, notes |
| Licence id, Den version, computer id (a hash) | Email text, folder paths, keys, passwords |
| Feature name, number of uses, last-used time | Anything a person wrote or made |

- Counts are sent in small batches, in the background. If the server is off, they wait and are sent later.
- The user can see what is sent. A short "What we collect" text appears on the sign-up screen.
- The server keeps no content, so a leak could not expose work.

## Flow, step by step

1. **Install.** The colleague downloads a zip from the GitHub release and runs it (steps in `docs/INSTALL.md`).
2. **First open.** The sign-up screen appears once: name, email, one button.
3. **Sign-up.** The Den sends the two fields to `/signup`. The server saves the user, makes a licence and sends the email. This should take a few minutes at most.
4. **Activate.** The Den receives the licence straight away, in the same reply. It activates without pasting. The email is the backup copy.
5. **Daily use.** The Den checks in about every 6 hours. It sends usage counts.
6. **Owner.** Opens the admin page. It lists each user: name, email, join date, last used and top features.

## Pieces and how they depend on each other

1. **Hosting and email service chosen.** (waiting on the owner's suggestions)
2. **Central server:** sign-up, licence, email, check-in, counts, admin page.
3. **Den modules:** sign-up screen, licence points to the server, usage sends counts.
4. **Installers and GitHub release.** The server address is baked in.
5. **Testing** with 2 or 3 colleagues, then sign-off.

## Decisions still open

- **Which host and which mail service?** The owner will suggest; we pick one cheap option.
- **Same email signs up twice:** assumption: resend the licence and do not create a second one.
- **A user changes computer:** the licence is locked to one computer. The owner resets it by hand at first.
- **Updates:** keep fetching from the owner's Mac for now. Move to GitHub later.
- **Existing licence holders** (for example the licence in `dist/Palak-Gupta/`) keep working. Check-in moves over later.

## Out of scope (unchanged)

Payments, a public website, manual approval of sign-ups, reading any private content, and take-over or middle server.

## Foundations note (updated 2026-10-25, Build the Central Server phase)

- `server/` now exists with `README.md` (exact structure, settings, database, licence-key note) and `requirements.txt`. No server code yet, nothing deployed.
- `docs/API_CONTRACT.md` is the shared contract that the server, the Den modules and the tests all follow.
- Nothing needs installing: FastAPI 0.128, uvicorn 0.39 and cryptography 50 are already in The Den's `.venv` (Python 3.9, so server code must avoid 3.10-only syntax).
- Build order for the server: `config.py` and `db.py`, then `licensing.py` (with the copied `license.py`), then `app.py` endpoints, then `mail.py` and templates, then the admin page. Tests are written against the contract.
- Contract change from the earlier plan: the admin `licence_status` has three values (`active`, `not_activated`, `revoked`). `other_computer` was dropped because the licence store does not keep that fact.
- Run as one process (one uvicorn worker), because the licence engine's lock is in memory.

## Foundations note (updated 2026-11-25, Build the Den Features phase)

- Stack unchanged: Den modules (Python, in the Den's own process) + page files in `static/den/`. Nothing to install; the modules use only the standard library (`urllib`, `sqlite3`, `threading`) and what the running Den already has.
- Exact module list, files and the "no core edit" decision: `docs/SHAREABLE_PLAN.md` → "Build decisions".
- New folders this phase: `modules/den_signup/`, `modules/den_admin/`. Changed: `modules/den_license/` (1.1), `modules/den_usage/` (1.1). New pages: sign-up gate inside `DenHome.dc.html`, `static/den/DenAdmin.dc.html`.
- How the pieces fit: sign-up gate → `den_signup` → central `/v1/signup` → `den_license.client.install()` (baked public key) → check-ins to central. `den.js` → `den_usage` (local counts) → upload thread → central `/v1/usage`. Owner's `DenAdmin` page → `den_admin` (admin key in Keychain) → central `/v1/admin/*`.
