# Copyright (c) 2026, Ajyad Capital and contributors
# See license.txt

import frappe

from crm.api.notifications import get_notifications
from crm.automation.actions import SendCRMNotification, SendEmailToRecord
from crm.install import DOCUMENTS_FOLLOW_UP_ROLE, add_documents_follow_up_role
from crm.tests import CRMTestCase

FOLLOW_UP_USER = "docs.follow.up@example.com"


def make_client(full_name, **values):
	return frappe.get_doc({"doctype": "CRM Client", "full_name": full_name, **values}).insert()


class TestClientDocumentReminders(CRMTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		add_documents_follow_up_role()
		if not frappe.db.exists("User", FOLLOW_UP_USER):
			frappe.get_doc(
				{"doctype": "User", "email": FOLLOW_UP_USER, "first_name": "Docs", "send_welcome_email": 0}
			).insert(ignore_permissions=True)
		frappe.get_doc("User", FOLLOW_UP_USER).add_roles(DOCUMENTS_FOLLOW_UP_ROLE)

	def test_the_follow_up_role_exists(self):
		self.assertTrue(frappe.db.exists("Role", DOCUMENTS_FOLLOW_UP_ROLE))

	def test_a_client_can_be_emailed_from_a_flow(self):
		action = SendEmailToRecord()
		action.validate({"subject": "Your passport"}, "CRM Client")

		client = make_client("ReminderEmail", email="reminder.email@example.com")
		result = action.execute(client, {"subject": "Your passport", "message": "Please renew"}, {})

		communication = frappe.get_doc("Communication", result["communication"])
		self.assertEqual(
			(communication.reference_doctype, communication.reference_name, communication.recipients),
			("CRM Client", client.name, "reminder.email@example.com"),
		)

	def test_users_with_the_role_are_notified_about_a_client(self):
		action = SendCRMNotification()
		params = {"role": DOCUMENTS_FOLLOW_UP_ROLE, "notification_text": "{{ doc.name }}: please call"}
		action.validate(params, "CRM Client")

		client = make_client("ReminderNotify")
		action.execute(client, params, {})

		notification = frappe.get_all(
			"CRM Notification",
			filters={"to_user": FOLLOW_UP_USER, "reference_name": client.name},
			fields=["reference_doctype", "notification_text"],
		)
		self.assertEqual(
			[(n.reference_doctype, n.notification_text) for n in notification],
			[("CRM Client", f"{client.name}: please call")],
		)

	def test_a_notification_needs_recipients_or_a_role(self):
		action = SendCRMNotification()
		with self.assertRaises(frappe.ValidationError):
			action.validate({"notification_text": "Hi"}, "CRM Client")
		with self.assertRaises(frappe.ValidationError):
			action.validate({"role": "No Such Role", "notification_text": "Hi"}, "CRM Client")

	def test_a_client_notification_opens_the_contact_page(self):
		client = make_client("ReminderRoute")
		SendCRMNotification().execute(
			client, {"recipients": ["Administrator"], "notification_text": "Hi"}, {}
		)

		frappe.set_user("Administrator")
		routes = [(n["route_name"], n["reference_name"]) for n in get_notifications()]
		self.assertIn(("Contact", client.name), routes)
