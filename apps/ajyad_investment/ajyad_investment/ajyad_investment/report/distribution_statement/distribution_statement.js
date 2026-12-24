// Copyright (c) 2026, Ajyad Capital

frappe.query_reports["Distribution Statement"] = {
	filters: [
		{ fieldname: "product", label: __("Product"), fieldtype: "Link", options: "Investment Product", reqd: 1 },
		{ fieldname: "period_label", label: __("Period Label"), fieldtype: "Data" },
		{ fieldname: "client", label: __("Client"), fieldtype: "Link", options: "CRM Deal" },
		{ fieldname: "submitted_only", label: __("Submitted Only"), fieldtype: "Check" }
	]
};
