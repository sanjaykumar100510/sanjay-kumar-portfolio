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

The form is submitted to `/api/contact`, which requires the Vercel Python runtime. Each inquiry is saved to a private Google Sheet before the email notification is sent. The Sheet remains the record if email delivery fails.

### Set up Google Sheets storage

1. Create a Google Sheet in the Google account that should own the inquiries.
2. Open **Extensions → Apps Script** and replace the editor contents with [`google_sheets/Code.gs`](./google_sheets/Code.gs).
3. In Apps Script **Project Settings → Script properties**, add:
   - `SPREADSHEET_ID`: the ID from the Google Sheet URL (the text between `/d/` and `/edit`).
   - `SHEETS_SHARED_SECRET`: a long, random value. Keep it private.
4. In Apps Script, choose **Deploy → New deployment → Web app**. Set **Execute as** to your account and **Who has access** to **Anyone**, then deploy and copy the web app URL. The Sheet itself should remain private.

### Configure Vercel

In the Vercel project settings, add these as **Production** environment variables:

- `GOOGLE_SHEETS_WEB_APP_URL`: the Apps Script web app URL.
- `SHEETS_SHARED_SECRET`: the same random value set in Apps Script.
- `SMTP_PASSWORD`: your Gmail App Password.

The API defaults to Gmail SMTP (`smtp.gmail.com`, port `587`, STARTTLS) and uses `sanjaykumark1005@gmail.com` as the SMTP username and sender. These values can be overridden with `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY`, `SMTP_USERNAME`, and `SMTP_FROM` if needed.

Do not put the App Password or shared secret in the repository or in a public environment variable. Redeploy after changing Vercel environment variables. The live form reports an error instead of showing success if spreadsheet storage fails.
