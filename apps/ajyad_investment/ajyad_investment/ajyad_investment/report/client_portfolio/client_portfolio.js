// Copyright (c) 2026, Ajyad Capital

frappe.query_reports["Client Portfolio"] = {
	filters: [
		{ fieldname: "client", label: __("Client"), fieldtype: "Link", options: "CRM Deal" },
		{ fieldname: "product", label: __("Product"), fieldtype: "Link", options: "Investment Product" },
		{
			fieldname: "status",
			label: __("Status"),
			fieldtype: "Select",
			options: "\nActive\nPartially Exited\nFully Exited\nMatured",
			default: "Active"
		},
		{ fieldname: "currency", label: __("Currency"), fieldtype: "Link", options: "Currency" }
	]
};
