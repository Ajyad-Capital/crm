"""One currency for the whole system (spec 5): the one in System Settings."""

import frappe
from frappe.tests import IntegrationTestCase

from ajyad_investment.currency import FALLBACK_CURRENCY, get_system_currency
from ajyad_investment.tests.utils import (
	bank_account,
	client,
	deposit,
	dummy_iban,
	make_person,
	make_product,
	make_subscription,
	other_currency,
)


class TestSystemCurrency(IntegrationTestCase):
	def use_currency(self, currency):
		"""Change System Settings → Currency for this test only."""
		original = frappe.db.get_single_value("System Settings", "currency")
		frappe.db.set_single_value("System Settings", "currency", currency)
		self.addCleanup(frappe.db.set_single_value, "System Settings", "currency", original)

	def test_it_is_the_setup_wizard_currency(self):
		other = other_currency()
		self.use_currency(other)
		self.assertEqual(get_system_currency(), other)

	def test_a_blank_setting_falls_back_to_usd(self):
		self.use_currency(None)
		self.assertEqual(get_system_currency(), FALLBACK_CURRENCY)

	def test_a_product_gets_the_system_currency(self):
		product = make_product("Dummy Currency Fund P1")
		self.assertEqual(frappe.db.get_value("Investment Product", product, "currency"), get_system_currency())

	def test_a_product_in_another_currency_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			make_product("Dummy Currency Fund P2", currency=other_currency())

	def test_subscriptions_and_transactions_are_in_the_system_currency(self):
		product = make_product("Dummy Currency Fund P3")
		subscription = make_subscription("C1", product)
		self.assertEqual(subscription.currency, get_system_currency())
		self.assertEqual(deposit(subscription.name, 10_000, "2026-05-01").currency, get_system_currency())

	def test_a_subscription_to_a_product_in_another_currency_is_refused(self):
		# A product saved before the rule, or before System Settings changed.
		product = make_product("Dummy Currency Fund P4")
		frappe.db.set_value("Investment Product", product, "currency", other_currency())
		with self.assertRaises(frappe.ValidationError):
			make_subscription("C2", product)

	def test_a_transaction_on_a_subscription_in_another_currency_is_refused(self):
		product = make_product("Dummy Currency Fund P5")
		subscription = make_subscription("C3", product)
		frappe.db.set_value("Client Subscription", subscription.name, "currency", other_currency())
		with self.assertRaises(frappe.ValidationError):
			deposit(subscription.name, 10_000, "2026-05-01")

	def test_the_bank_account_currency_is_filled_with_the_system_currency(self):
		doc = client("Individual", [make_person("Dummy Currency Person A")], **bank_account(dummy_iban("00000000000301")))
		doc.account_currency = None
		doc.insert()
		self.assertEqual(doc.account_currency, get_system_currency())

	def test_a_bank_account_in_another_currency_is_refused(self):
		fields = bank_account(dummy_iban("00000000000302"), account_currency=other_currency())
		with self.assertRaises(frappe.ValidationError):
			client("Individual", [make_person("Dummy Currency Person B")], **fields).insert()
