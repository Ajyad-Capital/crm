import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.distributions import (
	accrual,
	generate_distributions,
	get_distribution_run,
	gross_distribution,
	submit_distributions,
)
from ajyad_investment.tests.utils import deposit, make_product, make_subscription, make_user

Q1 = ("Q1 Dummy", "2026-05-08", "2026-08-06")  # 90 days
Q2 = ("Q2 Dummy", "2026-08-07", "2026-11-05")  # 90 days


def amounts(names):
	return [frappe.db.get_value("Investment Transaction", n, ["days", "gross_amount", "amount"]) for n in names]


class TestDistributionMaths(IntegrationTestCase):
	"""The spec's test values (section 6): 10% a year, basis 360."""

	def test_spec_values(self):
		for principal, days, expected in (
			(100_000, 90, 2500.00),
			(120_000, 45, 1500.00),
			(100_000, 28, 777.78),
			(60_000, 90, 1500.00),
			(40_000, 90, 1000.00),
		):
			with self.subTest(principal=principal, days=days):
				self.assertEqual(gross_distribution(principal, 10, days, 360), expected)

	def test_spec_dates(self):
		self.assertEqual(accrual("2026-05-01", "2026-05-08", "2026-08-06")[1], 90)
		self.assertEqual(accrual("2026-05-13", "2026-05-08", "2026-08-06")[1], 85)
		self.assertEqual(accrual("2026-08-01", "2026-08-07", "2026-11-05")[1], 90)
		self.assertEqual(accrual("2026-08-30", "2026-08-07", "2026-11-05")[1], 67)

	def test_rounding_is_half_up_to_two_decimals(self):
		self.assertEqual(gross_distribution(100_000, 10, 28, 360), 777.78)  # 777.777...
		self.assertEqual(gross_distribution(9, 10, 5, 360), 0.01)  # 0.0125


class TestGenerateDistributions(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def test_spec_values_through_generation(self):
		product = make_product("Dummy Fund G1")
		a = make_subscription("G1a", product).name
		b = make_subscription("G1b", product).name
		c = make_subscription("G1c", product).name
		d = make_subscription("G1d", product).name
		deposit(a, 100_000, "2026-05-01")  # 90 days
		deposit(b, 120_000, "2026-06-22")  # 45 days
		deposit(c, 100_000, "2026-07-09")  # 28 days
		deposit(d, 60_000, "2026-05-08")  # two deposits on one subscription
		deposit(d, 40_000, "2026-05-02")

		names = generate_distributions(product, *Q1)
		got = sorted((days, gross) for days, gross, _amount in amounts(names))
		self.assertEqual(
			got, sorted([(90, 2500.0), (45, 1500.0), (28, 777.78), (90, 1500.0), (90, 1000.0)])
		)
		self.assertEqual(get_distribution_run(product, Q1[0])["totals"]["amount"], 7277.78)

	def test_spec_date_cases_through_generation(self):
		product = make_product("Dummy Fund G2")
		s = make_subscription("G2", product).name
		deposit(s, 100_000, "2026-05-13")
		self.assertEqual(amounts(generate_distributions(product, *Q1))[0][0], 85)

		product = make_product("Dummy Fund G3")
		s = make_subscription("G3", product).name
		deposit(s, 100_000, "2026-08-30")
		self.assertEqual(amounts(generate_distributions(product, *Q2))[0][0], 67)

	def test_only_submitted_deposits_on_active_subscriptions_by_period_end(self):
		product = make_product("Dummy Fund G4")
		active = make_subscription("G4a", product).name
		exited = make_subscription("G4b", product, status="Fully Exited").name
		counted = deposit(active, 10_000, "2026-06-01").name
		deposit(active, 10_000, "2026-08-07")  # after the period end
		deposit(active, 10_000, "2026-06-01", submit=False)  # draft
		deposit(exited, 10_000, "2026-06-01")

		names = generate_distributions(product, *Q1)
		self.assertEqual(
			[frappe.db.get_value("Investment Transaction", n, "funding_transaction") for n in names], [counted]
		)

	def test_rate_and_basis_are_frozen(self):
		product = make_product("Dummy Fund G5")
		s = make_subscription("G5", product).name
		deposit(s, 100_000, "2026-05-01")
		name = generate_distributions(product, *Q1)[0]

		frappe.db.set_value("Investment Product", product, {"annual_return_percent": 20, "day_count_basis": 365})
		doc = frappe.get_doc("Investment Transaction", name)
		doc.save()
		self.assertEqual((doc.annual_return_percent, doc.day_count_basis, doc.gross_amount), (10, 360, 2500.0))

		doc.annual_return_percent = 20
		with self.assertRaises(frappe.ValidationError):
			doc.save()

	def test_overlapping_period_is_refused(self):
		product = make_product("Dummy Fund G6")
		s = make_subscription("G6", product).name
		deposit(s, 100_000, "2026-05-01")
		generate_distributions(product, *Q1)
		with self.assertRaises(frappe.ValidationError):
			generate_distributions(product, "Overlap", "2026-08-01", "2026-09-01")
		generate_distributions(product, *Q2)  # the next quarter is fine

	def test_adjustment_needs_a_reason_and_changes_the_amount(self):
		product = make_product("Dummy Fund G7")
		s = make_subscription("G7", product).name
		deposit(s, 100_000, "2026-05-01")
		doc = frappe.get_doc("Investment Transaction", generate_distributions(product, *Q1)[0])
		doc.adjustment_amount = -125
		with self.assertRaises(frappe.ValidationError):
			doc.save()
		doc.reload()
		doc.adjustment_amount = -125
		doc.adjustment_reason = "Dummy reason"
		doc.save()
		self.assertEqual(doc.amount, 2375.0)

	def test_typed_amounts_are_recomputed(self):
		product = make_product("Dummy Fund G8")
		s = make_subscription("G8", product).name
		deposit(s, 100_000, "2026-05-01")
		doc = frappe.get_doc("Investment Transaction", generate_distributions(product, *Q1)[0])
		doc.gross_amount = 99_999
		doc.amount = 99_999
		doc.save()
		self.assertEqual((doc.gross_amount, doc.amount), (2500.0, 2500.0))

	def test_distribution_cannot_be_typed_in(self):
		product = make_product("Dummy Fund G9")
		s = make_subscription("G9", product).name
		funding = deposit(s, 100_000, "2026-05-01").name
		with self.assertRaises(frappe.ValidationError):
			frappe.get_doc(
				{
					"doctype": "Investment Transaction",
					"subscription": s,
					"transaction_type": "Distribution",
					"funding_transaction": funding,
					"transaction_date": "2026-08-06",
					"period_start": "2026-05-08",
					"period_end": "2026-08-06",
					"annual_return_percent": 10,
					"day_count_basis": 360,
					"amount": 2500,
				}
			).insert()


class TestSubmitDistributions(IntegrationTestCase):
	def setUp(self):
		frappe.set_user("Administrator")

	def test_submits_all_drafts_together(self):
		product = make_product("Dummy Fund H1")
		for i in range(3):
			deposit(make_subscription(f"H1-{i}", product).name, 100_000, "2026-05-01")
		names = generate_distributions(product, *Q1)
		self.assertEqual(submit_distributions(product, Q1[0]), 3)
		self.assertEqual({frappe.db.get_value("Investment Transaction", n, "docstatus") for n in names}, {1})

	def test_if_one_fails_none_is_submitted(self):
		product = make_product("Dummy Fund H2")
		deposits = [deposit(make_subscription(f"H2-{i}", product).name, 100_000, "2026-05-01") for i in range(3)]
		names = generate_distributions(product, *Q1)
		deposits[1].cancel()  # the middle draft can no longer be submitted; one is submitted before it

		with self.assertRaises(frappe.ValidationError):
			submit_distributions(product, Q1[0])
		self.assertEqual({frappe.db.get_value("Investment Transaction", n, "docstatus") for n in names}, {0})

	def test_a_single_distribution_cannot_be_submitted_alone(self):
		product = make_product("Dummy Fund H3")
		deposit(make_subscription("H3", product).name, 100_000, "2026-05-01")
		doc = frappe.get_doc("Investment Transaction", generate_distributions(product, *Q1)[0])
		with self.assertRaises(frappe.ValidationError):
			doc.submit()

	def test_cancel_and_amend_one_distribution(self):
		product = make_product("Dummy Fund H4")
		deposit(make_subscription("H4", product).name, 100_000, "2026-05-01")
		name = generate_distributions(product, *Q1)[0]
		submit_distributions(product, Q1[0])

		original = frappe.get_doc("Investment Transaction", name)
		with self.assertRaises(frappe.ValidationError):
			original.adjustment_amount = 10
			original.save()  # submitted: no edits
		original.reload()
		original.cancel()

		amended = frappe.copy_doc(original)  # what Amend does in the UI
		amended.docstatus = 0
		amended.amended_from = original.name
		amended.adjustment_amount = -50
		amended.adjustment_reason = "Dummy correction"
		amended.insert()
		amended.submit()
		self.assertEqual(amended.amount, 2450.0)

	def test_sales_user_cannot_generate_or_submit(self):
		product = make_product("Dummy Fund H5")
		deposit(make_subscription("H5", product).name, 100_000, "2026-05-01")
		frappe.set_user(make_user("dummy.sales.h5@example.com", ["Sales User"]))
		try:
			with self.assertRaises(frappe.PermissionError):
				generate_distributions(product, *Q1)
			with self.assertRaises(frappe.PermissionError):
				submit_distributions(product, Q1[0])
		finally:
			frappe.set_user("Administrator")
