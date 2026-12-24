"""Each product's NAV, updated every month."""

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, today

from ajyad_investment.products import add_nav, get_nav_history, remove_nav
from ajyad_investment.tests.utils import make_product


class TestNAV(IntegrationTestCase):
	def test_latest_nav_follows_the_newest_month(self):
		product = make_product("Dummy NAV Fund 1")
		add_nav(product, "2026-02-28", 102.5)
		add_nav(product, "2026-01-31", 100)  # added out of order
		doc = frappe.get_doc("Investment Product", product)
		self.assertEqual((doc.latest_nav, str(doc.latest_nav_date)), (102.5, "2026-02-28"))
		self.assertEqual([str(r.nav_date) for r in doc.nav_history], ["2026-01-31", "2026-02-28"])

	def test_history_is_newest_first_with_monthly_change(self):
		product = make_product("Dummy NAV Fund 2")
		add_nav(product, "2026-01-31", 100)
		add_nav(product, "2026-02-28", 110)
		rows = get_nav_history(product)
		self.assertEqual([r["nav"] for r in rows], [110, 100])
		self.assertAlmostEqual(rows[0]["change_percent"], 10)
		self.assertIsNone(rows[1]["change_percent"])

	def test_one_nav_per_month(self):
		product = make_product("Dummy NAV Fund 3")
		add_nav(product, "2026-03-01", 100)
		with self.assertRaises(frappe.ValidationError):
			add_nav(product, "2026-03-31", 101)

	def test_nav_must_be_positive_and_not_in_the_future(self):
		product = make_product("Dummy NAV Fund 4")
		for nav_date, nav in (("2026-01-31", 0), ("2026-01-31", -5), (add_days(today(), 40), 100)):
			with self.subTest(nav_date=nav_date, nav=nav), self.assertRaises(frappe.ValidationError):
				add_nav(product, nav_date, nav)

	def test_removing_the_newest_moves_latest_back(self):
		product = make_product("Dummy NAV Fund 5")
		add_nav(product, "2026-01-31", 100)
		add_nav(product, "2026-02-28", 105)
		newest = get_nav_history(product)[0]["name"]
		remove_nav(product, newest)
		doc = frappe.get_doc("Investment Product", product)
		self.assertEqual(doc.latest_nav, 100)
		remove_nav(product, get_nav_history(product)[0]["name"])
		doc.reload()
		self.assertFalse(doc.latest_nav)

	def test_needs_write_access(self):
		product = make_product("Dummy NAV Fund 6")
		frappe.set_user("Guest")
		try:
			with self.assertRaises(frappe.PermissionError):
				add_nav(product, "2026-01-31", 100)
		finally:
			frappe.set_user("Administrator")
