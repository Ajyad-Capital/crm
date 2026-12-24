// Ajyad: Prospect page (CRM Lead). Synced into a CRM Form Script record on migrate.
// Convert to Client (spec 4.2): asks for each company contact's related-party roles,
// then calls the server conversion, which runs every rule again.

const COMPANY_TYPES = ["Corporate", "Trust", "Endowment"];
const ROLES = [
	"Authorised Signatory",
	"Director",
	"Shareholder",
	"UBO",
	"Authorised to Receive Information"
];

class CRMLead {
	onLoad() {
		this._setActions();
	}

	client_type() {
		this._setActions();
	}

	converted_client() {
		this._setActions();
	}

	// CRM's own "Convert to Deal" is refused on the server for typed prospects;
	// send the user to Convert to Client instead.
	async convertToDeal(lead, deal, closeModal) {
		if (!this.doc.client_type) return;
		closeModal?.();
		await this.doc.trigger("_convertToClient");
		throw new Error(__("Prospects with a client type are converted with Convert to Client."));
	}

	_setActions() {
		if (!this.doc.client_type || this.doc.converted_client) {
			this.actions = this.doc.converted_client
				? [
						{
							label: __("Open Client"),
							onClick: () =>
								router.push({ name: "Deal", params: { dealId: this.doc.converted_client } })
						}
					]
				: [];
			return;
		}
		this.actions = [
			{
				label: __("Convert to Client"),
				onClick: async () => await this.doc.trigger("_convertToClient")
			}
		];
	}

	async _convertToClient() {
		let relatedParties = [];
		if (COMPANY_TYPES.includes(this.doc.client_type)) {
			const people = await call("ajyad_investment.conversion.conversion_contacts", {
				prospect: this.doc.name
			});
			if (!people?.length) {
				throwError(__("Link the organization's people before converting: a company client needs a related party."));
			}
			const result = await formDialog({
				title: __("Convert to Client"),
				tabs: [
					{
						name: "people",
						label: "",
						sections: people.map((person, i) => ({
							name: `person_${i}`,
							label: person.contact_name || person.contact,
							columns: [
								{
									name: `roles_${i}`,
									fields: ROLES.map((role, r) => ({
										fieldname: `p${i}_role${r}`,
										fieldtype: "Check",
										label: __(role)
									}))
								},
								{
									name: `terms_${i}`,
									fields: [
										{
											fieldname: `p${i}_ownership`,
											fieldtype: "Percent",
											label: __("Ownership %"),
											depends_on: `eval:doc.p${i}_role2 || doc.p${i}_role3`
										},
										{
											fieldname: `p${i}_signing`,
											fieldtype: "Select",
											label: __("Signing Authority"),
											options: "\nSole\nJoint\nN/A",
											depends_on: `eval:doc.p${i}_role0`
										}
									]
								}
							]
						}))
					}
				],
				submitLabel: __("Convert"),
				cancelLabel: __("Cancel")
			});
			if (!result) return;
			relatedParties = people
				.map((person, i) => ({
					contact: person.contact,
					roles: ROLES.filter((_, r) => result[`p${i}_role${r}`]),
					ownership_percent: result[`p${i}_ownership`] || null,
					signing_authority: result[`p${i}_signing`] || null
				}))
				.filter((row) => row.roles.length);
		} else {
			const ok = await formDialog({
				title: __("Convert to Client"),
				fields: [
					{
						fieldname: "note",
						fieldtype: "HTML",
						options: `<p class="text-base text-ink-gray-7">${__("Create a client from this prospect and issue its CIF?")}</p>`
					}
				],
				submitLabel: __("Convert"),
				cancelLabel: __("Cancel")
			});
			if (!ok) return;
		}

		let client;
		try {
			client = await call("ajyad_investment.conversion.convert_to_client", {
				prospect: this.doc.name,
				related_parties: relatedParties
			});
		} catch (err) {
			throwError(err.messages?.join("\n") || err.message || __("Could not convert this prospect."));
		}
		toast.success(__("Client created"));
		router.push({ name: "Deal", params: { dealId: client } });
	}
}
