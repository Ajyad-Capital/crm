import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.distributions import generate_distributions, submit_distributions
from ajyad_investment.tests.utils import deposit, make_product, make_subscription


class TestSubscription(IntegrationTestCase):
	def test_deposits_cannot_total_more_than_the_commitment(self):
		product = make_product("Dummy Fund S1")
		s = make_subscription("S1", product, commitment=100_000).name
		deposit(s, 60_000, "2026-05-01")
		deposit(s, 40_000, "2026-05-02")
		with self.assertRaises(frappe.ValidationError):
			deposit(s, 1, "2026-05-03")

	def test_calculated_totals(self):
		product = make_product("Dummy Fund S2")
		s = make_subscription("S2", product, commitment=150_000).name
		deposit(s, 100_000, "2026-05-01")
		deposit(s, 20_000, "2026-05-01", submit=False)  # drafts do not count
		generate_distributions(product, "Q1 Dummy", "2026-05-08", "2026-08-06")
		submit_distributions(product, "Q1 Dummy")

		doc = frappe.get_doc("Client Subscription", s)
		self.assertEqual(doc.funds_received, 100_000)
		self.assertEqual(doc.balance_to_pay, 50_000)
		self.assertEqual(doc.distributions_to_date, 2500)

	def test_commitment_cannot_drop_below_funds_received(self):
		product = make_product("Dummy Fund S3")
		doc = make_subscription("S3", product, commitment=100_000)
		deposit(doc.name, 80_000, "2026-05-01")
		doc.reload()
		doc.commitment_amount = 50_000
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_submitted_deposit_cannot_be_edited(self):
		product = make_product("Dummy Fund S4")
		s = make_subscription("S4", product).name
		doc = deposit(s, 10_000, "2026-05-01")
		doc.amount = 20_000
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_deposit_with_a_submitted_distribution_cannot_be_cancelled(self):
		product = make_product("Dummy Fund S5")
		s = make_subscription("S5", product).name
		doc = deposit(s, 100_000, "2026-05-01")
		generate_distributions(product, "Q1 Dummy", "2026-05-08", "2026-08-06")
		submit_distributions(product, "Q1 Dummy")
		with self.assertRaises(frappe.LinkExistsError):
			doc.cancel()

	def test_subscription_needs_a_client(self):
		product = make_product("Dummy Fund S6")
		deal = frappe.get_doc({"doctype": "CRM Deal"}).insert()
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{
					"doctype": "Client Subscription",
					"client": deal.name,
					"product": product,
					"commitment_amount": 1000,
					"subscription_date": "2026-01-01",
				}
			).insert()
