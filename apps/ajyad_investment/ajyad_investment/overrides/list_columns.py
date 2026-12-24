"""Default list columns for Clients and Prospects in /crm (spec 7), via extend_doctype_class."""


class ClientList:
	@staticmethod
	def default_list_data():
		def column(label, key, type="Data", width="10rem", **kw):
			return {"label": label, "key": key, "type": type, "width": width, **kw}

		columns = [
			column("CIF", "cif", width="7rem"),
			column("Client Name", "client_name", width="14rem"),
			column("Client Type", "client_type", "Select", width="8rem"),
			column("Status", "status", "Link", options="CRM Deal Status", width="8rem"),
			column("Country", "client_country", "Link", options="Country", width="9rem"),
			column("Relationship Manager", "deal_owner", "Link", options="User", width="11rem"),
			column("Client Since", "client_since", "Date", width="8rem"),
			column("Total Commitment", "total_commitment", "Small Text", width="14rem"),
		]
		rows = [
			"name",
			"cif",
			"client_name",
			"client_type",
			"status",
			"client_country",
			"deal_owner",
			"client_since",
			"total_commitment",
			"organization",
			"currency",
			"sla_status",
			"response_by",
			"first_response_time",
			"first_responded_on",
			"modified",
			"_assign",
		]
		return {"columns": columns, "rows": rows}


class ProspectList:
	@staticmethod
	def default_list_data():
		from crm.fcrm.doctype.crm_lead.crm_lead import CRMLead

		data = CRMLead.default_list_data()
		data["columns"].insert(
			1, {"label": "Client Type", "type": "Select", "key": "client_type", "width": "8rem"}
		)
		data["rows"].append("client_type")
		return data
