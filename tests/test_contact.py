import asyncio
import os
import unittest
from unittest.mock import patch

from api import contact as contact_module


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
            "SMTP_PASSWORD": "test password",
        }

    def call_contact(self):
        return asyncio.run(contact_module.contact(**self.submission))

    def test_sends_email_with_client_details(self):
        smtp = FakeSMTP()
        with (
            patch.dict(os.environ, self.environment, clear=True),
            patch.object(contact_module.smtplib, "SMTP", return_value=smtp),
        ):
            result = self.call_contact()

        self.assertEqual(result.status_code, 200)
        self.assertEqual(smtp.message["To"], contact_module.CONTACT_TO)
        self.assertEqual(smtp.message["Reply-To"], self.submission["email"])
        self.assertEqual(smtp.username, contact_module.CONTACT_TO)
        self.assertEqual(smtp.password, "testpassword")
        self.assertIn("Name: Test Client", smtp.message.get_content())
        self.assertIn("Project note:\nTest inquiry", smtp.message.get_content())

    def test_missing_email_configuration_does_not_send_email(self):
        with patch.dict(os.environ, {}, clear=True):
            result = self.call_contact()

        self.assertEqual(result.status_code, 503)
        self.assertIn("Email is not configured", result.body.decode())


if __name__ == "__main__":
    unittest.main()
