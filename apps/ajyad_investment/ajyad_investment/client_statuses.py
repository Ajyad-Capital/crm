"""The four client statuses replace Frappe CRM's default deal statuses (owner's decision).

Status types drive CRM behaviour:
- a new deal with no status gets the first status of type Open, so Active is Open;
- moving to a Won status stamps closed_date, so Closed is Won;
- a Lost status demands a lost reason, so no status is Lost.
"""

import frappe

CLIENT_STATUSES = [
	# name, type, colour
	("Active", "Open", "green"),
	("Dormant", "On Hold", "amber"),
	("Suspended", "On Hold", "orange"),
	("Closed", "Won", "gray"),
]


def setup_client_statuses():
	for position, (name, status_type, color) in enumerate(CLIENT_STATUSES, start=1):
		doc = (
			frappe.get_doc("CRM Deal Status", name)
			if frappe.db.exists("CRM Deal Status", name)
			else frappe.new_doc("CRM Deal Status")
		)
		doc.update({"deal_status": name, "type": status_type, "color": color, "position": position})
		doc.save(ignore_permissions=True)

	keep = {name for name, _type, _color in CLIENT_STATUSES}
	for name in frappe.get_all("CRM Deal Status", pluck="name"):
		if name in keep:
			continue
		if frappe.db.exists("CRM Deal", {"status": name}):
			# Deals still use it; the owner moves them to a client status, then migrates again.
			print(f"Deal status {name!r} is still in use and was kept.")
			continue
		try:
			frappe.delete_doc("CRM Deal Status", name, ignore_permissions=True)
		except frappe.LinkExistsError:
			print(f"Deal status {name!r} is linked from another record and was kept.")
