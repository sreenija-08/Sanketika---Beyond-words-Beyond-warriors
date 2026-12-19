# SANKETIKA — Enabling "Forgot Password" email (SMTP)

**Status (2026-12-16): NOT CONFIGURED, so password recovery is blocked.** `backend/.env` has no `SMTP_*` values; the Forgot Password page correctly says "SMTP Configuration Required". The reset logic itself (token hashing, 30-minute expiry, single use, password update, old sessions invalidated) passes its automated tests against a local SMTP test server, but **it has not been proven with a real mail provider** until a real email arrives in a real inbox. Nobody should call it working before that.

## What the backend already supports
Any standard SMTP server (the code uses Python `smtplib`; there is no provider-specific integration). It needs these values in `backend/.env`:

| Variable | Meaning | Example (placeholders only) |
|---|---|---|
| `SMTP_HOST` | server name | `smtp.gmail.com` |
| `SMTP_PORT` | 587 for STARTTLS, 465 for SSL | `587` |
| `SMTP_USERNAME` | login name (usually the full address) | `your.address@gmail.com` |
| `SMTP_PASSWORD` | **app password**, never your normal password | 16-character app password |
| `SMTP_FROM_EMAIL` | address shown as sender (must be allowed by the provider) | same as username |
| `SMTP_FROM_NAME` | optional display name | `Sanketika Accessibility Platform` |
| `SMTP_USE_TLS` | `True` for port 587 | `True` |
| `SMTP_USE_SSL` | `True` only for port 465 (then set `SMTP_USE_TLS=False`) | `False` |
| `FRONTEND_URL` | base of the link in the email | `http://localhost:3000` (use the public URL for a deployed demo) |

## Secure setup with a Gmail account (free, fine for a demo)
1. In the Google account that will send the mail, turn on **2-Step Verification** (Google Account -> Security).
2. Google Account -> Security -> **App passwords** -> create one named "Sanketika". Copy the 16 characters once.
3. Open `E:\sanketika\backend\.env` in an editor and add the lines above with your own values. **Do not paste the password into chat, a commit, a screenshot or a README.** (`.env` is excluded from Git; `.env.example` holds placeholders only.)
4. Restart the backend (stop it and start it again; settings are read at start-up).
5. On the Login page choose **Forgot password**, enter the address of an account that exists, and wait for the email. The link opens `/reset-password?token=...`, works once, and expires after 30 minutes.
6. Log in with the new password. Then tell the assistant "the reset email arrived"; only then is recovery verified.

Other providers work the same way (Brevo, SendGrid SMTP relay, Outlook, a college mail server): use their SMTP host, port, username and an API/SMTP key as the password.

## Behaviour you should expect
* Not configured: HTTP 503 "Password reset email service (SMTP) is not configured." (nothing is sent, no token is created for an unknown address).
* Configured, unknown address: the same generic "if an account exists, a link has been sent" message (so addresses cannot be probed).
* Reset tokens are stored only as SHA-256 hashes, are never returned to the browser or written to logs, and reuse or expiry is refused.
* More than 5 requests a minute from one address get HTTP 429.

## Until SMTP is set up: regaining access to an existing account
Forgot Password cannot work without SMTP. If you cannot log in to an account whose password you have forgotten, run this yourself (Claude never runs it, and it changes nothing unless you type `YES`):

```powershell
cd E:\sanketika\backend
.\.venv312\Scripts\python.exe scripts\reset_user_password.py --email your.address@example.com
```

It shows the account (id, name, masked e-mail), asks for the new password at a hidden prompt twice, and updates only that one account's password hash (bcrypt) and signs out its old sessions.
