# Copyright (c) 2026, Ajyad Capital and contributors
# See license.txt

import frappe
from frappe.utils import getdate

from crm.api.client import get_document_status_counts
from crm.fcrm.doctype.crm_client.crm_client import get_document_status, update_document_statuses
from crm.tests import CRMTestCase

TODAY = "2026-12-08"

# (id card expiry, passport expiry) -> (next expiry, document status, expiring documents), on TODAY
CASES = {
	(None, None): (None, "Missing", ""),
	("2028-01-10", "2030-06-30"): ("2028-01-10", "Valid", ""),
	("2027-05-01", "2026-11-20"): ("2026-11-20", "Expired", "Passport"),
	("2026-12-20", "2029-03-15"): ("2026-12-20", "Expiring Soon", "ID Card"),
	("2026-11-20", "2026-11-20"): ("2026-11-20", "Expired", "Both"),
	("2026-10-01", "2026-12-20"): ("2026-10-01", "Expired", "Both"),
	(None, "2027-02-01"): ("2027-02-01", "Valid", ""),
	(None, "2026-12-01"): ("2026-12-01", "Expired", "Passport"),
	# a document is still valid on its expiry date, and the window ends 30 days out
	(TODAY, None): (TODAY, "Expiring Soon", "ID Card"),
	("2027-01-07", None): ("2027-01-07", "Expiring Soon", "ID Card"),
	("2027-01-08", None): ("2027-01-08", "Valid", ""),
}


def make_client(full_name, **values):
	return frappe.get_doc({"doctype": "CRM Client", "full_name": full_name, **values}).insert()


def expected(next_expiry, status, expiring):
	return (getdate(next_expiry) if next_expiry else None, status, expiring)


class TestClientDocumentStatus(CRMTestCase):
	def test_status_rules(self):
		for (id_card, passport), result in CASES.items():
			with self.subTest(id_card=id_card, passport=passport):
				self.assertEqual(get_document_status(id_card, passport, TODAY), expected(*result))

	def test_saving_a_client_sets_its_document_status(self):
		client = make_client("DocStatusSave", id_card_expiry="2000-01-01", passport_expiry="2099-01-01")
		self.assertEqual(
			(getdate(client.next_expiry), client.document_status, client.expiring_documents),
			(getdate("2000-01-01"), "Expired", "ID Card"),
		)

		client.id_card_expiry = "2098-01-01"
		client.save()
		self.assertEqual((client.document_status, client.expiring_documents or ""), ("Valid", ""))

	def test_daily_update_agrees_with_the_rules(self):
		names = {
			make_client(
				f"DocStatusDaily{index}", id_card_expiry=id_card, passport_expiry=passport
			).name: result
			for index, ((id_card, passport), result) in enumerate(CASES.items())
		}
		# scramble what saving worked out, so only the daily update can put it right
		frappe.db.set_value(
			"CRM Client",
			{"name": ["in", list(names)]},
			{"next_expiry": "1999-01-01", "document_status": "Valid", "expiring_documents": "Both"},
		)

		update_document_statuses(TODAY)

		for name, result in names.items():
			with self.subTest(name=name):
				row = frappe.db.get_value(
					"CRM Client", name, ["next_expiry", "document_status", "expiring_documents"]
				)
				self.assertEqual((row[0], row[1], row[2] or ""), expected(*result))

	def test_daily_update_moves_clients_on_as_days_pass(self):
		client = make_client("DocStatusDays", passport_expiry="2027-03-31")
		for today, status in (
			("2027-02-01", "Valid"),
			("2027-03-15", "Expiring Soon"),
			("2027-04-01", "Expired"),
		):
			update_document_statuses(today)
			self.assertEqual(frappe.db.get_value("CRM Client", client.name, "document_status"), status)

	def test_daily_update_leaves_modified_alone(self):
		client = make_client("DocStatusModified", passport_expiry="2027-03-31")
		modified = frappe.db.get_value("CRM Client", client.name, "modified")
		update_document_statuses("2027-04-01")
		self.assertEqual(frappe.db.get_value("CRM Client", client.name, "modified"), modified)

	def test_counts_each_document_status_among_the_filtered_clients(self):
		for index, (id_card, passport) in enumerate(
			[(None, None), ("2099-01-01", None), ("2000-01-01", None), ("2000-01-01", "2000-01-01")]
		):
			make_client(
				f"DocStatusCount{index}",
				account_id=f"DSC-{index}",
				id_card_expiry=id_card,
				passport_expiry=passport,
			)

		filters = {"account_id": ["like", "DSC-%"], "document_status": "Expired"}
		self.assertEqual(
			get_document_status_counts(filters),
			{"Valid": 1, "Expiring Soon": 0, "Expired": 2, "Missing": 1},
		)
