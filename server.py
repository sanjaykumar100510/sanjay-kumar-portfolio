import csv
import html
import logging
import os
import re
import smtplib
import ssl
import threading
from datetime import datetime, timezone
from email.message import EmailMessage
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit


ROOT = Path(__file__).resolve().parent
CONTACT_TO = "sanjaykumark1005@gmail.com"
MAX_REQUEST_BYTES = 16_384
SMTP_TIMEOUT_SECONDS = 10
PUBLIC_EXTENSIONS = {".css", ".gif", ".html", ".ico", ".jpeg", ".jpg", ".js", ".pdf", ".png", ".svg", ".webp"}
CSV_FIELDS = ["Timestamp UTC", "Name", "Email", "Phone", "Service", "Details"]
CSV_LOCK = threading.Lock()
LOGGER = logging.getLogger("portfolio")


class SMTPConfigurationError(ValueError):
    pass


def load_environment(path):
    if not path.is_file():
        return

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip("\"'")
        if key and (key not in os.environ or not os.environ[key]):
            os.environ[key] = value


def smtp_settings():
    required = ["SMTP_HOST", "SMTP_PORT", "SMTP_USERNAME", "SMTP_PASSWORD", "SMTP_FROM"]
    missing = [key for key in required if not os.environ.get(key)]
    if missing:
        raise SMTPConfigurationError(
            "Email is not configured. Set these values in .env: " + ", ".join(missing)
        )

    try:
        port = int(os.environ["SMTP_PORT"])
    except ValueError as exc:
        raise SMTPConfigurationError("SMTP_PORT must be a number.") from exc
    if not 1 <= port <= 65535:
        raise SMTPConfigurationError("SMTP_PORT must be between 1 and 65535.")

    security = os.environ.get("SMTP_SECURITY", "starttls").lower()
    if security not in {"starttls", "ssl"}:
        raise SMTPConfigurationError("SMTP_SECURITY must be either starttls or ssl.")

    return {
        "host": os.environ["SMTP_HOST"],
        "port": port,
        "username": os.environ["SMTP_USERNAME"],
        "password": os.environ["SMTP_PASSWORD"],
        "sender": os.environ["SMTP_FROM"],
        "security": security,
    }


def clean_single_line(value):
    return "".join(char for char in value if char.isprintable())


def normalize_single_line(value):
    return " ".join(clean_single_line(value).split())


def normalize_message(value):
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    return "".join(char for char in value if char.isprintable() or char in "\n\t").strip()


def validate_submission(fields):
    submission = {
        "name": normalize_single_line(fields.get("name", "")),
        "email": normalize_single_line(fields.get("email", "")),
        "phone": normalize_single_line(fields.get("phone", "")),
        "service": normalize_single_line(fields.get("service", "")),
        "message": normalize_message(fields.get("message", "")),
    }

    limits = {"name": 100, "email": 254, "phone": 40, "service": 120, "message": 2000}
    for key, limit in limits.items():
        if len(submission[key]) > limit:
            raise ValueError(f"{key.capitalize()} must be {limit} characters or fewer.")

    if not submission["name"]:
        raise ValueError("Please enter your name.")
    if not submission["service"]:
        raise ValueError("Please describe the service you need.")
    if not submission["message"]:
        raise ValueError("Please add a short note about your project.")
    if not submission["email"] and not submission["phone"]:
        raise ValueError("Please provide an email address or phone number.")
    if submission["email"] and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", submission["email"]):
        raise ValueError("Please enter a valid email address.")
    if submission["phone"]:
        digits = re.sub(r"\D", "", submission["phone"])
        if not 7 <= len(digits) <= 15:
            raise ValueError("Please enter a valid phone number.")

    return submission


def submission_path():
    configured = os.environ.get("CONTACT_DATA_FILE")
    if configured:
        path = Path(configured).expanduser()
        return path if path.is_absolute() else ROOT / path
    return ROOT.parent / f"{ROOT.name}-submissions.csv"


def excel_safe(value):
    value = str(value)
    if value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def save_submission(submission):
    path = submission_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    row = {
        "Timestamp UTC": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "Name": submission["name"],
        "Email": submission["email"],
        "Phone": submission["phone"],
        "Service": submission["service"],
        "Details": submission["message"],
    }

    with CSV_LOCK:
        has_rows = path.exists() and path.stat().st_size > 0
        with path.open("a", encoding="utf-8-sig", newline="") as output:
            writer = csv.DictWriter(output, fieldnames=CSV_FIELDS)
            if not has_rows:
                writer.writeheader()
            writer.writerow({key: excel_safe(value) for key, value in row.items()})


def send_notification(submission, settings):
    message = EmailMessage()
    message["Subject"] = f"Portfolio inquiry: {submission['name']}"
    message["From"] = settings["sender"]
    message["To"] = CONTACT_TO
    if submission["email"]:
        message["Reply-To"] = submission["email"]
    message.set_content(
        "\n".join(
            [
                f"Name: {submission['name']}",
                f"Email: {submission['email'] or 'Not provided'}",
                f"Phone: {submission['phone'] or 'Not provided'}",
                f"Service needed: {submission['service']}",
                "",
                "Project note:",
                submission["message"],
            ]
        )
    )

    if settings["security"] == "ssl":
        connection = smtplib.SMTP_SSL(
            settings["host"], settings["port"], timeout=SMTP_TIMEOUT_SECONDS,
            context=ssl.create_default_context()
        )
    else:
        connection = smtplib.SMTP(settings["host"], settings["port"], timeout=SMTP_TIMEOUT_SECONDS)

    with connection:
        if settings["security"] == "starttls":
            connection.starttls(context=ssl.create_default_context())
        connection.login(settings["username"], settings["password"])
        connection.send_message(message)


class PortfolioHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def _is_public_file(self):
        requested = unquote(urlsplit(self.path).path)
        if requested == "/":
            requested = "/index.html"
        candidate = (ROOT / requested.lstrip("/")).resolve()
        try:
            candidate.relative_to(ROOT)
        except ValueError:
            return False
        return candidate.is_file() and candidate.suffix.lower() in PUBLIC_EXTENSIONS

    def do_GET(self):
        if not self._is_public_file():
            self.send_error(404, "File not found")
            return
        super().do_GET()

    def do_HEAD(self):
        if not self._is_public_file():
            self.send_error(404, "File not found")
            return
        super().do_HEAD()

    def do_POST(self):
        if urlsplit(self.path).path not in {"/contact", "/api/contact", "/api/contact/"}:
            self.send_error(404, "Endpoint not found")
            return
        if self.headers.get_content_type() != "application/x-www-form-urlencoded":
            self._send_result(415, "Unsupported form", "Please submit the contact form directly.")
            return

        try:
            content_length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            self._send_result(400, "Invalid form", "The form submission could not be read.")
            return
        if not 0 < content_length <= MAX_REQUEST_BYTES:
            self._send_result(413, "Form too large", "Please shorten your message and try again.")
            return

        try:
            encoded_fields = self.rfile.read(content_length).decode("utf-8")
            parsed_fields = parse_qs(encoded_fields, keep_blank_values=True, max_num_fields=12)
        except (UnicodeDecodeError, ValueError):
            self._send_result(400, "Invalid form", "The form submission could not be read.")
            return

        fields = {key: values[0] for key, values in parsed_fields.items() if values}
        if fields.get("website", "").strip():
            self._send_result(400, "Invalid form", "The form submission could not be accepted.")
            return

        try:
            submission = validate_submission(fields)
        except ValueError as exc:
            self._send_result(400, "Please check your details", str(exc))
            return

        try:
            save_submission(submission)
        except OSError:
            LOGGER.exception("Could not save a portfolio inquiry.")
            self._send_result(500, "Could not save your inquiry", "Please try again later or contact Sanjay directly.")
            return

        try:
            load_environment(ROOT / ".env")
            settings = smtp_settings()
        except SMTPConfigurationError as exc:
            LOGGER.warning("Inquiry saved, but email is not configured: %s", exc)
            self._send_result(
                503,
                "Inquiry saved; email is not set up yet",
                "Your inquiry was saved, but email notifications are not configured. Please contact Sanjay directly for now."
            )
            return

        try:
            send_notification(submission, settings)
        except (OSError, smtplib.SMTPException):
            LOGGER.exception("Inquiry was saved, but its email notification failed.")
            self._send_result(
                502,
                "Inquiry saved; email notification failed",
                "Your inquiry was saved, but the email notification could not be sent. Please contact Sanjay directly."
            )
            return

        self._send_result(200, "Thank you!", "Your inquiry was sent successfully.")

    def _send_result(self, status, title, detail):
        safe_title = html.escape(title)
        safe_detail = html.escape(detail)
        body = (
            "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>" + safe_title + "</title><link rel=\"stylesheet\" href=\"/style.css\">"
            "</head><body><main class=\"contact-result\"><h1>" + safe_title +
            "</h1><p>" + safe_detail + "</p><a href=\"/#contact\">Back to the portfolio</a>"
            "</main></body></html>"
        ).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def main():
    load_environment(ROOT / ".env")
    host = os.environ.get("HOST", "127.0.0.1")
    try:
        port = int(os.environ.get("PORT", "8000"))
        settings = smtp_settings()
    except (ValueError, SMTPConfigurationError) as exc:
        if isinstance(exc, SMTPConfigurationError):
            LOGGER.warning("%s", exc)
        else:
            raise
    else:
        LOGGER.info("SMTP is configured for %s.", settings["host"])

    server = ThreadingHTTPServer((host, port), lambda *args, **kwargs: PortfolioHandler(*args, directory=str(ROOT), **kwargs))
    LOGGER.info("Portfolio server listening at http://%s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        LOGGER.info("Stopping portfolio server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main()
