# Copyright (c) 2026, Ajyad Capital and contributors
# See license.txt

import json

import frappe
from frappe.automation_engine.dispatch import matches_rule

from crm.automation.document_reminders import (
	DEFAULT_TEMPLATES,
	DONE_FOR_TEMPLATE,
	FLOW_TITLE,
	create_reminder_flow,
	setup_default_reminder_flow,
)
from crm.tests import CRMTestCase

TEMPLATES = {
	"id_card_template": "Reminder Flow Test - ID Card",
	"passport_template": "Reminder Flow Test - Passport",
	"both_template": "Reminder Flow Test - Both",
}


def make_client(full_name, **values):
	return frappe.get_doc({"doctype": "CRM Client", "full_name": full_name, **values}).insert()


def create_flow(**kwargs):
	return frappe.get_doc("Automation Flow", create_reminder_flow(**{**TEMPLATES, **kwargs}))


class TestDocumentReminderFlow(CRMTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		for template in TEMPLATES.values():
			if not frappe.db.exists("Email Template", template):
				frappe.get_doc(
					{"doctype": "Email Template", "name": template, "subject": template, "response": "Hi"}
				).insert(ignore_permissions=True)

	def test_flow_is_created_disabled_on_the_working_day_schedule(self):
		flow = create_flow(title="Reminder Flow Test Schedule")
		self.assertEqual(
			(flow.enabled, flow.document_type, flow.trigger_type, flow.cron_expression),
			(0, "CRM Client", "Scheduled", "0 10 * * 0-4"),
		)

	def test_steps_send_one_email_per_reminder_then_alert_and_mark_done(self):
		flow = create_flow(title="Reminder Flow Test Steps")
		steps = [(step.step_type or "Action", step.action_type) for step in flow.actions]
		emails = [("Action", "SendCRMEmail")] * 3
		wait = [("Wait", None)]
		self.assertEqual(
			steps,
			[
				*emails,
				*wait,
				*emails,
				*wait,
				*emails,
				("Action", "SendCRMNotification"),
				("Action", "SetFieldValue"),
			],
		)
		self.assertEqual(json.loads(flow.actions[3].params), {"value": 7, "unit": "Days"})
		self.assertIn("after 3 reminders", json.loads(flow.actions[-2].params)["notification_text"])

	def test_flow_picks_expired_clients_until_their_sequence_is_done(self):
		flow = create_flow(title="Reminder Flow Test Matching")
		client = make_client(
			"ReminderFlowExpired", email="reminder.flow@example.com", passport_expiry="2000-01-01"
		)
		self.assertTrue(matches_rule(flow, client))

		client.reminders_done_for = frappe.render_template(DONE_FOR_TEMPLATE, {"doc": client})
		self.assertFalse(matches_rule(flow, client))

		# a new expiry is a new sequence
		client.passport_expiry = "2001-01-01"
		client.save()
		self.assertTrue(matches_rule(flow, client))

	def test_flow_skips_clients_without_email_or_not_expired(self):
		flow = create_flow(title="Reminder Flow Test Skips")
		self.assertFalse(matches_rule(flow, make_client("ReminderFlowNoEmail", passport_expiry="2000-01-01")))
		self.assertFalse(
			matches_rule(
				flow,
				make_client(
					"ReminderFlowValid", email="reminder.valid@example.com", passport_expiry="2099-01-01"
				),
			)
		)

	def test_scope_filters(self):
		flow = create_flow(
			title="Reminder Flow Test Scope",
			client_types=["Client"],
			client_statuses=["Approved"],
			only_email="reminder.scope@example.com",
		)
		in_scope = make_client(
			"ReminderFlowScope",
			email="reminder.scope@example.com",
			type="Client",
			status="Approved",
			passport_expiry="2000-01-01",
		)
		self.assertTrue(matches_rule(flow, in_scope))
		in_scope.type = "Employee"
		self.assertFalse(matches_rule(flow, in_scope))

	def test_missing_template_or_existing_flow_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			create_flow(title="Reminder Flow Test Missing", id_card_template="No Such Template")

		create_flow(title="Reminder Flow Test Twice")
		with self.assertRaises(frappe.ValidationError):
			create_flow(title="Reminder Flow Test Twice")


class TestDefaultReminderFlow(CRMTestCase):
	def setUp(self):
		# start from a site that has neither, as before the patch; rolled back after the test
		for name in frappe.get_all("Automation Flow", filters={"title": FLOW_TITLE}, pluck="name"):
			frappe.delete_doc("Automation Flow", name, force=True, ignore_permissions=True)
		for name, _documents in DEFAULT_TEMPLATES.values():
			frappe.delete_doc_if_exists("Email Template", name, force=True)

	def test_sets_up_draft_templates_and_a_disabled_flow_for_employees(self):
		flow = frappe.get_doc("Automation Flow", setup_default_reminder_flow())

		templates = [name for name, _documents in DEFAULT_TEMPLATES.values()]
		for template in templates:
			self.assertTrue(frappe.db.get_value("Email Template", template, "subject").startswith("[DRAFT]"))
		used = [json.loads(step.params).get("email_template") for step in flow.actions[:3]]
		self.assertEqual(used, templates)
		self.assertEqual(flow.enabled, 0)
		self.assertIn(["type", "in", ["Employee"]], json.loads(flow.filters))

	def test_leaves_an_existing_flow_and_edited_templates_alone(self):
		setup_default_reminder_flow()
		template = DEFAULT_TEMPLATES["Passport"][0]
		frappe.db.set_value("Email Template", template, "subject", "Edited on the site")

		self.assertIsNone(setup_default_reminder_flow())
		self.assertEqual(frappe.db.count("Automation Flow", {"title": FLOW_TITLE}), 1)
		self.assertEqual(frappe.db.get_value("Email Template", template, "subject"), "Edited on the site")
