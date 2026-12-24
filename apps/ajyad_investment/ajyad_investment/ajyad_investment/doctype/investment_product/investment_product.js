// Investment Product (Desk): overview, and the distribution run of spec 4.8:
// generate drafts for a period, review them with totals, then submit them together.

const DIST = "ajyad_investment.distributions";

frappe.ui.form.on("Investment Product", {
	refresh(frm) {
		if (frm.is_new()) return;
		ajyad_product.render_overview(frm);
		if (frappe.model.can_create("Investment Transaction")) {
			frm.add_custom_button(__("Generate"), () => ajyad_product.generate(frm), __("Distributions"));
		}
		frm.add_custom_button(__("Review"), () => ajyad_product.choose_period(frm), __("Distributions"));
	}
});

const ajyad_product = {
	money(frm, value) {
		return format_currency(value || 0, frm.doc.currency);
	},

	async render_overview(frm) {
		const { message: data } = await frappe.call(`${DIST}.product_overview`, { product: frm.doc.name });
		const periods = data.periods.length
			? data.periods
					.map(
						(p) => `<tr>
							<td>${frappe.utils.escape_html(p.period_label || "")}</td>
							<td>${frappe.datetime.str_to_user(p.period_start)} – ${frappe.datetime.str_to_user(p.period_end)}</td>
							<td>${p.docstatus ? __("Submitted") : __("Draft")}</td>
							<td class="text-right">${p.count}</td>
							<td class="text-right">${ajyad_product.money(frm, p.amount)}</td>
						</tr>`
					)
					.join("")
			: `<tr><td colspan="5" class="text-muted">${__("No distributions yet")}</td></tr>`;
		frm.dashboard.clear_headline();
		frm.dashboard.add_section(
			`<div class="row mb-3">
				<div class="col-sm-4"><div class="text-muted">${__("Subscribers")}</div><h4>${data.subscribers}</h4></div>
				<div class="col-sm-4"><div class="text-muted">${__("Total Commitment")}</div><h4>${ajyad_product.money(frm, data.total_commitment)}</h4></div>
				<div class="col-sm-4"><div class="text-muted">${__("Funds Received")}</div><h4>${ajyad_product.money(frm, data.funds_received)}</h4></div>
			</div>
			<table class="table table-sm">
				<thead><tr><th>${__("Period")}</th><th>${__("Dates")}</th><th>${__("Status")}</th><th class="text-right">${__("Count")}</th><th class="text-right">${__("Amount")}</th></tr></thead>
				<tbody>${periods}</tbody>
			</table>`,
			__("Overview")
		);
	},

	generate(frm) {
		const d = new frappe.ui.Dialog({
			title: __("Generate Distributions"),
			fields: [
				{ fieldname: "period_label", fieldtype: "Data", label: __("Period Label"), reqd: 1, description: __("For example Q1 2026") },
				{ fieldname: "period_start", fieldtype: "Date", label: __("Period Start"), reqd: 1 },
				{ fieldname: "period_end", fieldtype: "Date", label: __("Period End"), reqd: 1 }
			],
			primary_action_label: __("Generate"),
			primary_action: async (values) => {
				await frappe.call({
					method: `${DIST}.generate_distributions`,
					args: { product: frm.doc.name, ...values },
					freeze: true
				});
				d.hide();
				frm.reload_doc();
				ajyad_product.review(frm, values.period_label);
			}
		});
		d.show();
	},

	choose_period(frm) {
		frappe.prompt(
			{ fieldname: "period_label", fieldtype: "Data", label: __("Period Label"), reqd: 1 },
			(values) => ajyad_product.review(frm, values.period_label),
			__("Review Distributions")
		);
	},

	async review(frm, period_label) {
		const { message: run } = await frappe.call(`${DIST}.get_distribution_run`, {
			product: frm.doc.name,
			period_label
		});
		const esc = frappe.utils.escape_html;
		const drafts = run.rows.filter((r) => !r.docstatus).length;
		const rows = run.rows
			.map(
				(r) => `<tr>
					<td><a href="/app/investment-transaction/${encodeURIComponent(r.name)}">${esc(r.name)}</a></td>
					<td>${esc(r.client)}</td>
					<td>${frappe.datetime.str_to_user(r.accrual_start)}</td>
					<td class="text-right">${r.days}</td>
					<td class="text-right">${ajyad_product.money(frm, r.principal_amount)}</td>
					<td class="text-right">${ajyad_product.money(frm, r.gross_amount)}</td>
					<td class="text-right">${ajyad_product.money(frm, r.adjustment_amount)}</td>
					<td class="text-right">${ajyad_product.money(frm, r.amount)}</td>
					<td>${r.docstatus ? __("Submitted") : __("Draft")}</td>
				</tr>`
			)
			.join("");
		const t = run.totals;
		const d = new frappe.ui.Dialog({
			title: __("Distributions: {0}", [esc(period_label)]),
			size: "extra-large",
			fields: [{ fieldname: "table", fieldtype: "HTML" }],
			primary_action_label: drafts && frappe.model.can_submit("Investment Transaction") ? __("Submit {0} Drafts", [drafts]) : null,
			primary_action: drafts
				? () =>
						frappe.confirm(__("Submit all {0} draft distributions of {1}? This cannot be undone without cancelling each one.", [drafts, esc(period_label)]), async () => {
							await frappe.call({
								method: `${DIST}.submit_distributions`,
								args: { product: frm.doc.name, period_label },
								freeze: true
							});
							d.hide();
							frappe.show_alert({ message: __("Distributions submitted"), indicator: "green" });
							frm.reload_doc();
						})
				: null
		});
		d.fields_dict.table.$wrapper.html(
			run.rows.length
				? `<table class="table table-sm">
					<thead><tr><th>${__("Transaction")}</th><th>${__("Client")}</th><th>${__("From")}</th><th class="text-right">${__("Days")}</th><th class="text-right">${__("Principal")}</th><th class="text-right">${__("Gross")}</th><th class="text-right">${__("Adjustment")}</th><th class="text-right">${__("Amount")}</th><th>${__("Status")}</th></tr></thead>
					<tbody>${rows}</tbody>
					<tfoot><tr class="font-weight-bold"><td colspan="4">${__("Total")}</td>
						<td class="text-right">${ajyad_product.money(frm, t.principal_amount)}</td>
						<td class="text-right">${ajyad_product.money(frm, t.gross_amount)}</td>
						<td class="text-right">${ajyad_product.money(frm, t.adjustment_amount)}</td>
						<td class="text-right">${ajyad_product.money(frm, t.amount)}</td><td></td></tr></tfoot>
				</table>`
				: `<p class="text-muted">${__("No distributions for this period.")}</p>`
		);
		if (!drafts || !frappe.model.can_submit("Investment Transaction")) d.get_primary_btn().addClass("hidden");
		d.show();
	}
};
