# Portfolio contact form

The contact form runs through `server.py`. It sends inquiries to `sanjaykumark1005@gmail.com` using SMTP and saves them in an Excel-readable CSV outside the public website folder.

## Run locally

1. Open `.env` and add a Gmail App Password to `SMTP_PASSWORD`. Create an App Password in your Google Account after enabling 2-Step Verification; do not use your regular Gmail password. Enter the app password without spaces.
2. In PowerShell, run `python server.py` from this folder, then open `http://localhost:8000`. The app reads `.env` when a visitor submits the form, so adding the password does not require restarting the server.

The CSV is created one folder above the website as `Sanjay-Kumar-Portfolio-submissions.csv` by default. To choose another private, persistent path, set `CONTACT_DATA_FILE` in `.env`. Open the CSV with Excel; Excel can also save it as an `.xlsx` workbook.

## Deploy

Deploy this Python application to a host that supports Python, not a static-only website host. Configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USERNAME`, `SMTP_PASSWORD`, and `SMTP_FROM` as private environment variables on the host. Use a persistent private volume for `CONTACT_DATA_FILE`; do not put submission data in the public website folder. Set `HOST=0.0.0.0` if required by the host and use HTTPS through the host's TLS support.

The form saves an inquiry before attempting email delivery. If email is not configured or SMTP rejects the message, the visitor sees that email delivery failed rather than a false success, and the inquiry remains in the CSV.

Do not commit `.env` or the submissions CSV. No third-party form processor is used.

## Deploy on Vercel

The form is submitted to `/api/contact`, which requires the Vercel Python runtime.

In the Vercel project settings, add these environment variables:

- `SMTP_PASSWORD=<your Gmail app password>`

The API defaults to Gmail SMTP (`smtp.gmail.com`, port `587`, STARTTLS) and uses `sanjaykumark1005@gmail.com` as the SMTP username and sender. These values can be overridden with `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USERNAME`, and `SMTP_FROM` if needed.

Do not place the app password in the repository or in a public environment variable. Redeploy after changing environment variables.
