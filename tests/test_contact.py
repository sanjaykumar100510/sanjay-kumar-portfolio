import asyncio
import json
import os
import unittest
from unittest.mock import patch

from api import contact as contact_module


class FakeResponse:
    def __init__(self, body=b'{"ok": true}'):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self.body


class FakeSMTP:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def starttls(self, context):
        pass

    def login(self, username, password):
        self.username = username
        self.password = password

    def send_message(self, message):
        self.message = message


class ContactHandlerTests(unittest.TestCase):
    def setUp(self):
        self.submission = {
            "name": "Test Client",
            "email": "client@example.com",
            "phone": "",
            "service": "Website",
            "message": "Test inquiry",
            "website": "",
        }
        self.environment = {
            "GOOGLE_SHEETS_WEB_APP_URL": "https://script.google.com/macros/s/test-id/exec",
            "SHEETS_SHARED_SECRET": "test-shared-secret",
            "SMTP_PASSWORD": "test-password",
        }

    def call_contact(self):
        return asyncio.run(contact_module.contact(**self.submission))

    def test_saves_to_sheet_before_sending_email(self):
        smtp = FakeSMTP()
        with (
            patch.dict(os.environ, self.environment, clear=True),
            patch.object(contact_module, "urlopen", return_value=FakeResponse()) as urlopen,
            patch.object(contact_module.smtplib, "SMTP", return_value=smtp),
        ):
            result = self.call_contact()

        self.assertEqual(result.status_code, 200)
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["secret"], self.environment["SHEETS_SHARED_SECRET"])
        self.assertEqual(payload["submission"]["name"], self.submission["name"])
        self.assertEqual(smtp.message["To"], contact_module.CONTACT_TO)
        self.assertEqual(smtp.message["Reply-To"], self.submission["email"])

    def test_missing_sheet_configuration_does_not_send_email(self):
        with (
            patch.dict(os.environ, {"SMTP_PASSWORD": "test-password"}, clear=True),
            patch.object(contact_module.smtplib, "SMTP") as smtp,
        ):
            result = self.call_contact()

        self.assertEqual(result.status_code, 503)
        self.assertIn("Spreadsheet storage is not configured", result.body.decode())
        smtp.assert_not_called()

    def test_failed_sheet_write_does_not_send_email_or_report_success(self):
        with (
            patch.dict(os.environ, self.environment, clear=True),
            patch.object(
                contact_module,
                "urlopen",
                return_value=FakeResponse(b'{"ok": false}'),
            ),
            patch.object(contact_module.smtplib, "SMTP") as smtp,
        ):
            result = self.call_contact()

        self.assertEqual(result.status_code, 502)
        self.assertIn("Could not save your inquiry", result.body.decode())
        smtp.assert_not_called()

    def test_saved_submission_is_reported_when_email_password_is_missing(self):
        environment = dict(self.environment)
        environment.pop("SMTP_PASSWORD")
        with (
            patch.dict(os.environ, environment, clear=True),
            patch.object(contact_module, "urlopen", return_value=FakeResponse()),
            patch.object(contact_module.smtplib, "SMTP") as smtp,
        ):
            result = self.call_contact()

        self.assertEqual(result.status_code, 503)
        self.assertIn("Your inquiry was saved to the spreadsheet", result.body.decode())
        smtp.assert_not_called()


if __name__ == "__main__":
    unittest.main()
