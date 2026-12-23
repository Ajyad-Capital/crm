import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.client_statuses import setup_client_statuses
from ajyad_investment.tests.utils import client, make_person


class TestClientStatuses(IntegrationTestCase):
	def test_exactly_the_four_statuses_exist(self):
		statuses = {
			d.name: d.type for d in frappe.get_all("CRM Deal Status", fields=["name", "type"])
		}
		self.assertEqual(
			statuses, {"Active": "Open", "Dormant": "On Hold", "Suspended": "On Hold", "Closed": "Won"}
		)

	def test_new_client_is_active(self):
		doc = client("Individual", [make_person("Dummy S1")]).insert()
		self.assertEqual(doc.status, "Active")
		self.assertFalse(doc.closed_date)

	def test_closing_a_client_records_the_date_without_a_lost_reason(self):
		doc = client("Individual", [make_person("Dummy S2")]).insert()
		doc.status = "Closed"
		doc.save()
		self.assertTrue(doc.closed_date)

	def test_setup_keeps_a_status_that_deals_still_use(self):
		frappe.get_doc({"doctype": "CRM Deal Status", "deal_status": "Dummy Legacy", "type": "Open"}).insert()
		frappe.get_doc({"doctype": "CRM Deal", "status": "Dummy Legacy"}).insert()
		frappe.get_doc({"doctype": "CRM Deal Status", "deal_status": "Dummy Unused", "type": "Open"}).insert()

		setup_client_statuses()

		self.assertTrue(frappe.db.exists("CRM Deal Status", "Dummy Legacy"))
		self.assertFalse(frappe.db.exists("CRM Deal Status", "Dummy Unused"))
