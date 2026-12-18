# Portfolio contact form

The contact form runs through `server.py`. It sends inquiries directly to `sanjaykumark1005@gmail.com` using SMTP.

## Run locally

1. Open `.env` and add a Gmail App Password to `SMTP_PASSWORD`. Create an App Password in your Google Account after enabling 2-Step Verification; do not use your regular Gmail password. Enter the app password without spaces.
2. In PowerShell, run `python server.py` from this folder, then open `http://localhost:8000`. The app reads `.env` when a visitor submits the form, so adding the password does not require restarting the server.

Submissions are sent only by email and are not saved to a spreadsheet or local data file.

## Deploy

Deploy this Python application to a host that supports Python, not a static-only website host. Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM` as private environment variables on the host. Set `HOST=0.0.0.0` if required by the host and use HTTPS through the host's TLS support.

The form sends one email notification for each valid inquiry. If email is not configured or SMTP rejects the message, the visitor sees an email delivery failure.

Do not commit `.env`. No third-party form processor or spreadsheet storage is used.

## Deploy on Vercel

The form is submitted to `/api/contact`, which requires the Vercel Python runtime. Each inquiry is sent directly to the configured email address.

### Configure Vercel

In the Vercel project settings, add these as **Production** environment variables:

- `SMTP_PASSWORD`: your Gmail App Password.

The API defaults to Gmail SMTP (`smtp.gmail.com`, port `587`, STARTTLS) and uses `sanjaykumark1005@gmail.com` as the SMTP username and sender. These values can be overridden with `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USERNAME`, and `SMTP_FROM` if needed.

Do not put the App Password in the repository or in a public environment variable. Redeploy after changing Vercel environment variables. The live form reports an error instead of showing success if email delivery fails.
