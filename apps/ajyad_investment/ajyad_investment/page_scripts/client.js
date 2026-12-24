// Ajyad: Client page (CRM Deal). Synced into a CRM Form Script record on migrate.
// Fills the Related Parties tab, and the Related Records panel (documents and subscriptions), with
// links to the Desk forms where they are added and edited.

const escapeHtml = (value) =>
	String(value ?? "").replace(
		/[&<>"']/g,
		(c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
	);

const slug = (doctype) => doctype.toLowerCase().replace(/ /g, "-");

class CRMDeal {
	async onRender() {
		if (!this.doc.client_type || !this.doc.name) return;
		await this.doc.trigger("_renderRelatedRecords");
	}

	async _renderRelatedRecords() {
		let data;
		try {
			data = await call("ajyad_investment.client_summary.client_summary", { client: this.doc.name });
		} catch (err) {
			return;
		}
		const client = encodeURIComponent(this.doc.name);
		const link = (doctype, name, text) =>
			`<a class="underline" target="_blank" href="/app/${slug(doctype)}/${encodeURIComponent(name)}">${escapeHtml(text)}</a>`;
		const addLink = (doctype, label) =>
			`<a class="text-sm text-ink-gray-5 underline" target="_blank" href="/app/${slug(doctype)}/new?client=${client}">${escapeHtml(label)}</a>`;
		const table = (title, rows, headers, render, add) => {
			if (rows === null) return "";
			const body = rows.length
				? rows.map((row) => `<tr>${render(row).map((c) => `<td class="py-1 pr-4">${c}</td>`).join("")}</tr>`).join("")
				: `<tr><td class="py-1 text-ink-gray-5" colspan="${headers.length}">${escapeHtml(__("None yet"))}</td></tr>`;
			return `<div class="mb-5">
				<div class="mb-2 flex items-baseline gap-3"><span class="text-base font-semibold">${escapeHtml(title)}</span>${add || ""}</div>
				<table class="w-full text-left text-base"><thead><tr>${headers
					.map((h) => `<th class="py-1 pr-4 font-medium text-ink-gray-5">${escapeHtml(h)}</th>`)
					.join("")}</tr></thead><tbody>${body}</tbody></table></div>`;
		};
		const money = (currency, amount) =>
			`${escapeHtml(currency || "")} ${Number(amount || 0).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

		const html = [
			table(
				__("Documents"),
				data.documents,
				[__("Document"), __("Status"), __("Expiry Date"), __("For")],
				(d) => [
					link("Client Document", d.name, d.document_type),
					escapeHtml(d.status || ""),
					escapeHtml(d.expiry_date || ""),
					escapeHtml(d.client ? __("Client") : d.contact || d.organization || "")
				],
				addLink("Client Document", __("Add"))
			),
			table(
				__("Subscriptions"),
				data.subscriptions,
				[__("Subscription"), __("Product"), __("Commitment"), __("Status")],
				(s) => [
					link("Client Subscription", s.name, s.name),
					escapeHtml(s.product),
					money(s.currency, s.commitment_amount),
					escapeHtml(s.status || "")
				],
				addLink("Client Subscription", __("Add"))
			)
		].join("");
		this.setFieldHtml("related_records", `<div class="py-2">${html}</div>`);
		const parties = table(
			__("Related Parties"),
			data.related_parties,
			[__("Person"), __("Roles"), __("Ownership %"), __("Signing Authority")],
			(r) => [
				link("Related Party", r.name, r.contact_name || r.contact),
				escapeHtml((r.roles || []).join(", ")),
				r.ownership_percent ? escapeHtml(r.ownership_percent) : "",
				escapeHtml(r.signing_authority || "")
			],
			addLink("Related Party", __("Add"))
		);
		this.setFieldHtml("related_parties_html", `<div class="py-2">${parties}</div>`);
	}
}
