import json

import frappe

from crm.fcrm.doctype.crm_client.crm_client import update_document_statuses

# field to add -> field it goes after
SIDE_PANEL = {
	"document_status": "passport_expiry",
	"expiring_documents": "document_status",
	"next_expiry": "expiring_documents",
}

NEEDS_DOCUMENTS_VIEW = {
	"label": "Needs Documents",
	"filters": {"document_status": ["in", ["Expired", "Expiring Soon"]]},
	"order_by": "next_expiry asc",
	"columns": [
		{"label": "Name", "type": "Data", "key": "full_name", "width": "17rem"},
		{"label": "Document Status", "type": "Select", "key": "document_status", "width": "10rem"},
		{"label": "Expiring Documents", "type": "Select", "key": "expiring_documents", "width": "10rem"},
		{"label": "Next Expiry", "type": "Date", "key": "next_expiry", "width": "9rem"},
		{"label": "Email", "type": "Data", "key": "email", "width": "12rem"},
		{"label": "Phone", "type": "Data", "key": "phone", "width": "12rem"},
		{"label": "Account ID", "type": "Data", "key": "account_id", "width": "12rem"},
		{"label": "Status", "type": "Select", "key": "status", "width": "8rem"},
	],
	"rows": [
		"name",
		"full_name",
		"image",
		"document_status",
		"expiring_documents",
		"next_expiry",
		"email",
		"phone",
		"account_id",
		"status",
		"modified",
	],
}


def execute():
	"""Set up document status tracking of CRM Clients on existing sites.

	Fills Document Status, Expiring Documents and Next Expiry for every client, shows them in the
	Details panel, adds a Document Status quick filter and a public "Needs Documents" view.
	"""
	update_document_statuses()
	add_to_side_panel()
	add_quick_filter()
	add_needs_documents_view()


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
	if not columns:
		return

	present = {field for column in columns for field in column.get("fields") or []}
	changed = False
	for fieldname, after in SIDE_PANEL.items():
		if fieldname in present:
			continue

		column = next((c for c in columns if after in (c.get("fields") or [])), columns[0])
		column_fields = column.setdefault("fields", [])
		column_fields.insert(
			column_fields.index(after) + 1 if after in column_fields else len(column_fields), fieldname
		)
		present.add(fieldname)
		changed = True

	if changed:
		doc.layout = json.dumps(layout)
		doc.save(ignore_permissions=True)


def add_quick_filter():
	name = frappe.db.get_value("CRM Global Settings", {"dt": "CRM Client"})
	if not name:
		return

	quick_filters = json.loads(frappe.db.get_value("CRM Global Settings", name, "json") or "[]")
	if "document_status" not in quick_filters:
		quick_filters.append("document_status")
		frappe.db.set_value("CRM Global Settings", name, "json", json.dumps(quick_filters))


def add_needs_documents_view():
	view = NEEDS_DOCUMENTS_VIEW
	if frappe.db.exists("CRM View Settings", {"dt": "CRM Client", "label": view["label"]}):
		return

	frappe.get_doc(
		{
			"doctype": "CRM View Settings",
			"label": view["label"],
			"dt": "CRM Client",
			"type": "list",
			"route_name": "Contacts",
			"public": 1,
			"user": "",
			"filters": json.dumps(view["filters"]),
			"order_by": view["order_by"],
			"columns": json.dumps(view["columns"]),
			"rows": json.dumps(view["rows"]),
		}
	).insert(ignore_permissions=True)
