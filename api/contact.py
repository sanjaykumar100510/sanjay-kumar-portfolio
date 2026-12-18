import json
import os
import re
import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse


app = FastAPI()
CONTACT_TO = "sanjaykumark1005@gmail.com"
SHEETS_TIMEOUT_SECONDS = 10


class SpreadsheetConfigurationError(ValueError):
    pass


class SpreadsheetStorageError(RuntimeError):
    pass


def store_submission(submission):
    endpoint = os.environ.get("GOOGLE_SHEETS_WEB_APP_URL", "")
    secret = os.environ.get("SHEETS_SHARED_SECRET", "")
    if not endpoint or not secret:
        raise SpreadsheetConfigurationError("Google Sheets storage is not configured.")

    try:
        parsed_endpoint = urlsplit(endpoint)
    except ValueError as exc:
        raise SpreadsheetConfigurationError("Google Sheets web app URL is invalid.") from exc
    if (
        parsed_endpoint.scheme != "https"
        or parsed_endpoint.hostname != "script.google.com"
        or not parsed_endpoint.path.startswith("/macros/s/")
        or not parsed_endpoint.path.endswith("/exec")
    ):
        raise SpreadsheetConfigurationError("Google Sheets web app URL is invalid.")

    payload = {
        "secret": secret,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "submission": submission,
    }
    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urlopen(request, timeout=SHEETS_TIMEOUT_SECONDS) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SpreadsheetStorageError("Could not save the inquiry to Google Sheets.") from exc

    if not isinstance(result, dict) or result.get("ok") is not True:
        raise SpreadsheetStorageError("Google Sheets did not confirm the inquiry was saved.")


def html_result(status_code, title, detail):
    body = (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>" + title + "</title><link rel=\"stylesheet\" href=\"/style.css\">"
        "</head><body><main class=\"contact-result\"><h1>" + title +
        "</h1><p>" + detail + "</p><a href=\"/#contact\">Back to the portfolio</a>"
        "</main></body></html>"
    )
    return HTMLResponse(content=body, status_code=status_code)


@app.post("/api/contact")
@app.post("/api/contact/")
async def contact(
    name: str = Form(...),
    email: str = Form(""),
    phone: str = Form(""),
    service: str = Form(...),
    message: str = Form(...),
    website: str = Form(""),
):
    name = " ".join(name.strip().split())
    email = " ".join(email.strip().split())
    phone = " ".join(phone.strip().split())
    service = " ".join(service.strip().split())
    message = message.strip()

    if website:
        return html_result(400, "Invalid form", "The form submission could not be accepted.")
    if not name:
        return html_result(400, "Please check your details", "Please enter your name.")
    if not service:
        return html_result(400, "Please check your details", "Please describe the service you need.")
    if not message:
        return html_result(400, "Please check your details", "Please add a short note about your project.")
    if not email and not phone:
        return html_result(400, "Please check your details", "Please provide an email address or phone number.")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        return html_result(400, "Please check your details", "Please enter a valid email address.")
    if phone:
        digits = re.sub(r"\D", "", phone)
        if not 7 <= len(digits) <= 15:
            return html_result(400, "Please check your details", "Please enter a valid phone number.")

    try:
        store_submission({
            "name": name,
            "email": email,
            "phone": phone,
            "service": service,
            "message": message,
        })
    except SpreadsheetConfigurationError:
        return html_result(
            503,
            "Spreadsheet storage is not configured",
            "The inquiry could not be saved yet. Please try again later or contact Sanjay directly.",
        )
    except SpreadsheetStorageError:
        return html_result(
            502,
            "Could not save your inquiry",
            "The inquiry could not be saved to the spreadsheet. Please try again later or contact Sanjay directly.",
        )

    password = os.environ.get("SMTP_PASSWORD")
    if not password:
        return html_result(
            503,
            "Inquiry saved; email is not configured",
            "Your inquiry was saved to the spreadsheet, but the email notification is not configured yet.",
        )

    try:
        host = os.environ.get("SMTP_HOST", "smtp.gmail.com")
        port = int(os.environ.get("SMTP_PORT", "587"))
        security = os.environ.get("SMTP_SECURITY", "starttls").lower()
        if security not in {"starttls", "ssl"}:
            raise ValueError("Invalid SMTP security setting.")
        username = os.environ.get("SMTP_USERNAME", CONTACT_TO)
        sender = os.environ.get("SMTP_FROM", CONTACT_TO)

        mail = EmailMessage()
        mail["Subject"] = f"Portfolio inquiry: {name}"
        mail["From"] = sender
        mail["To"] = CONTACT_TO
        if email:
            mail["Reply-To"] = email
        mail.set_content(
            "\n".join([
                f"Name: {name}",
                f"Email: {email or 'Not provided'}",
                f"Phone: {phone or 'Not provided'}",
                f"Service needed: {service}",
                "",
                "Project note:",
                message,
            ])
        )

        if security == "ssl":
            connection = smtplib.SMTP_SSL(
                host,
                port,
                timeout=10,
                context=ssl.create_default_context(),
            )
        else:
            connection = smtplib.SMTP(
                host,
                port,
                timeout=10,
            )

        with connection:
            if security == "starttls":
                connection.starttls(context=ssl.create_default_context())
            connection.login(username, password)
            connection.send_message(mail)
    except (OSError, smtplib.SMTPException, ValueError):
        return html_result(
            502,
            "Inquiry saved; email notification failed",
            "Your inquiry was saved to the spreadsheet, but the email notification could not be sent. Please contact Sanjay directly for an immediate reply.",
        )

    return html_result(200, "Thank you!", "Your inquiry was sent successfully.")
