# Put the central server online (Render)

The central server takes sign-ups, holds them until you approve, emails licences and keeps usage counts.
Colleagues' Dens and your Den's Users page both talk to it. Cost: about $7 a month (Render "Starter" plus a small disk).

## 1. Collect three things on your Mac
- **Licence key.** In The Den's folder run `.venv/bin/python server/tools/export_key.py`. Keep the PRIVATE line for step 3. The PUBLIC line is used in step 5.
- **Admin key.** Any long random text: `python3 -c "import secrets; print(secrets.token_urlsafe(32))"`.
- **Email sending details (SMTP).** The host, port, user and password of a mailbox that may send as you (for example your Hostinger mailbox: `smtp.hostinger.com`, port 465). Also the "From" address.

## 2. Create the service
1. Sign in at render.com with GitHub and allow it to read `Tusshar420/The-Den`.
2. New, Blueprint, pick the repo. Render reads `render.yaml`.
3. Fill the blanks it asks for: `DEN_SIGNING_KEY`, `ADMIN_KEY`, `OWNER_NAME`, the SMTP ones and `MAIL_FROM`. For `DEN_PUBLIC_URL` type `https://the-den-central.onrender.com` (use the address Render shows if it differs; you can edit it after).
4. Deploy. When `https://<your address>/v1/health` shows `{"ok":true,...}` it is up.

## 3. Connect your Den
Open the **Users** page, Server settings. Paste the server address and the admin key. Save.

## 4. Test
Sign up from a spare email on a test install. The request shows in Users, Waiting. Approve it. The licence email arrives and that Den switches on.

## 5. Build the installers with the address inside
```
python3 installer/build.py --central-url https://<your address> --public-key <PUBLIC line> --owner-name "<your name>"
```
The zips are in `dist/`. Give those to colleagues (or attach them to a GitHub Release).

## Safety notes
- Never commit the private key or admin key. They live only in Render's settings.
- Run ONE server instance only. Back up the database from time to time (`server/tools/backup.py`, or Render disk snapshots).
