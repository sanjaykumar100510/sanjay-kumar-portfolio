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
    icon = "&#10003;" if status_code < 300 else "!"
    icon_class = "contact-result-icon" if status_code < 300 else "contact-result-icon contact-result-icon-error"
    body = (
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>" + title + "</title><link rel=\"stylesheet\" href=\"/style.css\">"
        "</head><body><main class=\"contact-result\">"
        "<section class=\"contact-result-card\" role=\"status\" aria-live=\"polite\">"
        "<div class=\"" + icon_class + "\" aria-hidden=\"true\">" + icon + "</div>"
        "<p class=\"contact-result-label\">Portfolio Message</p>"
        "<h1>" + title + "</h1><p class=\"contact-result-detail\">" + detail + "</p>"
        "<a class=\"contact-result-button\" href=\"/\">Back to Portfolio</a>"
        "</section>"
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

    password = "".join(os.environ.get("SMTP_PASSWORD", "").split())
    if not password:
        return html_result(
            503,
            "Email is not configured",
            "Email notifications are not configured yet. Please try again later or contact Sanjay directly.",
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
            "Email notification failed",
            "Your inquiry could not be sent. Please contact Sanjay directly for an immediate reply.",
        )

    return html_result(200, "Message sent successfully", "Thank you for reaching out. Your message has been delivered and Sanjay will get back to you soon.")
