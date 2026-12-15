# The Den Central Server

A small, separate program that takes sign-ups, emails licences, answers licence check-ins and stores usage **counts**. The Den never imports it. It runs on its own, locally first and on a cheap cloud host later.

- **The exact API is in `docs/API_CONTRACT.md`.** That file is the rule. This README does not repeat the request and reply shapes.
- Why it is built this way: `docs/SHAREABLE_PLAN.md` and `docs/plan.md`.
- Status: **built and tested locally (2026-10-26).** 74 tests pass. Nothing is deployed yet; the host is chosen later.

## Stack

| Part | Choice | Why |
|---|---|---|
| Language | Python 3.9 or newer | Same as The Den. |
| Web framework | FastAPI, run by uvicorn | Already used by The Den. |
| Database | SQLite, one file | Enough for hundreds of users. Moves to Postgres only if outgrown. |
| Email | A swappable sender: `console` (default, prints to the log), `file`, or `smtp` through Python's `smtplib` | Every mail service supports SMTP. Changing service = changing settings, not code. |
| Licences | `license.py`, copied from `modules/den_license/` unchanged | One licence system, not two. |
| Packages | `fastapi`, `uvicorn`, `cryptography` (see `requirements.txt`) | All already in the Den's `.venv`. Tests need nothing extra. |

**Run it as one process (one uvicorn worker).** The licence engine keeps its lock in memory, so two workers could write over each other.

## Folder structure

```
server/
  README.md            this file
  requirements.txt     the 3 packages above
  .env.example         every setting, with no real secrets (copy to .env)
  app.py               FastAPI app: the endpoints in docs/API_CONTRACT.md, input checks, rate limits
  config.py            reads settings from the environment (see "Settings")
  db.py                opens the SQLite file, creates the tables, small helper functions
  licensing.py         builds the LicenseManager on the kv table; make / rebuild a licence token;
                       revoke and reset-computer helpers
  license.py           COPY of modules/den_license/license.py. Never edit it here.
  mail.py              fills in the templates; console / file / SMTP senders; retries on temporary failures
  features.py          friendly labels for feature names (projects -> "Projects")
  templates/
    welcome_licence.txt    plain-text email: welcome + licence key + install tips
    welcome_licence.html   the same, styled
  admin/
    index.html         the owner's page at GET /admin (one file, no build step)
  tools/
    make_key.py        prints a THROWAWAY signing key, for local testing only
    sync_license.py    copies license.py from the Den; used before a deploy
    backup.py          copies the SQLite file to a dated backup (keeps 30)
    (import_key.py and import_licences.py, for moving the owner's real key and licence list,
     are written in the deploy phase, when the host is known.)
  data/                the SQLite file and backups. Created at run time. Not in git.
  tests/
    helpers.py         a fresh server per test + a tiny in-process client (no network needed)
    test_signup.py     sign-up, repeat sign-up, bad input, rate limit, email failure, email words
    test_checkin.py    valid / unknown / revoked / other computer / bad request, plus the Den's
                       real CheckinClient talking to a real running server
    test_usage.py      strict checks, keep-the-larger, no extra fields, no content
    test_admin.py      key required, list, features, revoke, reset-computer
    test_license_copy.py  server/license.py equals modules/den_license/license.py
    test_privacy.py    nothing outside the tables below is ever stored
    test_contract.py   404/405/413, no-store, health, 500 wording, admin page, settings
    test_mail.py       senders, retry vs give up, time limit, failed sends recorded and shown to the owner
```


Sign-ups wait for the owner's approval (setting `REQUIRE_APPROVAL`, on by default). The owner approves in the Den's **Colleagues** page, and chooses per person which modules and updates they get. Details: `docs/API_CONTRACT.md` section 8.

## Endpoints (summary)

Full detail: `docs/API_CONTRACT.md`.

| Method and path | Who calls it | Needs |
|---|---|---|
| `POST /v1/signup` | The Den's sign-up screen | nothing |
| `POST /den-license/v1/check` | The Den's licence check-in (every 6 h) | a valid licence token |
| `POST /v1/usage` | The Den's usage upload (about every 6 h) | a valid licence token |
| `GET /v1/admin/users` | Owner's page | admin key |
| `GET /v1/admin/users/{id}` | Owner's page (person drawer) | admin key |
| `GET /v1/admin/users/{id}/features` | Owner's page | admin key |
| `POST /v1/signup/status` | A Den waiting for approval (holds a secret) | its `request_id` |
| `POST /v1/admin/users/{id}/approve`, `/reject`, `/access` | Owner's Colleagues page in the Den | admin key |
| `POST /v1/admin/users/{id}/revoke` | Owner's page | admin key |
| `POST /v1/admin/users/{id}/reset-computer` | Owner's page | admin key |
| `GET /v1/admin/email-failures` | Owner's page | admin key |
| `GET /admin` | Owner (in a browser) | nothing to load; asks for the key |
| `GET /v1/health` | Uptime checks | nothing |

## Database

SQLite file at `DEN_DB_PATH`. These four tables are the **whole** database:

```sql
CREATE TABLE users (
  id         INTEGER PRIMARY KEY,
  name       TEXT NOT NULL,
  email      TEXT NOT NULL UNIQUE,      -- lower case
  joined_at  TEXT NOT NULL,             -- UTC, YYYY-MM-DDTHH:MM:SSZ
  licence_id TEXT NOT NULL UNIQUE       -- the licence engine's random id
);
CREATE TABLE usage (
  user_id    INTEGER NOT NULL REFERENCES users(id),
  feature    TEXT NOT NULL,
  uses       INTEGER NOT NULL,
  last_used  TEXT NOT NULL,
  PRIMARY KEY (user_id, feature)
);
CREATE TABLE mail_failures (            -- licence emails that didn't go out, for the owner
  id          INTEGER PRIMARY KEY,
  user_id     INTEGER NOT NULL REFERENCES users(id),
  kind        TEXT NOT NULL,            -- welcome_licence | licence_again
  reason      TEXT NOT NULL,            -- a short code from mail.REASONS, never the mail service's words
  attempts    INTEGER NOT NULL,
  failed_at   TEXT NOT NULL,
  resolved_at TEXT                      -- set when a later email to the same person goes out
);
CREATE TABLE kv (key TEXT PRIMARY KEY, value TEXT NOT NULL);   -- licence list as JSON, key "licenses"
```

Tests must prove no other table or column exists and that no IP address, path or free text is stored.

## Settings

All come from environment variables (a `.env` file is read for local runs). `.env.example` lists them with fake values. **Real secrets are never committed** (`server/.env` and `server/data/` are in `.gitignore`).

| Variable | Required | Meaning | Default |
|---|---|---|---|
| `DEN_PUBLIC_URL` | yes | The server's public address, written into every licence. No trailing slash. | `http://127.0.0.1:8800` |
| `DEN_SIGNING_KEY` | yes | The licence signing key, 64 hex characters (raw Ed25519 private key). | none; the server refuses to start without it |
| `ADMIN_KEY` | yes for admin | Long random secret for admin calls. If empty, admin returns 401. | none |
| `DEN_DB_PATH` | no | The SQLite file. | `server/data/den_central.db` |
| `DEN_HOST` / `DEN_PORT` | no | Where it listens. | `127.0.0.1` / `8800` |
| `ALLOWED_EMAIL_DOMAINS` | no | Comma-separated. If set, only these email domains may sign up. | empty (anyone) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD` | for real mail | The mail service's SMTP details. | none |
| `MAIL_FROM` | for real mail | Sender, for example `The Den <den@yourdomain>`. | none |
| `MAIL_MODE` | no | `console` prints each email to the log. `file` writes each email to `server/data/outbox/`. `smtp` really sends. | `console` |
| `MAIL_OUTBOX` | no | Where `file` mode writes emails. | `data/outbox` next to the database |
| `SMTP_SECURITY` | no | `starttls` (port 587), `ssl` (port 465) or `none`. | `starttls` |
| `SMTP_TIMEOUT` | no | Seconds to wait for the mail service on each try (1 to 60). | `10` |
| `MAIL_ATTEMPTS` | no | Tries in all for one email, on temporary failures (1 to 10). | `3` |
| `MAIL_RETRY_DELAY` | no | Seconds before the 2nd try; doubles after that (0 to 60). | `2` |
| `MAIL_REPLY_TO` | no | Where replies to the licence email go (the email says "Reply to this email"). | none |
| `OWNER_NAME` | no | Fills "Need help? ... ask <name>." in the email. | "the person who shared The Den with you" |
| `FORWARDED_ALLOW_IPS` | on a host | The host's proxy address, so rate limits see each visitor's real address. | `127.0.0.1` |

The whole server runs locally with no mail account: by default (`console`) each licence email is
printed in full to the server's log. The server prints a warning at start-up whenever it is not
really sending email.

## Email: retries and failed sends

- **Temporary** failures are tried again: the mail service is busy (a `4xx` reply), the connection
  drops, times out or is refused. Waits are `MAIL_RETRY_DELAY`, then double (2 s, 4 s, ...).
- **Permanent** failures are not: wrong username or password, address refused (`5xx`), sender not
  allowed, bad certificate.
- All tries for one email stop after **20 seconds**, because the sign-up screen gives up after 30.
- If the email still didn't go out, the sign-up reply says `"email_sent": false` (the licence is
  still saved and returned), and a row goes into `mail_failures`. The owner sees them at
  `GET /v1/admin/email-failures`, with plain words for each reason. When a later email to the same
  person goes out (they sign up again), their earlier failures are marked settled.

## Run locally

```bash
cd server
cp .env.example .env                          # then fill in DEN_SIGNING_KEY and ADMIN_KEY
../.venv/bin/python tools/make_key.py         # a throwaway key for DEN_SIGNING_KEY
../.venv/bin/python app.py                    # http://127.0.0.1:8800, owner page at /admin
```

Use `python app.py`, not `uvicorn app:app` directly: it runs one worker and turns off uvicorn's
access log, which would otherwise write every visitor's IP address. With `MAIL_MODE=file` the
licence emails land in `data/outbox/` as `.eml` files you can open in Mail.

For local testing use a **throwaway** signing key, never the owner's real one.

## Tests

Run them from the `server/` folder with the Den's Python (nothing extra to install, no network, no mail account):

```bash
cd server
../.venv/bin/python -m unittest discover -s tests -t .      # 74 tests, about 2 seconds
```

One file only: `../.venv/bin/python -m unittest tests.test_usage`. Add `-v` to see each test's name.

Every test gets its own fresh server, in its own temp folder, with a throwaway signing key and a fake mailer. Nothing touches `data/` or a real mail service.

Where each required case is tested:

| Case | Test |
|---|---|
| Sign-up success | `test_signup.SignupTest.test_new_user_gets_a_working_licence_and_one_email` |
| Duplicate email (same licence re-sent, no second user) | `test_signup.SignupTest.test_repeat_signup_resends_the_same_licence_by_email_only` |
| Bad email or name | `test_signup.SignupTest.test_bad_input_is_refused`, `test_not_json_is_refused` |
| Usage upload accepted | `test_usage.UsageTest.test_stores_counts`, `test_keeps_the_larger_count_and_the_later_time` |
| Usage with extra fields (`content`, `chat`, files...) refused, nothing stored | `test_usage.UsageTest.test_work_content_is_refused_and_never_stored`, `test_rejects_anything_but_the_exact_shape` |
| Every admin call needs the admin key | `test_admin.AdminTest.test_every_admin_call_needs_the_key_and_changes_nothing_without_it`, `test_key_required`, `NoAdminKeyTest`, `test_mail.FailureRecordTest.test_needs_the_admin_key` |
| Rate limits | sign-up: `test_signup...test_rate_limit_five_per_ip_per_hour`, `test_resending_to_one_address_is_limited`; usage: `test_usage...test_rate_limited_per_licence`, `test_rate_limited_per_ip`; check-in: `test_checkin...test_rate_limit_after_30_bad_requests`; admin: `test_admin...test_lockout_after_ten_wrong_keys` |
| Email failure recorded | `test_mail.FailureRecordTest` (recorded, shown to the owner, settled by a later send), `test_signup...test_email_failure_still_saves_and_returns_the_licence`, `test_signup.SmtpFailureTest` |

## Licence key: how it is made and checked

The server reuses the Den's existing licence system, exactly as it is.

**Made.** At sign-up, the server builds `LicenseManager(get, put, key_fn)`. `get` and `put` read and write the `kv` table. `key_fn` returns the key from `DEN_SIGNING_KEY`. `manager.create(name, tools="*", max_offline_days=30, server_url=DEN_PUBLIC_URL)` picks a random id, signs the fields (`id, name, tools, issued_at, expires_at, max_offline_days, server_url, nonce`) with Ed25519, and returns one base64 token. The token is emailed and returned in the sign-up reply. Because signing is deterministic, the server can rebuild the same token later from the stored record, which is how a repeat sign-up gets its licence re-sent by email.

**Checked.** On the Den, `CheckinClient.install` verifies the signature against the **public key baked into the installer**, then checks in. On the server, `/den-license/v1/check` and `/v1/usage` verify the signature with the server's public key, look the licence up, refuse revoked ones, and lock to the first computer that checks in. If the Den cannot reach the server for 30 days it pauses. It never deletes anything.

**The one thing to be careful about.** The owner's existing signing key (now in the Mac Keychain) must be **moved** to the server (`tools/import_key.py`), not replaced. A new key means a new public key, and every licence already handed out (for example Palak Gupta's) would stop working. The owner's current licence list is moved the same way (`tools/import_licences.py`). Both are done by the owner, once, at deploy time. This phase does neither.

## Rate limits (memory only, reset on restart)

| What | Limit |
|---|---|
| Sign-up | 5 per IP per hour (contract). Plus: the licence is re-sent to one address at most 3 times an hour, so nobody can flood a colleague's inbox. |
| Licence check-in | 30 bad requests per IP in 10 minutes locks that IP out for 10 minutes (contract). |
| Usage | 20 uploads per licence per hour, and 300 per IP in 10 minutes (high, because a whole office shares one IP). |
| Admin | 10 wrong keys per IP in 10 minutes locks that IP out for 10 minutes (contract). |

**Office note:** everyone in one office usually reaches the internet through the same address. The
5-per-hour sign-up limit is per address, so if more than 5 colleagues sign up within the same hour
from the office, the 6th sees "Too many tries. Please wait a few minutes." Fine for 2 or 3 testers;
for the wider launch, either stagger it or raise the number in `app.py`.

## Privacy rules the code must keep

- Store only what is in the four tables. No chats, files, project or client names, notes, paths, seconds spent or IP addresses.
- Usage `feature` names must match `^[a-z0-9][a-z0-9_:-]{0,59}$`. No free text.
- Never write a name, email or licence token into a log line. (Only exception: `MAIL_MODE=console`, whose whole job is to show the email in the log. Use it on your own computer, never on a host.)
- Rate-limit counters live in memory only.

## Deploying later

Not done in this phase. The host is chosen by the owner (options in `docs/SHAREABLE_PLAN.md` section 6). Whatever is chosen needs: always on, a disk that keeps files (for `data/`), HTTPS, and about 256 to 512 MB of memory. Back up `data/den_central.db` daily with `tools/backup.py`.
