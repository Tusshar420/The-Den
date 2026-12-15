# The Den Central Server: API Contract

Version **1.0**. Written 2026-10-25. This is the one file the server code, the Den modules (`den_signup`, `den_usage`, `den_license`) and the tests all follow. If code and this file disagree, fix the code, or change this file first and tell the others. Background and reasons: `docs/SHAREABLE_PLAN.md`. Server layout: `server/README.md`.

## 0. Rules for every endpoint

- **HTTPS only** in production. Local testing may use plain `http://127.0.0.1:8800`.
- **Bodies are JSON**, UTF-8, sent with `Content-Type: application/json`. Replies are JSON with `Cache-Control: no-store`.
- **Body limit: 64 KB.** A bigger body gets `413` and `{"error":"too_large","message":"..."}`.
- **Unknown paths:** `404` `{"error":"not_found"}`. **Wrong method:** `405` `{"error":"method_not_allowed"}`.
- **Strict input.** Every request body is checked against the exact shape below. A missing field, a wrong type or an **extra field** gives `400`. Nothing is silently ignored.
- **Times** are UTC, text, format `YYYY-MM-DDTHH:MM:SSZ` (no fractions). Example `2026-10-25T09:14:00Z`.
- **No IP address is ever saved.** IPs are used in memory only, for rate limits.
- **Error shapes differ by endpoint family, on purpose.** Each family keeps the shape its caller already understands:

| Family | Error shape |
|---|---|
| `/v1/signup`, `/v1/admin/*`, `/v1/health`, generic errors | `{"error": "<code>", "message": "<plain words>"}` |
| `/den-license/v1/check` (the existing licence protocol) | `{"valid": false, "reason": "<code>"}` |
| `/v1/usage` | `{"ok": false, "reason": "<code>"}` |

- `message` is plain, friendly wording, safe to show to the user as it is.

## 1. `POST /v1/signup`

Called by the Den's sign-up screen through the `den_signup` module.

Request:

```json
{ "name": "Priya Shah", "email": "priya@example.com" }
```

| Field | Type | Rule |
|---|---|---|
| `name` | string | Spaces tidied. 1 to 80 characters after tidying. |
| `email` | string | Trimmed, stored lower case. Max 254 characters. Must look like `x@y.z` (one `@`, a dot in the part after it, no spaces). |

Replies:

| Code | When | Body |
|---|---|---|
| `201` | New user. | `{"status":"created","licence":{"token":"...","public_key":"<base64>","server_url":"https://..."},"email_sent":true}` |
| `200` | Email already signed up. **No licence in the reply.** The licence is only re-sent by email. | `{"status":"exists","email_sent":true,"message":"You're already signed up. We've emailed your licence again."}` |
| `400` | Bad input. | `{"error":"bad_input","message":"Please enter your name and a valid email address."}` |
| `403` | Email domain not allowed (only when the server setting `ALLOWED_EMAIL_DOMAINS` is set). | `{"error":"domain_not_allowed","message":"Sign-up is only open to <domains> email addresses."}` |
| `429` | More than 5 sign-ups from one IP in an hour, or the licence was already re-sent to this email 3 times in the last hour. | `{"error":"rate_limited","message":"Too many tries. Please wait a few minutes."}` |
| `500` | Server fault. | `{"error":"server_error","message":"Something went wrong on our side. Please try again in a few minutes."}` |

Behaviour:
- The user row and licence are saved **before** the email is tried. If the mail service fails, the reply is still `201`/`200` with `"email_sent": false`, and the Den uses the licence in the reply (201) or the paste box (200). A failed email is logged on the server (no addresses in the log line) and recorded for the owner (4.6).
- Temporary mail failures are retried, but all tries stop within 20 seconds, so the reply comes well inside the sign-up screen's 30-second limit.
- Licence: `LicenseManager.create(name, tools="*", expires_days=None, max_offline_days=365, server_url=<DEN_PUBLIC_URL>)`.
- On `200 exists` the server rebuilds the same token from the stored licence record (signing is deterministic) and emails it. It never returns it.
- Two emails go out on `201`: **welcome** and **licence** (may be one message with both parts; see `server/README.md`).
- `licence.public_key` is informational. The Den uses the public key **baked into the install**, never the one in the reply.

## 2. `POST /den-license/v1/check`

The **existing** Den licence check-in. Same path and shapes as `modules/den_license/license.py` (`API = "/den-license/v1"`, `CheckinClient.checkin`). Do not change them.

Request:

```json
{ "token": "eyJpZCI6Ij...", "machine": "3f9a1c...(32 hex)", "version": "2.4.0" }
```

| Code | Body |
|---|---|
| `200` valid | `{"valid":true,"revoked":false,"tools":"*","name":"Priya Shah"}` |
| `200` not valid | `{"valid":false,"reason":"unknown"}` (licence id not on file) |
| | `{"valid":false,"reason":"revoked","name":"..."}` |
| | `{"valid":false,"reason":"machine","name":"..."}` (licence is tied to a different computer) |
| `400` | `{"valid":false,"reason":"bad_request"}` (body unreadable, or token not signed by our key) |
| `429` | `{"valid":false,"reason":"rate_limited"}` (30 bad requests per IP in 10 minutes) |
| `413` | `{"valid":false,"reason":"too_large"}` (body over 64 KB; counts as a bad request) |

The first machine to check in is locked in. The server passes `ip=""` to `manager.check(...)`, so no IP is stored.

## 3. `POST /v1/usage`

Sent by the `usage_counts` module (it reads section opens from `den_usage`) every `interval_minutes` (default 360 = 6 hours).

Request:

```json
{
  "token": "eyJpZCI6Ij...",
  "machine": "3f9a1c...",
  "counts": [
    { "feature": "projects", "uses": 42, "last_used": "2026-10-25T09:14:00Z" },
    { "feature": "app_open", "uses": 7,  "last_used": "2026-10-24T16:02:00Z" }
  ]
}
```

| Field | Type | Rule |
|---|---|---|
| `token` | string | A licence token signed by our key. |
| `machine` | string | 1 to 64 characters. Must match the machine the licence is locked to (or the licence is not locked yet). |
| `counts` | array | 0 to 200 rows. |
| `counts[].feature` | string | Matches `^[a-z0-9][a-z0-9_:-]{0,59}$`. |
| `counts[].uses` | integer | 0 to 10,000,000. Booleans and decimals are rejected. These are **running totals since install**, not changes. |
| `counts[].last_used` | string | UTC time, not later than now + 1 day. |

No other fields are allowed, at the top or in a row. Duplicate `feature` values in one request give `400`.

| Code | Body |
|---|---|
| `200` | `{"ok":true,"stored":2}` (`stored` = number of rows saved or updated) |
| `400` | `{"ok":false,"reason":"bad_request"}` |
| `401` | `{"ok":false,"reason":"unknown"}`, `"revoked"` or `"machine"` |
| `413` | `{"ok":false,"reason":"too_large"}` |
| `429` | `{"ok":false,"reason":"rate_limited"}` (more than 20 uploads for one licence in an hour, or 300 from one IP in 10 minutes) |

Behaviour:
- Per feature the server keeps the **larger** `uses` and the **later** `last_used`. A repeat or a reinstall never lowers a number.
- Usage does **not** lock a licence to a machine. Only `/den-license/v1/check` does that.
- Never sent and never stored: chats, files, names of projects or clients, notes, paths, seconds spent, anything typed by a person.

## 4. Admin (owner only)

Every admin call needs `Authorization: Bearer <ADMIN_KEY>`. The key is compared in constant time. Missing or wrong key: `401` `{"error":"unauthorized","message":"Admin key missing or wrong."}`. 10 wrong keys from one IP in 10 minutes gives `429` `{"error":"rate_limited",...}` for the next 10 minutes. If `ADMIN_KEY` is not set on the server, **all admin calls return `401`**.

### 4.1 `GET /v1/admin/users`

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
        { "feature": "crm",      "label": "CRM",      "uses": 7 }
      ]
    }
  ]
}
```

- Newest `joined_at` first.
- `last_used`: the latest `last_used` across the user's features, or `null` if no counts yet.
- `top_features`: up to 3, highest `uses` first (ties: feature name A to Z). `app_open` is left out of this list (it is shown in the full list). `[]` if none.
- `label`: a friendly name from a table in the server. For an unknown slug it is the slug with `_` and `-` turned into spaces and the first letter capitalised.
- Extra optional fields (section 7): each user also has `feature_count` and `total_uses` (both leave out `app_open`), and the reply has `feature_totals`: every feature's uses summed across everyone, highest first, `app_open` left out.
- `licence_status` is one of: `active` (has checked in and is not revoked), `not_activated` (never checked in), `revoked`. *(The earlier plan also listed `other_computer`. The licence store does not keep that fact, so it is not part of this contract.)*

### 4.1b `GET /v1/admin/users/{id}`

One person, for the drawer: `{"user": <same shape as one row of 4.1>, "features": <same list as 4.2>}`. Unknown id: `404` as in 4.2. *(Added 2026-10-25 with the server build. Additive, so no Den change needed.)*

### 4.2 `GET /v1/admin/users/{id}/features`

```json
{ "features": [ { "feature": "projects", "label": "Projects", "uses": 42, "last_used": "2026-11-20T09:14:00Z" } ] }
```

All features, highest `uses` first. Unknown id: `404` `{"error":"not_found","message":"No such user."}`.

### 4.3 `POST /v1/admin/users/{id}/revoke`

Request `{ "revoked": true }` (boolean, required, no other fields). Reply `200` `{"ok":true}`. Takes effect at the user's next check-in. `{"revoked": false}` turns the licence back on. `404` for an unknown id, `400` for bad input.

### 4.4 `POST /v1/admin/users/{id}/reset-computer`

No body (or `{}`). Clears the licence's locked computer so it can attach to a new one. Reply `200` `{"ok":true}`. `404` for an unknown id.

### 4.5 `GET /admin`

An HTML page (owner's page, dashboard look). It needs no key to load (it holds no data). It asks for the admin key, keeps it in memory only (not saved in the browser), and uses 4.1 to 4.4.

### 4.6 `GET /v1/admin/email-failures`

Licence emails that didn't go out, newest first (up to 500). *(Added 2026-10-26. Additive, so no Den change needed.)*

```json
{
  "failures": [
    {
      "id": 3, "user_id": 12, "name": "Priya Shah", "email": "priya@example.com",
      "kind": "welcome_licence", "reason": "connection", "message": "Couldn't reach the mail service.",
      "attempts": 3, "failed_at": "2026-11-02T10:31:00Z", "resolved_at": null
    }
  ],
  "open": 1
}
```

- `kind`: `welcome_licence` (first sign-up) or `licence_again` (signed up again with the same email).
- `reason`: one of `connection`, `timeout`, `busy`, `login`, `refused`, `rejected`, `config`, `other`. `message` is the same in plain words.
- `resolved_at`: `null` while it is still a problem; set when a later email to the same person went out.
- `open`: how many have `resolved_at` = `null`.

## 5. `GET /v1/health`

`200` `{"ok":true,"version":"1.0.0"}`. No key. Also checks the database opens. If it does not: `503` `{"ok":false}`.

## 6. How the licence key is made and checked

No new licence system. The server uses `modules/den_license/license.py` **unchanged**.

**Made (at sign-up):**
1. The server holds the owner's licence signing key (Ed25519) as a secret setting, `DEN_SIGNING_KEY` (the 64-character hex of the raw private key, the same value the Den keeps in the Keychain under `den-license-signing-key`). The key is moved over once by the owner. A **new** key would make every licence already handed out stop working.
2. `LicenseManager(get, put, key_fn=<loads DEN_SIGNING_KEY>)` is built with `get`/`put` reading and writing the `kv` table (key `"licenses"`). `key_fn` exists in the engine for exactly this swap.
3. `manager.create(name, tools="*", max_offline_days=365, server_url=DEN_PUBLIC_URL)` makes a random licence id, signs the fields `id, name, tools, issued_at, expires_at, max_offline_days, server_url, nonce` and returns the token: one base64 text holding those fields and the signature.
4. The licence is linked to the person by `users.licence_id`.

**Checked:**
- **On the Den (`CheckinClient.install`)**: reads the token, verifies the signature with the **public key baked into the installer**, saves it. A fake server cannot make a licence the Den accepts. Then `CheckinClient.checkin` calls `POST /den-license/v1/check` straight away and every 6 hours.
- **On the server (`/den-license/v1/check`, `/v1/usage`)**: reads the token, verifies the signature with the server's own public key, finds the licence id in the store, rejects revoked ones, and locks to or compares the computer id (first computer wins).
- **If the server cannot be reached**, the Den keeps working for `max_offline_days` (365, so a user works for a year without reaching the server), then pauses. It never deletes anything (existing behaviour of `evaluate`).

The server keeps its own copy of `license.py`. A test checks the copy is byte-for-byte equal to `modules/den_license/license.py`, so the two cannot drift apart.

## 7. Change rules

- Adding an optional **response** field is allowed without telling anyone. Adding or renaming a **request** field, or changing a code, needs this file changed first.
- Breaking changes go under a new path prefix (`/v2/...`). The Dens already installed keep calling `/v1`.

## 8. Approval and per-person access (added 2026-12-15)

Sign-ups can wait for the owner. Setting `REQUIRE_APPROVAL=1` (the default) turns it on; `0` brings back the instant licence of section 1.

**`POST /v1/signup` when approval is on.** A new person gets `202 {"status":"pending","request_id":"<secret>","message":"..."}`. No licence is made and no email goes out yet. `request_id` is a secret only that Den holds. A repeat sign-up while waiting also gets `202`, without a `request_id`. A person the owner turned down gets `403 not_approved`.

**`POST /v1/signup/status`** `{"request_id":"..."}` (no key; the secret is the proof; 120 per IP per hour)
- `{"status":"pending"}`, `{"status":"rejected","message":"..."}`, `{"status":"unknown"}` (secret not found)
- `{"status":"approved","licence":{"token","public_key","server_url"}}` once approved. The Den uses its own baked public key, as in section 1.

**Admin (key needed):**
| Call | Does |
|---|---|
| `POST /v1/admin/users/{id}/approve` | Makes the licence, emails it, sets status `approved`. Safe to repeat (`{"ok":true,"already":true}`). Also works on a turned-down person. |
| `POST /v1/admin/users/{id}/reject` | Waiting request becomes `rejected`. Only for `pending`. |
| `POST /v1/admin/users/{id}/access` | Body: `modules` (`"*"` or a list of names) and/or `updates` (`{"mode":"all"\|"none"\|"upto","upto":"2.1.0"}`). |

`GET /v1/admin/users` rows gain: `status` (pending/approved/rejected), `approved_at`, `modules`, `updates`, `computer` (a computer is locked to the licence). `licence_status` shows `pending` or `rejected` for those people.

**Licence check-in answer** gains `modules` and `updates` for a person who signed up through the server, for example `{"valid":true,...,"modules":["crm","notes"],"updates":{"mode":"upto","upto":"2.1.0"}}`. Older Dens ignore both. The Den keeps them from the last good check-in. `access_control` (modules) and `den_updates` (updates) act on them.

