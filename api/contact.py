import os
import re
import smtplib
import ssl
from email.message import EmailMessage

from fastapi import FastAPI, Form
from fastapi.responses import HTMLResponse


app = FastAPI()
CONTACT_TO = "sanjaykumark1005@gmail.com"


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

    required = ["SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM"]
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        return html_result(
            503,
            "Email is not configured",
            "The hosting environment is missing SMTP settings. Please try again later or contact Sanjay directly.",
        )

    try:
        port = int(os.environ["SMTP_PORT"])
        security = os.environ.get("SMTP_SECURITY", "starttls").lower()
        if security not in {"starttls", "ssl"}:
            raise ValueError("Invalid SMTP security setting.")

        mail = EmailMessage()
        mail["Subject"] = f"Portfolio inquiry: {name}"
        mail["From"] = os.environ["SMTP_FROM"]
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
                os.environ["SMTP_HOST"],
                port,
                timeout=10,
                context=ssl.create_default_context(),
            )
        else:
            connection = smtplib.SMTP(
                os.environ["SMTP_HOST"],
                port,
                timeout=10,
            )

        with connection:
            if security == "starttls":
                connection.starttls(context=ssl.create_default_context())
            connection.login(os.environ["SMTP_USERNAME"], os.environ["SMTP_PASSWORD"])
            connection.send_message(mail)
    except (OSError, smtplib.SMTPException, ValueError):
        return html_result(
            502,
            "Email notification failed",
            "The enquiry could not be delivered. Please contact Sanjay directly.",
        )

    return html_result(200, "Thank you!", "Your inquiry was sent successfully.")
