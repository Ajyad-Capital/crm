# Copyright (c) 2026, Ajyad Capital and contributors
# For license information, please see license.txt

"""Set up the Automation Flow that emails CRM Clients whose documents have expired.

The flow is site data, not code. `bench migrate` sets it up once per site through a patch
(`setup_default_reminder_flow`), with draft email templates and limited to Employees. It can also be
created by hand, e.g. with other templates or scope:

	bench --site <site> execute crm.automation.document_reminders.create_reminder_flow --kwargs "{
		'id_card_template': '<Email Template>',
		'passport_template': '<Email Template>',
		'both_template': '<Email Template>',
	}"

Either way it is created disabled; review the templates and filters, then switch it on from Settings > Workflow Automations once the templates, the
outgoing mailbox and the Documents Follow-up role are ready.

On each run of the schedule, every Expired client with an email that has not finished a sequence
for its current documents gets a reminder using the template for its Expiring Documents, then two
more `wait` apart. After the last one, users with the follow-up role are alerted in the CRM and the
client is marked done in Reminders Done For, so the sequence is not repeated until its documents or
their expiry change. A client who renews during a wait drops out of the filters, which stops the run.
"""

import json

import frappe
from frappe import _

from crm.install import DOCUMENTS_FOLLOW_UP_ROLE

FLOW_TITLE = "Client document reminders"
# Sunday to Thursday at 10:00, site time
DEFAULT_SCHEDULE = "0 10 * * 0-4"

# What Reminders Done For is set to, and what the flow's condition compares it with. The condition
# is evaluated by safe_eval, which has no str(), so it formats with % instead; both render a date
# as YYYY-MM-DD and a missing value as None.
DONE_FOR_TEMPLATE = "{{ doc.expiring_documents }} · {{ doc.next_expiry }}"
NOT_DONE_CONDITION = 'doc.reminders_done_for != "%s · %s" % (doc.expiring_documents or "", doc.next_expiry)'

ALERT_TEXT = (
	"{{{{ doc.full_name }}}} ({{{{ doc.name }}}}): no updated {{{{ doc.expiring_documents }}}} after "
	"{reminders} reminders - please call"
)

# The templates set up with the default flow: name and the documents they ask for. Draft wording and
# links, to be replaced in Email Template before the flow is switched on.
DEFAULT_TEMPLATES = {
	"ID Card": ("Document Reminder - ID Card", "ID card"),
	"Passport": ("Document Reminder - Passport", "passport"),
	"Both": ("Document Reminder - ID Card and Passport", "ID card and passport"),
}
DEFAULT_CLIENT_TYPES = ["Employee"]


def setup_default_reminder_flow():
	"""Create the draft email templates and the reminder flow (disabled), unless they exist.

	Existing templates and an existing flow are left as they are, so edits made on the site are kept.
	"""
	for name, documents in DEFAULT_TEMPLATES.values():
		if not frappe.db.exists("Email Template", name):
			frappe.get_doc(get_default_template(name, documents)).insert(ignore_permissions=True)

	if frappe.db.exists("Automation Flow", {"title": FLOW_TITLE}):
		return None

	return create_reminder_flow(
		*(name for name, _documents in DEFAULT_TEMPLATES.values()),
		client_types=DEFAULT_CLIENT_TYPES,
	)


def get_default_template(name, documents):
	slug = documents.replace(" ", "-").lower()
	return {
		"doctype": "Email Template",
		"name": name,
		"subject": f"[DRAFT] Please update your {documents}",
		"use_html": 1,
		"response_html": (
			"<p>[DRAFT - replace this wording and the link below before switching on the reminders]</p>"
			"<p>Dear {{ doc.full_name }},</p>"
			f"<p>Our records show that your {documents} on file has expired. Please share the updated "
			f'document using this link: <a href="https://example.com/journey/{slug}">'
			f"https://example.com/journey/{slug}</a></p>"
			"<p>Thank you,<br>Ajyad Capital</p>"
		),
	}


def create_reminder_flow(
	id_card_template: str,
	passport_template: str,
	both_template: str,
	schedule: str = DEFAULT_SCHEDULE,
	reminders: int = 3,
	wait: int = 7,
	wait_unit: str = "Days",
	client_types: list | str | None = None,
	client_statuses: list | str | None = None,
	only_email: str | None = None,
	title: str = FLOW_TITLE,
):
	"""Create the document reminder flow, disabled, and return its name.

	`client_types` / `client_statuses` limit it to those Type / Status values. `only_email` limits it
	to the client with that email, for testing.
	"""
	frappe.only_for("System Manager")

	if frappe.db.exists("Automation Flow", {"title": title}):
		frappe.throw(
			_("An Automation Flow named {0} already exists. Delete or rename it first.").format(title)
		)

	templates = {"ID Card": id_card_template, "Passport": passport_template, "Both": both_template}
	for template in templates.values():
		if not frappe.db.exists("Email Template", template):
			frappe.throw(_("Email Template {0} not found").format(template))

	reminders = int(reminders)
	if reminders < 1:
		frappe.throw(_("Send at least one reminder"))

	flow = frappe.get_doc(
		{
			"doctype": "Automation Flow",
			"title": title,
			"document_type": "CRM Client",
			"enabled": 0,
			"trigger_type": "Scheduled",
			"cron_expression": schedule,
			"filters": json.dumps(get_filters(client_types, client_statuses, only_email)),
			"condition": NOT_DONE_CONDITION,
			"revalidate_on_run": 1,
			"stop_on_error": 1,
			"run_as": "Automation User",
			"automation_user": "Administrator",
			"actions": get_steps(templates, reminders, int(wait), wait_unit),
		}
	).insert(ignore_permissions=True)
	return flow.name


def get_filters(client_types=None, client_statuses=None, only_email=None):
	# Rows, not a dict: the engine evaluates [field, operator, value] rows and ignores a dict
	filters = [["document_status", "=", "Expired"], ["email", "is", "set"]]
	if only_email:
		filters[1] = ["email", "=", only_email]
	if client_types:
		filters.append(["type", "in", frappe.parse_json(client_types)])
	if client_statuses:
		filters.append(["status", "in", frappe.parse_json(client_statuses)])
	return filters


def get_steps(templates, reminders, wait, wait_unit):
	steps = []
	for reminder in range(reminders):
		if reminder:
			steps.append({"step_type": "Wait", "params": json.dumps({"value": wait, "unit": wait_unit})})
		# One email per reminder: the one for the documents the client needs now
		for documents, template in templates.items():
			steps.append(
				{
					"action_type": "SendCRMEmail",
					"params": json.dumps({"email_template": template}),
					"step_condition": f'doc.expiring_documents == "{documents}"',
				}
			)
	steps.append(
		{
			"action_type": "SendCRMNotification",
			"params": json.dumps(
				{
					"role": DOCUMENTS_FOLLOW_UP_ROLE,
					"notification_text": ALERT_TEXT.format(reminders=reminders),
				}
			),
		}
	)
	steps.append(
		{
			"action_type": "SetFieldValue",
			"params": json.dumps({"field": "reminders_done_for", "value": DONE_FOR_TEMPLATE}),
		}
	)
	return steps
