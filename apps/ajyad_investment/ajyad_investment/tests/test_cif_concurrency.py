"""Two conversions at once, on two database connections, get different CIFs.

The data has to be committed so both connections see it, so this test cleans up after itself.
"""

import threading
import time
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

SETTINGS = "Ajyad CRM Settings"


def in_new_connection(site, sites_path, fn, results, key, barrier=None):
	frappe.init(site, sites_path=sites_path)
	frappe.connect()
	frappe.set_user("Administrator")
	try:
		if barrier:
			barrier.wait()
		results[key] = fn()
		frappe.db.commit()
	except Exception as e:
		frappe.db.rollback()
		results[key] = e
	finally:
		frappe.destroy()


class TestCIFConcurrency(IntegrationTestCase):
	def run_threads(self, jobs, barrier=None):
		site, sites_path = frappe.local.site, frappe.local.sites_path
		results = {}
		threads = [
			threading.Thread(target=in_new_connection, args=(site, sites_path, fn, results, key, barrier))
			for key, fn in jobs.items()
		]
		for t in threads:
			t.start()
		for t in threads:
			t.join(timeout=60)
		return results

	def test_two_conversions_at_once_get_different_cifs(self):
		def setup():
			from ajyad_investment.tests.utils import make_person, prospect

			old = frappe.db.get_single_value(SETTINGS, "next_cif")
			frappe.db.set_single_value(SETTINGS, "next_cif", 990001)
			leads = [
				prospect("Individual", [make_person(f"Dummy Concurrent {i}")]).insert().name for i in (1, 2)
			]
			return old, leads

		old_next_cif, leads = self.run_threads({"setup": setup})["setup"]
		try:
			from ajyad_investment.conversion import convert_to_client

			# The first conversion holds the lock for a second; the second must wait for it.
			with patch("ajyad_investment.cif._pause", side_effect=lambda: time.sleep(1)):
				barrier = threading.Barrier(2)
				results = self.run_threads(
					{lead: (lambda lead=lead: convert_to_client(lead)) for lead in leads}, barrier
				)

			read = self.run_threads(
				{lead: (lambda lead=lead: frappe.db.get_value("CRM Deal", {"lead": lead}, "cif")) for lead in leads}
			)
			errors = [r for r in results.values() if isinstance(r, Exception)]
			self.assertFalse(errors, errors)
			self.assertEqual(sorted(read.values()), ["990001", "990002"])
		finally:

			def cleanup():
				for lead in leads:
					deal = frappe.db.get_value("CRM Deal", {"lead": lead}, "name")
					contact = frappe.db.get_value("CRM Contacts", {"parent": lead, "parenttype": "CRM Lead"}, "contact")
					if deal:
						frappe.delete_doc("CRM Deal", deal, force=True, ignore_permissions=True)
					frappe.delete_doc("CRM Lead", lead, force=True, ignore_permissions=True)
					if contact:
						frappe.delete_doc("Contact", contact, force=True, ignore_permissions=True)
				frappe.db.set_single_value(SETTINGS, "next_cif", old_next_cif or 0)

			self.run_threads({"cleanup": cleanup})
