import json

import frappe

from crm.install import add_documents_follow_up_role


def execute():
	"""Set up document reminders for CRM Clients on existing sites.

	Creates the Documents Follow-up role and shows Reminders Done For in the Details panel, after
	Next Expiry. The reminder flow itself is an Automation Flow, configured per site.
	"""
	add_documents_follow_up_role()
	add_to_side_panel()


def add_to_side_panel():
	name = "CRM Client-Side Panel"
	if not frappe.db.exists("CRM Fields Layout", name):
		return

	doc = frappe.get_doc("CRM Fields Layout", name)
	try:
		layout = json.loads(doc.layout or "[]")
	except ValueError:
		return

	columns = [column for section in layout for column in section.get("columns") or []]
	if not columns or any("reminders_done_for" in (column.get("fields") or []) for column in columns):
		return

	column = next((c for c in columns if "next_expiry" in (c.get("fields") or [])), columns[0])
	fields = column.setdefault("fields", [])
	fields.insert(
		fields.index("next_expiry") + 1 if "next_expiry" in fields else len(fields), "reminders_done_for"
	)
	doc.layout = json.dumps(layout)
	doc.save(ignore_permissions=True)
