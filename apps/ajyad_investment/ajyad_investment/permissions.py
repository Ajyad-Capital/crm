"""Section 8 permissions on the standard CRM DocTypes, and Compliance's read-all exemption.

Custom DocPerm replaces a DocType's standard permissions, so the standard ones are copied first
(frappe.permissions.setup_custom_perms) and then the rows for our four roles are set exactly.
Roles not listed here keep what they had.
"""

import frappe

PTYPES = (
	"read", "write", "create", "delete", "submit", "cancel", "amend",
	"report", "export", "import", "print", "email", "share", "mask",
)  # fmt: skip

FULL = {"read", "write", "create", "delete", "report", "export", "import", "print", "email", "share"}
SALES_USER = {"read", "write", "create", "report", "export", "print", "email", "share"}  # no delete
READ = {"read", "report", "print"}

# doctype -> {(role, permlevel): ptypes}
MATRIX = {
	"CRM Lead": {
		("System Manager", 0): FULL,
		("Sales Manager", 0): FULL,
		("Sales User", 0): SALES_USER,
		("Compliance", 0): READ,
	},
	"CRM Deal": {
		("System Manager", 0): FULL | {"mask"},
		("Sales Manager", 0): FULL | {"mask"},
		("Sales User", 0): SALES_USER,
		# Compliance enters bank accounts, which are on the Client, so it needs write here.
		("Compliance", 0): READ | {"write", "mask"},
	},
	"CRM Organization": {
		("System Manager", 0): FULL | {"mask"},
		("Sales Manager", 0): FULL | {"mask"},
		("Sales User", 0): SALES_USER,
		("Compliance", 0): READ | {"mask"},
	},
	"Contact": {
		("System Manager", 0): FULL | {"mask"},
		("System Manager", 1): {"read", "write"},
		("Sales Manager", 0): FULL,
		("Sales User", 0): SALES_USER,
		# Saving a level 1 field needs write at level 0 too.
		("Compliance", 0): READ | {"write", "mask"},
		("Compliance", 1): {"read", "write"},
	},
}


def setup_permissions():
	from frappe.permissions import setup_custom_perms

	for doctype, rows in MATRIX.items():
		setup_custom_perms(doctype)
		for (role, permlevel), ptypes in rows.items():
			name = frappe.db.get_value(
				"Custom DocPerm", {"parent": doctype, "role": role, "permlevel": permlevel, "if_owner": 0}
			)
			doc = (
				frappe.get_doc("Custom DocPerm", name)
				if name
				else frappe.get_doc(
					{"doctype": "Custom DocPerm", "parent": doctype, "parenttype": "DocType",
					 "parentfield": "permissions", "role": role, "permlevel": permlevel}  # fmt: skip
				)
			)
			for ptype in PTYPES:
				doc.set(ptype, int(ptype in ptypes))
			doc.save(ignore_permissions=True)
		frappe.clear_cache(doctype=doctype)


def ensure_compliance_role():
	if not frappe.db.exists("Role", "Compliance"):
		frappe.get_doc({"doctype": "Role", "role_name": "Compliance", "desk_access": 1}).insert(
			ignore_permissions=True
		)


# ------------------------------------------------------------ Compliance reads everything

COMPLIANCE = "Compliance"


def exempt_compliance_from_crm_visibility():
	"""CRM shows non-managers only the prospects and clients they own or are assigned.

	Wrap CRM's rule so it does not apply to a Compliance user, as it does not to a Sales Manager.
	What Compliance may do is then decided by its role permissions alone (read; write on Clients
	for bank accounts; no create or delete).
	Installed at the start of every request and job (before_request, before_job); idempotent.
	"""
	from crm.permissions import org_hierarchy

	if getattr(org_hierarchy, "_ajyad_compliance_exempt", False):
		return

	original_conditions = org_hierarchy.permission_query_conditions
	original_has_permission = org_hierarchy._has_permission

	def permission_query_conditions(user, doctype):
		if COMPLIANCE in frappe.get_roles(user or frappe.session.user):
			return ""
		return original_conditions(user, doctype)

	def _has_permission(doc, ptype, user, doctype):
		if COMPLIANCE in frappe.get_roles(user or frappe.session.user):
			return True
		return original_has_permission(doc, ptype, user, doctype)

	org_hierarchy.permission_query_conditions = permission_query_conditions
	org_hierarchy._has_permission = _has_permission
	org_hierarchy._ajyad_compliance_exempt = True
