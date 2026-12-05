# The Den: Shareable Edition, all user-facing words

Written 2026-10-25. Words only, no code. This is the one place for every sentence a colleague
reads: the sign-up screen, the licence email, the GitHub release page and the install steps.

The sign-up words match `docs/DESIGN_SHAREABLE.md` (A3 and A5). If one file changes, change the
other. Layout, colours and sizes live in that design file, not here.

## Word rules

- Short sentences. Everyday words. Talk to "you".
- Say **The Den** (capital T), **licence** (the Den's spelling everywhere), **email**, **computer**.
- Never show on screen or in email: token, server, API, HTTP, error codes, JSON, port, terminal
  commands (except the one-word `claude` tip that the installer already uses).
- Blame us, not the user, when something breaks. Always say what to do next.
- No exclamation marks except the one in "You're all set, {first_name}!".

## Placeholders

| Placeholder | What goes in |
|---|---|
| `{first_name}` | The first word of the name they typed. If empty, use "there" ("Hi there"). |
| `{email}` | The email they typed, lower case. |
| `{licence_key}` | The full licence key (the long signed text from the licence system). |
| `{version}` | The Den version, e.g. `2.1.0`. Today the `VERSION` file says `2.1.0`; the design mockup shows `2.4.0`. Use the real file value. |
| `{owner_name}` | The owner's name, as colleagues know them. Owner to fill in before release. |
| `{release_link}` | The GitHub release page link. |

---

## 1. Sign-up screen (first open)

### 1.1 Main screen

| Slot | Text |
|---|---|
| Eyebrow | WELCOME TO THE DEN |
| Title | Let's get you set up |
| Body | Tell us your name and email. We'll email you a free licence, and The Den switches on by itself. |
| Field 1 label | Your name |
| Field 1 placeholder | e.g. Priya Shah |
| Field 2 label | Work email |
| Field 2 placeholder | name@company.com |
| Button | Get my licence |
| Privacy line (lock icon) | We only use your email for your licence and account emails. Your work, files and chats never leave this computer. |
| Footer | The Den · version {version} |

### 1.2 Field errors (under the field)

| When | Text |
|---|---|
| Name empty | Please type your name. |
| Name over 80 letters | That's a bit long. Please keep it under 80 letters. |
| Email empty | Please type your email. |
| Email not valid | That email doesn't look right. Check it for typos, like name@company.com. |
| Email not from the office (only if the owner turns this rule on) | Please use your work email. |

### 1.3 While sending

| Slot | Text |
|---|---|
| Button | Setting things up… |
| Helper line | This usually takes a few seconds. |
| Helper line after 15 seconds | Still working. Thanks for waiting. |

### 1.4 Banners (above the button)

| When | Colour | Text (bold part first) |
|---|---|---|
| No internet | amber | **You're offline.** The Den needs the internet once to set up your licence. Check your Wi-Fi, then press Try again. |
| Internet came back | teal | You're back online. Press Try again. |
| Something went wrong, or no answer in 30 seconds | red | **That didn't work.** It's not you, it's us. Nothing was lost. Please try again in a minute. |
| Too many tries | amber | **Too many tries in a row.** Please wait a few minutes, then try again. |

| Slot | Text |
|---|---|
| Button in all banner states | Try again |
| Small link under the red banner | Copy details for support |
| Short note after copying | Copied. Send it to {owner_name} if this keeps happening. |

### 1.5 Check your email

| Slot | Text |
|---|---|
| Title | Check your email |
| Body | We've sent your licence to **{email}**. It should arrive in a few minutes. |
| Tip | Look for an email from The Den called "Your Den licence". If you can't see it, check your spam or junk folder. |
| Main link | Got the email? Paste your licence key |
| Small link | Wrong email? Go back |

If this email has signed up before, only the title and body change:

| Slot | Text |
|---|---|
| Title | You've signed up before |
| Body | So we've emailed your licence to **{email}** again. |

### 1.6 Paste your licence key

| Slot | Text |
|---|---|
| Title | Paste your licence key |
| Body | Open the email from The Den, copy the long key, and paste it here. |
| Field label | Licence key |
| Button | Switch on The Den |
| Button while working | Switching on… |
| Link | Back |
| Extra line, only when we came here because the licence didn't switch on by itself | We couldn't switch on The Den by itself. Paste the key from your email to finish. |

Errors under the key field:

| When | Text |
|---|---|
| Empty | Please paste the key from your email. |
| Not a real key | That key didn't work. Make sure you copied all of it, from the first letter to the last. |
| Already on another computer | This licence is already in use on another computer. Ask {owner_name} to move it to this one. |
| Switched off | This licence has been switched off. Ask {owner_name} for help. |
| No internet | Same amber "You're offline" banner as 1.4. |

Note for builders: long keys can break across lines when copied from some email apps. Remove
spaces and line breaks from the pasted key before checking it.

Note: the design file says "the person who shared The Den with you" in the last two errors. Use
that if `{owner_name}` isn't set.

### 1.7 You're in

| Slot | Text |
|---|---|
| Title | You're all set, {first_name}! |
| Body | The Den is ready. We've also emailed a copy of your licence to **{email}**. Keep that email: you'll need it if you ever reinstall. |
| Button | Open The Den |

---

## 2. Welcome and licence email

One email does both jobs: it says welcome and it carries the licence. It goes out the moment
someone signs up. The same email is sent again if they sign up a second time with the same email.

| Part | Text |
|---|---|
| From name | The Den |
| Subject | Your Den licence |
| Preview text (the grey line inbox apps show after the subject) | Welcome, {first_name}. Your free licence is inside. Keep this email safe. |

Keep the From name and Subject exactly as above. The sign-up screen tells people to look for them.

### 2.1 Plain-text version

```
Hi {first_name},

Welcome to The Den. Your free licence is ready.

Most of the time you don't need to do anything. The Den switches on by
itself after you sign up. If it's already working, you're done.

If The Den asks for your licence key:
1. Open The Den.
2. Click "Got the email? Paste your licence key".
3. Copy the whole key below and paste it in.
4. Click "Switch on The Den".

Your licence key (copy all of it, from the first letter to the last):

{licence_key}

Please keep this email. You'll need the key again if you reinstall
The Den or move to a new computer.

A few things to know:
- Your licence works on one computer.
- The Den keeps your work, files and chats on your computer. They are
  never sent to us.
- The Den only sends usage counts: which parts you use, how many times,
  and when.

Need help? Reply to this email or ask {owner_name}.

The Den
```

### 2.2 Short HTML-friendly version

Written in the same shape the Den's own emails use (`email_templates.py`: kind, subject,
headline, lines; a line starting with "- " is a bullet). The key goes in its own box in a
monospace font, so it's easy to see and copy.

| Part | Text |
|---|---|
| Kind (colour of the top bar) | good |
| Subject | Your Den licence |
| Headline | Welcome to The Den, {first_name} |
| Line | Your free licence is ready. The Den switches on by itself after you sign up, so you may not need to do anything. |
| Line | If The Den asks for your licence key, click **Got the email? Paste your licence key**, paste the key below, then click **Switch on The Den**. |
| Key box label | Your licence key |
| Key box | `{licence_key}` |
| Line | Keep this email. You'll need the key again if you reinstall or move to a new computer. |
| Line | - Your licence works on one computer. |
| Line | - Your work, files and chats stay on your computer. The Den only sends usage counts. |
| Line | Need help? Reply to this email or ask {owner_name}. |

### 2.3 Sent again (same email signed up twice)

Same email as above, with one change: the first line after "Hi {first_name}," becomes

> You asked for your Den licence again, so here it is. If you didn't ask for this, you can
> ignore this email. Nothing has changed.

The HTML headline becomes `Here's your Den licence again`.

---

## 3. GitHub release page

Release title: **The Den {version}**

Text for the release body (Markdown, paste as is):

```markdown
The Den is a helper that runs on your own computer. You give it tasks, and it works on them
for you in the background, even while you do something else. It's free for colleagues.

## Download

| Your computer | File |
|---|---|
| Windows 10 or 11 | **TheDen-Windows.zip** |
| Mac | **TheDen-Mac.zip** |

Click the file for your computer under **Assets** at the bottom of this page.

## Before you start

- About 10 minutes and an internet connection.
- A **Claude account**. The Den uses Claude to do its work. You'll sign in to Claude once
  during the install.
- **Mac only:** Python 3.10 or newer. Get it from https://www.python.org/downloads/macos/
  (the normal installer, just click Continue). Windows gets everything it needs by itself.

## Install on Windows

1. Open the zip you downloaded: right-click it, choose **Extract All**, then **Extract**.
2. In the folder that opens, double-click **Install-The-Den.bat**.
3. If you see "Windows protected your PC", click **More info**, then **Run anyway**.
4. A window opens and sets everything up. This takes 5 to 10 minutes. Leave it open.
5. Answer its questions:
   - "Let other computers connect?" Type **n** and press Enter.
   - Choose a name and a password (8 or more characters). You'll use these to sign in to The Den.
   - "Sign in to Claude now?" Press Enter. A browser window opens. Sign in there.
6. The Den opens in your browser. Type your name and work email, then click **Get my licence**.
7. Check your email for "Your Den licence". The Den switches on by itself.

Later, open The Den from the **The Den** icon on your Desktop or in the Start menu.

## Install on Mac

1. Make sure Python is installed (see "Before you start").
2. Double-click the zip you downloaded. A folder appears next to it.
3. In that folder, **right-click** **Install The Den.command** and choose **Open**. Then click
   **Open** again.
   - No Open button? Go to **System Settings > Privacy & Security**, scroll down, and click
     **Open Anyway** next to "Install The Den". Then try again.
4. A Terminal window opens and sets everything up. This takes 5 to 10 minutes. Leave it open.
5. Answer its questions:
   - "Let other computers connect?" Type **n** and press Return.
   - Choose a name and a password (8 or more characters). You'll use these to sign in to The Den.
     The password stays hidden while you type. That's normal.
   - "Sign in to Claude now?" Press Return. A browser window opens. Sign in there.
6. The Den opens in your browser. Type your name and work email, then click **Get my licence**.
7. Check your email for "Your Den licence". The Den switches on by itself.

The Den starts by itself each time you sign in to your Mac. To open it, go to
http://127.0.0.1:8787/dashboard in your browser.

## Your privacy

The Den keeps your work on your computer. It sends us only usage counts: which parts of The Den
you use, how many times, and when you last used them. It never sends your work, files, chats,
project names or client names. Your name and email are used only for your licence and account
emails.

## Something not working?

- **No email?** Wait a few minutes, then check your spam or junk folder.
- **The install stopped?** Nothing is broken. Fix what the window says, then run the installer
  again.
- **Updating?** Run the new installer. Your work and settings are kept.
- **Removing The Den?** Double-click **Uninstall-The-Den.bat** (Windows) or
  **Uninstall The Den.command** (Mac). It asks before deleting any of your work.

Still stuck? Ask {owner_name}.
```

Note for the release step: the Mac address above uses port 8787 (the Den's usual one). If the
Mac installer picks another port, change that line, or say "the address the installer showed
you at the end".

---

## 4. Short install steps (for chat, email or a printed sheet)

For sharing the link in a message. Same steps as the release page, shortest possible.

### Windows

1. Go to {release_link} and download **TheDen-Windows.zip**.
2. Right-click the zip, choose **Extract All**, then open the folder.
3. Double-click **Install-The-Den.bat**. If Windows warns you, click **More info**, then
   **Run anyway**.
4. Wait about 10 minutes. Answer **n** to "other computers", pick a name and password, and sign
   in to Claude when asked.
5. When The Den opens, type your name and work email and click **Get my licence**.

### Mac

1. Install Python from https://www.python.org/downloads/macos/ if you don't have it.
2. Go to {release_link} and download **TheDen-Mac.zip**. Double-click it.
3. Right-click **Install The Den.command**, choose **Open**, then **Open** again.
4. Wait about 10 minutes. Answer **n** to "other computers", pick a name and password, and sign
   in to Claude when asked.
5. When The Den opens, type your name and work email and click **Get my licence**.

---

## 5. Privacy note (one paragraph)

Use this wherever a fuller privacy note is needed: the release page, the end of the licence
email, the admin page, or a Settings page later.

> **Your privacy.** The Den runs on your own computer, and your work stays there. Your chats,
> files, notes, projects and client details are never sent to us, not even in part. The only
> thing The Den sends is a small set of usage counts: the name of each part of The Den you use
> (for example "Projects"), how many times you've used it, and when you last used it. We also
> keep the name and email you signed up with, and use them only for your licence and account
> emails. That's all we collect.

---

## Open points for the owner

1. **Your name for help lines.** `{owner_name}` appears in errors, the email and the release
   page. Tell us the name colleagues know you by.
2. **Claude accounts.** Every colleague needs their own Claude account to use The Den. The
   release page says so. If the office gives out Claude accounts, we can add one line on how to
   get one.
3. **Reply-to address.** The email says "Reply to this email". That only works if replies go to
   a real inbox (yours or a shared one). If not, we drop that sentence.
