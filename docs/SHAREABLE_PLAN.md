# The Den: Shareable Edition, Technical Plan

Written 2026-10-25. Builds on `docs/PROGRESS_REPORT.md` and `docs/plan.md`. Design only. No code changed.

**Headline:** the whole edition can be built **without a single Den restart**. Every Den-side piece is a module or a page file. The only real new code is the central server, which is a separate program.

---

## 1. Module or core edit?

### Den side: all modules or page files (no restart)

| Piece | Where | Why no restart |
|---|---|---|
| Sign-up logic (save name and email, call the server, hand the licence over) | **New module** `modules/den_signup/` | New module, switched on with `POST /modules/rescan`. It declares `"requires": {"den_license": ">=1.0"}` and passes the licence to `ctx.dependency("den_license").client.install(...)`. So no core helper is needed. |
| Sign-up screen (two fields, one button) | **New page** `static/den/DenSignup.dc.html`, plus a small check in `DenHome.dc.html` that opens it | Page files are read fresh on every load. |
| Licence check-in moves to the central server | **Changed module** `modules/den_license/` (new config `central_url`) | Module reload. `license.py` already talks to any `server_url`, so only the address changes. |
| Usage counts sent to the server | **Changed module** `modules/den_usage/` (background upload thread, plus a small `den_usage_last` table it makes itself) | Module reload. The module already owns its own table, so this is the same pattern. |
| Central address and public key baked into installs | `installer/build.py` writes them into `den_signup`'s `module.json` defaults | A build script run by hand. It is not part of the running Den. |

### Core edits: none needed for this edition

These are core changes the licence code already lists as "done separately". The brief does not need them, so they are **deferred**:

| Possible core edit | File | Why it would need a restart | Why we skip it now |
|---|---|---|---|
| Hard licence gate at startup | `main.py` | Startup code runs only once. | The module already pauses all work when there is no licence. That is enough for a free tool. |
| Limit tools inside a run | `worker.py` | The worker loads only at startup. | Everyone gets all tools (`"*"`). There is nothing to limit yet. |

If either one is ever needed, we tell the owner first, because it needs a restart.

### Central server: new and separate

It lives in a new `server/` folder (layout in `docs/plan.md`). It is its own small FastAPI program on the cloud host, and The Den never imports it. It **reuses** `modules/den_license/license.py` unchanged. A deploy step copies that file into `server/`, and a test checks the copy matches the original, so the two can never drift apart.

---

## 2. Central server API

Base address example: `https://den-central.example.com`. All bodies are JSON. Every endpoint uses HTTPS.

### 2.1 Sign up: `POST /v1/signup`

Called by the sign-up screen, through the `den_signup` module.

```json
// request
{ "name": "Priya Shah", "email": "priya@example.com" }
```

```json
// 201: new user. The licence comes back right away, and the same licence is emailed.
{
  "status": "created",
  "licence": {
    "token": "eyJpZCI6Ij...",
    "public_key": "obeeF+dtw642mYdtamJw/REnWp1wQ2xQsOPHf1pCY74=",
    "server_url": "https://den-central.example.com"
  },
  "email_sent": true
}
```

```json
// 200: this email has already signed up. No licence in the reply. It is re-sent to the email only.
{ "status": "exists", "email_sent": true,
  "message": "You're already signed up. We've emailed your licence again." }
```

```json
// 400
{ "error": "bad_input", "message": "Please enter your name and a valid email address." }
// 429
{ "error": "rate_limited", "message": "Too many tries. Please wait a few minutes." }
```

Rules:
- Name: 1 to 80 characters. Email: a normal address of up to 254 characters, stored in lower case.
- One user per email. Only the **first** sign-up gets the licence in the reply. A repeat only re-sends the email, so someone who knows a colleague's email can't take over their licence.
- Rate limit: 5 sign-ups per IP address per hour. The IP is kept in memory for the limit only and is never saved.

### 2.2 Licence check-in: `POST /den-license/v1/check`

This is **the same path and shapes the existing licence system uses**, so `CheckinClient` works unchanged.

```json
// request
{ "token": "eyJpZCI6Ij...", "machine": "3f9a...(32 hex)", "version": "2.4.0" }
// 200 valid
{ "valid": true, "revoked": false, "tools": "*", "name": "Priya Shah" }
// 200 not valid (reason: "unknown" | "revoked" | "machine")
{ "valid": false, "reason": "machine", "name": "Priya Shah" }
// 400
{ "valid": false, "reason": "bad_request" }
```

### 2.3 Usage upload: `POST /v1/usage`

Sent by `den_usage` about every 6 hours. If the server can't be reached, it simply tries again next time.

```json
// request: running totals since install (not changes), so a retry or a double-send does no harm
{
  "token": "eyJpZCI6Ij...",
  "machine": "3f9a...",
  "counts": [
    { "feature": "projects", "uses": 42, "last_used": "2026-10-25T09:14:00Z" },
    { "feature": "crm",      "uses": 7,  "last_used": "2026-10-24T16:02:00Z" }
  ]
}
// 200
{ "ok": true, "stored": 2 }
// 401: licence unknown, revoked, or on another computer
{ "ok": false, "reason": "revoked" }
// 400: anything that is not exactly the shape above
{ "ok": false, "reason": "bad_request" }
```

Strict checks, so nothing else can slip through:
- `feature` must be a short slug matching `^[a-z0-9][a-z0-9_:-]{0,59}$`. This is the same rule `den_usage` already uses. No spaces and no free text.
- `uses` must be a whole number from 0 to 10,000,000. `last_used` must be a UTC timestamp no later than now plus 1 day.
- At most 200 rows. Any other field in the body or in a row is **rejected (400)**, not ignored. If someone adds a field by mistake, they find out straight away.
- The server keeps the larger `uses` and the later `last_used`, so a reinstall does not wipe history.

### 2.4 Admin read (owner only)

Every admin call needs the header `Authorization: Bearer <ADMIN_KEY>`. The key is a long random secret held only on the server and by the owner. Wrong keys are rate-limited.

`GET /v1/admin/users`
```json
{
  "users": [
    {
      "id": 12,
      "name": "Priya Shah",
      "email": "priya@example.com",
      "joined_at": "2026-11-02T10:31:00Z",
      "last_used": "2026-11-20T09:14:00Z",
      "licence_status": "active",
      "top_features": [
        { "feature": "projects", "label": "Projects", "uses": 42 },
        { "feature": "crm",      "label": "CRM",      "uses": 7 },
        { "feature": "notes",    "label": "Notes",    "uses": 3 }
      ]
    }
  ]
}
```
- `last_used` is the latest `last_used` across that user's features.
- `licence_status` is one of `active`, `not_activated` (never checked in), `revoked` or `other_computer`.

`GET /v1/admin/users/{id}/features` returns every feature for one user:
`{ "features": [ { "feature", "label", "uses", "last_used" } ] }`

`POST /v1/admin/users/{id}/revoke` `{ "revoked": true }` → `{ "ok": true }`
`POST /v1/admin/users/{id}/reset-computer` → `{ "ok": true }` (lets the licence attach to a new computer)

`GET /admin` is a plain owner page in the dashboard's style. It asks for the admin key once and then shows the table above.

`GET /v1/health` → `{ "ok": true, "version": "1.0.0" }`, for uptime checks.

---

## 3. Licence flow: sign-up to working Den

No new licence system. Every step uses `modules/den_license/license.py` as it is today.

1. **One-time move of the signing key.** Copy the owner's existing licence key (Ed25519, now in the Mac Keychain) into the server's secret settings. Licences the server makes then match the **same public key** the owner's Den already uses. The server creates `LicenseManager(get, put, key_fn=<loads key from server secret>)`. `key_fn` was built to be swapped like this.
2. **One-time move of existing licences.** Copy the owner's current licence list (for example Palak Gupta's) into the server's licence store. Otherwise the server would answer `"unknown"` and those Dens would lock.
3. **Install.** The installer bakes in `central_url` and the **public key**. A fresh install has no `.git`, so the licence module runs in "install" mode. Its status is `none`, so work stays paused until sign-up.
4. **First open.** The dashboard asks `den-signup-state`. If sign-up isn't done, it shows the sign-up screen.
5. **Sign-up.** The `den_signup` module sends name and email to `POST /v1/signup`. The server saves the user and calls `manager.create(name, tools="*", max_offline_days=30, server_url=central_url)`. It emails the licence and returns it.
6. **Activate.** `den_signup` calls `den_license`'s `client.install(token, public_key, server_url)`. The **public key is the one baked into the install**, not the one in the reply. So a fake server can't hand out a licence the Den would accept. `install()` checks the signature and checks in right away. The check-in locks the licence to this computer, the queue un-pauses, and the Den works normally.
7. **Backup path.** If the reply was lost, or this is a reinstall, the screen offers "Paste the licence key from your email". That uses the same `install()` call.
8. **Daily use.** Every 6 hours (existing `check_hours`) the Den checks in with the central server. If it can't reach the server for 30 days, it locks. It never deletes anything (existing behaviour).

**Existing installs** that point at the owner's Mac (`http://100.72.208.3:8792`) switch over when their `den_license` module gets the new `central_url` setting. That is a module update, not a restart.

---

## 4. Usage-count data model (central server)

SQLite, one file. The server's whole database is these tables. Nothing else is stored.

```sql
CREATE TABLE users (
  id         INTEGER PRIMARY KEY,          -- internal row number, only to link the tables
  name       TEXT NOT NULL,                -- typed by the user at sign-up
  email      TEXT NOT NULL UNIQUE,         -- typed by the user at sign-up, lower case
  joined_at  TEXT NOT NULL,                -- UTC time of sign-up
  licence_id TEXT NOT NULL UNIQUE          -- random id, links the user to their licence
);

CREATE TABLE usage (
  user_id    INTEGER NOT NULL REFERENCES users(id),
  feature    TEXT NOT NULL,                -- e.g. "projects", "crm"
  uses       INTEGER NOT NULL,             -- number of times used
  last_used  TEXT NOT NULL,                -- UTC time it was last used
  PRIMARY KEY (user_id, feature)
);

CREATE TABLE kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);
-- holds the licence engine's own list (key "licenses"), through LicenseManager's get/put
```

What it holds:
- **Usage data:** feature name, number of uses, last-used time. Nothing more.
- **User data:** name, email, join date. The two ids exist only to link rows. They are random or counters and carry no content.
- **Licence store (`kv`):** the licence engine's existing record. It holds the licence id, name, tools, dates, a computer fingerprint (a one-way hash, not a serial number), revoked yes/no, last check-in and Den version. The server passes an empty IP to `manager.check()`, so **no IP address is stored**.

**Never stored or sent:** chats, files, project or client names, notes, email text, folder paths, time spent, IP addresses. Time spent is a deliberate cut. `den_usage` counts seconds today, but those **stay on the user's computer** and are not uploaded.

**How the Den makes the counts.** It reads its own `den_usage_daily` table: `uses` = the sum of `opens` per section. `den_usage` gets a small `den_usage_last(section, last_used)` table so it can send an exact time, not just the day. Opening the Den is sent as the feature `app_open`.

---

## 5. How the Den on a user's computer stores licence and sign-up state

Everything is kept in The Den's own database, through module state (`ctx.get_state` / `ctx.set_state`). No new DB columns and no browser storage, so clearing the browser changes nothing.

| What | Where | Contents |
|---|---|---|
| Licence | `den_license` state `license` (exists) | `token`, `public_key`, `server_url`, `first_seen`, `last_checkin`, `last_result` |
| Current licence decision | setting `den_license` (exists) | `status` (`ok`/`locked`/`none`), `reason`, `tools`, `offline_days`, `checked_at` |
| Sign-up | `den_signup` state `signup` (new) | `status` (`needed` → `sent` → `done`), `name`, `email`, `signed_up_at`, `last_error` |
| Upload progress | `den_usage` state `upload` (new) | `last_sent_at`, `last_error` |
| Exact last-used times | `den_usage_last` table (new, made by the module) | `section`, `last_used` |
| Central address and public key | `den_signup` `module.json` config defaults (set by the installer) | `central_url`, `public_key` |

**When the sign-up screen shows:** only on an install (no `.git`), and only while `signup.status` is not `done` **and** the licence status is `none`. After a successful activation it never shows again. If the app is closed halfway, it shows again next time. The owner's own Den never shows it.

---

## 6. Hosting options (owner to choose)

What the server needs:
- It must be **always on**. Sign-ups and check-ins can come at any time, so no "sleeps when idle" plans.
- It must have a **disk that keeps its files**, for the SQLite file.
- It needs HTTPS and room for a tiny Python program (about 256 to 512 MB of memory is plenty).

Prices are rough, from mid-2026. Check them on the provider's site before choosing.

| Option | Rough cost / month | Always on | Keeps files | Setup effort | Notes |
|---|---|---|---|---|---|
| Hetzner Cloud (smallest server) | ~€4–5 | Yes | Yes | Medium: a plain server we set up | Best value. EU and US locations. |
| DigitalOcean Droplet (smallest) | ~$4–6 | Yes | Yes | Medium | Simple dashboard, good guides. |
| AWS Lightsail (smallest) | ~$3.50–5 | Yes | Yes | Medium | Fixed price; Amazon SES email is close by. |
| Fly.io (small machine + volume) | ~$2–5 | Yes | Yes (volume) | Low to medium | Deploys from the repo; HTTPS built in. |
| Railway (Hobby) | ~$5 | Yes | Yes (volume) | Low | Easiest deploy; usage-based above $5. |
| Render (Starter + disk) | ~$7–8 | Yes | Yes (paid disk) | Low | The free plan sleeps and wipes files, so it won't do. |
| Oracle Cloud "Always Free" | $0 | Yes | Yes | High | Free, but sign-up and setup are fiddly. |
| *Owner's suggestions* | | | | | *to add* |

**Email service** (picked separately, same rule: the owner chooses). The server sends mail through standard **SMTP**, which uses Python's built-in `smtplib`. Every service below supports it, so changing service later means changing 4 settings, not code.

| Email service | Free allowance (rough) | After that |
|---|---|---|
| Resend | ~3,000 / month | ~$20 / month |
| Brevo | ~300 / day | ~$9+ / month |
| Amazon SES | none to small | ~$0.10 per 1,000 |
| Postmark | ~100 / month | ~$15 / month |

At a few emails per colleague, any free allowance is enough. Sending needs the owner's own domain to be set up with the service (two or three DNS records), so the emails don't land in spam.

---

## Open decisions

1. **Host and email service:** from the owner's suggestions.
2. **Which emails may sign up:** anyone, or only the office's email domain (a server setting).
3. **Server address:** a subdomain of the owner's domain, for example `den.<owner-domain>`. It is baked into installers, so pick it before the first release.

## Ready to build

FastAPI, uvicorn, cryptography, sqlite3 and smtplib are **already installed** in The Den's Python setup (`.venv`). The central server needs **no new packages**. The `server/` folder is created when the "Build the Central Server" phase starts.

---

## Build decisions (Build the Den Features phase, 2026-11-25)

Written before any code, after reading `docs/MODULES.md`, `docs/API_CONTRACT.md` and every module in `modules/`.

**Result: no core edit is needed, so no Den restart.** Everything below is a new module, a module reload, or a page file in `static/den/` (read fresh on every load).

### What already exists, and what we reuse

| Existing module | Covers already | Used for |
|---|---|---|
| `den_license` | Licence signing check (`verify_token`), install (`CheckinClient.install`), check-in to `POST /den-license/v1/check` every 6 h, pauses the queue while the status is `none` or `locked`, `install` vs `source` mode (no `.git` = install). | **Activation, unchanged path.** The central server speaks the same protocol, and licences it issues carry `server_url` = central, so new installs check in with it without any change. Gets two small additions (below). |
| `den_usage` | Counts section opens and seconds per day in its own `den_usage_daily` table, fed by `den.js` (`den-usage-track`). Section slugs already follow the server's rule `^[a-z0-9][a-z0-9_:-]{0,59}$`. | **Usage counting.** Gets a background upload thread (below). `den.js` needs no change. |
| `ui_errors` | Stores dashboard errors locally. | Not used. It never leaves the computer, and must stay that way. |
| `den_collab` | Project and chat sharing between Dens. | Not used. It is a separate feature, and "take-over" and "middle server" are out of scope. |
| `den_analytics` | The owner's own-Den analytics page. | Not used. It is local only. The admin view is about other people's Dens. |
| `den_updates` | Signed updates from the owner's Mac. | Not touched in this phase. |
| `server/admin/index.html` | The owner page on the central server. | The Den admin page shows the same data, read from the same admin API. |
| `DenHome.dc.html` `gateVals()` | The full-screen "Create your login" / "Sign in" gate. | The sign-up screen is a second gate built the same way, so it looks and behaves like the rest of the Den. |

### Modules and files

**1. New module `modules/den_signup/`** (install mode only; on the owner's Den it registers just `den-signup-state`, which always answers "not needed")
- `module.json`: version 1.0.0, `"requires": {"den_license": ">=1.0"}`, config `central_url` (string) and `public_key` (string), both empty by default. The installer build writes the real values into these defaults (installer phase). If either is empty, the screen says "This copy of the Den isn't set up for sign-up" and nothing is sent.
- `module.py`, commands (`POST /modules/commands/<name>`):
  - `den-signup-state` → `{show, status, name, email, last_error}`. `show` is true only when: install mode, `signup.status` is not `done`, and the licence status is `none`.
  - `den-signup` `{name, email}` → checks the fields with the same rules as the server, then calls `POST {central_url}/v1/signup` (urllib, 30 s timeout). On `201` it calls `ctx.dependency("den_license").client.install(token, <baked public_key>, central_url)`, runs a check-in, and sets `signup.status = done`. The public key in the reply is ignored, as the contract says. On `200 exists` it returns "check your email" and moves the screen to the paste step. On `400`, `403`, `429` or `500` it passes the server's `message` straight through. If the server can't be reached, it says "We couldn't reach the sign-up server. Check your internet and try again."
  - `den-signup-paste` `{token}` → the backup path: the same `install()` call with the baked public key and `central_url`. A bad token gives "That licence key isn't right. Copy it again from the email."
- State: `ctx.get_state("signup")` = `{status: needed|sent|done, name, email, signed_up_at, last_error}`. No new DB column.
- `tests/test_den_signup.py`: loads the file with a fake `ctx` and a fake `den_license` and a stub HTTP server. Covers 201, 200 exists, errors, offline, the paste path, and that a token signed by a different key is refused.

**2. Page work for sign-up (`static/den/DenHome.dc.html`, no restart)**
- A `signupVals()` gate next to `gateVals()`. After the login gate is passed, it asks `den-signup-state` once. If `show` is true, it covers the page with the sign-up card: title, one line of text, **Name**, **Email**, one **Get my licence** button, and a "What we collect" line ("Your name, your email, and how often each part of the Den is used. Never your chats, files or work."). After `exists`, it shows the paste box. After success it shows "You're all set" and the Den opens normally.
- Copy comes from `docs/COPY_SHAREABLE.md`, and the look from `docs/DESIGN_SHAREABLE.md` and the /dashboard design.
- Order on a fresh install: create the login first (the existing gate), then sign up. That is because module commands need the user to be signed in.

**3. Changed module `modules/den_license/`** (version 1.1.0, reload)
- New public method `identity()` → `{token, machine, server_url, status}` from `self.client` and `lic.machine_id()`. This lets `den_usage` upload without reading another module's private state.
- New optional config `central_url` (default empty = behaviour exactly as today). When set on an install, `start()` rewrites a stored licence's `server_url` to it once. That moves **existing** licence holders (e.g. the `dist/Palak-Gupta/` licence) from the owner's Mac to the central server with a config change, not a reinstall. It works because `server_url` in the stored state is not part of the signature check, but **only after their licences are copied into the central store** (plan section 3, step 2), or they'd get `unknown` and lock. The owner does this step by hand, later.
- `license.py` is **not changed**. The server keeps a byte-equal copy, and a test enforces it.

**4. Changed module `modules/den_usage/`** (version 1.1.0, reload)
- `"optional": {"den_license": ">=1.1"}`.
- New table `den_usage_last(section TEXT PRIMARY KEY, last_used TEXT)`, made in `_ensure_table()` like the existing one. `track()` updates it for every section with `opens > 0`, and for `app_open` when `new_session` is true.
- An upload thread started in `start()` and stopped and joined in `stop()`. It runs only on an install whose licence status is `ok`. About every 6 hours (config `upload_hours`, default 6), it sends `POST {server_url}/v1/usage` with `{token, machine, counts}`. `counts` = running totals since install: `uses` = SUM(opens) per section from `den_usage_daily`, sessions sent as `app_open`, `last_used` from `den_usage_last`, at most 200 rows, exact contract shape. **Seconds are never sent.** It records `ctx.set_state("upload", {last_sent_at, last_error})`. If offline it waits for the next turn. On `401` it stops until the licence changes.
- New command `den-usage-sent` → the exact last body sent, so the user (and we, in testing) can see nothing else leaves the computer.
- Tests in `tests/test_den_usage_upload.py`: the body exactly matches the contract keys, no seconds, the 200-row cap, and that the owner's Den never uploads.

**5. New module `modules/den_admin/`** (owner's Den only; on an install it registers nothing)
- `module.json`: config `central_url` (string, empty default).
- The admin key is **not** put in config or `module.json`. It goes in the Keychain through the already-loaded `assistant.token_store` (account `den-central-admin-key`), the same way `den_license` keeps its signing key. A `ctx.secret` env var was rejected because adding a new env var to the launchd plist needs a restart.
- Commands: `den-admin-connect {central_url, key}` (saves both, then tests them with `GET /v1/admin/users`), `den-admin-users` (proxies `GET /v1/admin/users`), `den-admin-user {id}` (proxies `/v1/admin/users/{id}/features`), `den-admin-revoke {id, revoked}`, `den-admin-reset-computer {id}`, `den-admin-email-failures`. The key never goes to the browser.
- Page `static/den/DenAdmin.dc.html`: a table of name, email, joined, last used, top 3 features and licence status. Click a row to see all of that user's features plus Revoke and Reset computer. If not connected, it shows a small "Connect to the central server" form. A menu entry **People using the Den** goes under the owner's Analytics group in `DenHome.dc.html` (the `BUILT` / `PAGE_IDS` lists plus one `dc-import`), shown only on the owner's Den (`den-license-info` kind = `source`).
- Tests: fake `ctx` plus a stub server. The key is sent only as `Authorization: Bearer`, and errors come back as plain words.

### Build order
1. `den_license` 1.1 (`identity()`, `central_url`), reload.
2. `den_signup` module plus tests, rescan.
3. Sign-up gate in `DenHome.dc.html`.
4. `den_usage` 1.1 upload plus tests, reload.
5. `den_admin` module plus `DenAdmin.dc.html`, rescan.
6. End to end on this Mac: run `server/` locally on `http://127.0.0.1:8800`, then a fake install folder (no `.git`) that signs up, activates, uploads counts and shows up in the admin page.

After each module change: rescan or reload, then check `GET /modules/<name>` shows `"status": "running"`.

### Core edits

**None needed.** Considered and rejected:

| Idea | File | Why not |
|---|---|---|
| A helper in core to fetch the licence for usage upload | `db.py` / `api.py` | `den_license.identity()` via `ctx.dependency` does it with no restart. |
| A new HTTP route for sign-up | `api.py` | The existing `POST /modules/commands/<name>` already carries it. |
| Hard licence gate at startup, tool limits inside a run | `main.py`, `worker.py` | Still deferred (section 1). The module already pauses work without a licence. |
| Admin key as an env secret | launchd plist | Changing the plist needs a restart. The Keychain via `token_store` does not. |

If building turns up something only a core file can do, the work stops and the owner is told first, with the reason, because it would need a Den restart.

### Account emails (welcome and licence): sent by the central server, not the Den

Decided 2026-11-25. **No Den-side email events were added** (no entries in
`email_templates.EVENTS`, no module). The central server stays the only sender of account emails.

Adding the `EVENTS` entries in a module's `initialize()` would itself need no core edit. But the
entries would never reach the colleague, and making them do so **would need a core edit**:

1. **The Den's mailer can only write to one fixed address.** `mailer.send(event, **fields)` always
   sends to `mailer.recipient()`, which is the setting `email_to`. If that is empty it uses the
   built-in `DEFAULT_TO`, the owner's own address. A welcome email to the colleague needs a
   different address for each email. That means changing `send()` / `_deliver()` in `mailer.py`,
   a core file that only loads at startup, so it needs a **Den restart**.
   (`approval_reminder` gets round this by calling `GmailProvider` itself, but point 2 still applies.)
2. **A colleague's Den has no way to send mail.** The Den sends through a Google account connected
   under Personal > Connections (`mailer.configured()`). A fresh install has none, and a colleague
   should not have to connect Google before they even have a licence. So on a colleague's Den,
   `mailer.send` returns `False` and nothing goes out.
3. **The owner's Den is not part of sign-up.** Sign-up goes straight from the colleague's Den to the
   central server (`POST /v1/signup`). The owner's Den never sees it, so it can't send the email
   either. Only the central server has the licence at the moment it is made.
4. **The copy says so.** `docs/COPY_SHAREABLE.md` section 2 says one email does both jobs (welcome
   and licence), sent from "The Den" with the subject "Your Den licence", at the moment of sign-up.
   A second email from the Den would be a duplicate with a different sender.

**What is already in place on the central server** (`server/mail.py`, `server/templates/`):
- The welcome and licence email, word for word from COPY section 2.1 (plain text) and 2.2 (HTML),
  with From name "The Den", subject "Your Den licence" and the preview line.
- The "sent again" version (COPY 2.3) when the same email signs up twice.
- Sending through any SMTP service set by environment variables (`MAIL_MODE`, `SMTP_*`,
  `MAIL_FROM`, `MAIL_REPLY_TO`). No secrets in code. Temporary failures are retried, and failed
  sends are listed for the owner (`den-admin-email-failures`).
- On/off switch: not needed for this email. Without it the colleague can't get their licence.
  If later account emails need a switch, it belongs on the server as an environment setting.

Later account emails (licence switched off, moved to a new computer, and so on) are out of scope for
now (brief: "other account emails assumed to be later"). They go in `server/mail.py` the same way.

### Things to watch (not blockers)
- **A colleague's Den would email the owner.** `mailer.DEFAULT_TO` is the owner's address. If a
  colleague ever connects their own Google account, their Den's restart and project emails
  (project names and folder paths) would go to the owner's inbox unless `email_to` is set. That
  clashes with "never sends work content". Not part of this task. The fix needs no core edit:
  the installer build (Installers phase) or `signup_license` should set `email_to` to the
  colleague's own sign-up email on install mode. **Owner to decide.**
- `machine_id()` uses the computer name. If a Windows user renames their PC, the licence will look like it is on "another computer" and the owner resets it in the admin page. This is known and accepted for now.
- `assistant.token_store` uses the Mac Keychain. `den_admin` runs only on the owner's Mac, so that's fine. Installs never touch it.
- Writing `central_url` and `public_key` into `den_signup/module.json` belongs to the **Installers and Release Prep** phase, not this one. For local testing we set them with `PATCH /modules/den_signup/config`.
