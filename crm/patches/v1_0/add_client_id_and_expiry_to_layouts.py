import json

import frappe

# field to add -> field it goes after (None = first in the column)
SIDE_PANEL = {"client_id": None, "id_card_expiry": "id_card_number", "passport_expiry": "passport_number"}
QUICK_ENTRY = {"id_card_expiry": "id_card_number", "passport_expiry": "passport_number"}


def execute():
	"""Show the Client ID and the ID card / passport expiry dates on existing sites.

	The default layouts in `crm/install.py` are only seeded when missing, so saved layouts need the new
	fields added. A field already in the layout is left where it is.
	"""
	add_fields("CRM Client-Side Panel", SIDE_PANEL)
	add_fields("CRM Client-Quick Entry", QUICK_ENTRY)


def add_fields(layout_name, fields):
	if not frappe.db.exists("CRM Fields Layout", layout_name):
		return

	doc = frappe.get_doc("CRM Fields Layout", layout_name)
	try:
		layout = json.loads(doc.layout or "[]")
	except ValueError:
		return

	columns = [column for section in layout for column in section.get("columns") or []]
	if not columns:
		return

	present = {field for column in columns for field in column.get("fields") or []}
	changed = False
	for fieldname, after in fields.items():
		if fieldname in present:
			continue

		column = next((c for c in columns if after in (c.get("fields") or [])), columns[0])
		column_fields = column.setdefault("fields", [])
		column_fields.insert(column_fields.index(after) + 1 if after in column_fields else 0, fieldname)
		present.add(fieldname)
		changed = True

	if changed:
		doc.layout = json.dumps(layout)
		doc.save(ignore_permissions=True)
