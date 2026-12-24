"""Spec 7: the Product overview and the two reports, with what each role may read (section 8)."""

import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.ajyad_investment.report.client_portfolio import client_portfolio
from ajyad_investment.ajyad_investment.report.distribution_statement import distribution_statement
from ajyad_investment.distributions import generate_distributions, product_overview, submit_distributions
from ajyad_investment.tests.utils import deposit, make_product, make_subscription, make_user

PERIOD = ("Q1 Report Dummy", "2026-05-08", "2026-08-06")  # 90 days


class TestProductReports(IntegrationTestCase):
	@classmethod
	def setUpClass(cls):
		super().setUpClass()
		frappe.set_user("Administrator")
		cls.product = make_product("Dummy Report Fund")
		cls.a = make_subscription("R1a", cls.product, commitment=500_000)
		cls.b = make_subscription("R1b", cls.product, commitment=200_000)
		make_subscription("R1c", cls.product, commitment=50_000, status="Matured")
		deposit(cls.a.name, 100_000, "2026-05-01")
		deposit(cls.b.name, 120_000, "2026-06-22")
		generate_distributions(cls.product, *PERIOD)
		submit_distributions(cls.product, PERIOD[0])

	def tearDown(self):
		frappe.set_user("Administrator")

	def test_product_overview(self):
		data = product_overview(self.product)
		self.assertEqual(data["subscribers"], 2)
		self.assertEqual(data["total_commitment"], 700_000)
		self.assertEqual(data["funds_received"], 220_000)
		[period] = data["periods"]
		self.assertEqual((period.period_label, period.docstatus, period["count"]), (PERIOD[0], 1, 2))
		self.assertEqual(period.amount, 4000)  # 2,500 + 1,500

	def test_client_portfolio(self):
		_, rows = client_portfolio.execute({"product": self.product})
		by_sub = {r["subscription"]: r for r in rows}
		self.assertEqual(len(rows), 3)
		row = by_sub[self.a.name]
		self.assertEqual(
			(row["commitment_amount"], row["funds_received"], row["balance_to_pay"], row["distributions_to_date"]),
			(500_000, 100_000, 400_000, 2500),
		)
		self.assertIn("cif", row)  # blank here: test clients are made without conversion
		_, active = client_portfolio.execute({"product": self.product, "status": "Active"})
		self.assertEqual(len(active), 2)

	def test_distribution_statement(self):
		_, rows = distribution_statement.execute({"product": self.product, "period_label": PERIOD[0]})
		self.assertEqual(sorted((r.days, r.gross_amount) for r in rows), [(45, 1500), (90, 2500)])
		self.assertTrue(all(r.status == "Submitted" and "cif" in r for r in rows))
		with self.assertRaises(frappe.ValidationError):
			distribution_statement.execute({})

	def test_every_section_8_role_can_read_the_reports(self):
		users = {
			role: make_user(email, [role])
			for email, role in (
				("dummy.report.sales@example.com", "Sales User"),
				("dummy.report.compliance@example.com", "Compliance"),
			)
		}
		for role, user in users.items():
			with self.subTest(role=role):
				frappe.set_user(user)
				self.assertEqual(len(distribution_statement.execute({"product": self.product})[1]), 2)
				self.assertEqual(len(client_portfolio.execute({"product": self.product})[1]), 3)
				self.assertEqual(product_overview(self.product)["subscribers"], 2)

	def test_a_user_without_crm_roles_is_refused(self):
		frappe.set_user(make_user("dummy.report.nobody@example.com", []))
		# Refused at the first read, not by a later lookup.
		frappe.clear_messages()
		with self.assertRaises(frappe.PermissionError):
			client_portfolio.execute({})
		self.assertIn("Client Subscription", str(frappe.message_log))
		for run in (
			lambda: client_portfolio.execute({}),
			lambda: distribution_statement.execute({"product": self.product}),
			lambda: product_overview(self.product),
		):
			with self.assertRaises(frappe.PermissionError):
				run()
