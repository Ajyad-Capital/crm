import frappe

from ajyad_investment.client_list import refresh


def execute():
	"""Fill the client list's country and total commitment on clients saved before they existed."""
	for client in frappe.get_all("CRM Deal", filters={"client_type": ["is", "set"]}, pluck="name"):
		refresh(client)
