from ajyad_investment.client_statuses import setup_client_statuses
from ajyad_investment.crm_layouts import setup_crm_layouts
from ajyad_investment.form_scripts import sync_form_scripts
from ajyad_investment.permissions import ensure_compliance_role, setup_permissions


def before_install():
	# Our DocTypes give the Compliance role permissions, so it must exist before they sync.
	ensure_compliance_role()


def after_install():
	# install-app marks every patch as done without running it, so set up here too.
	setup_client_statuses()
	setup_permissions()
	after_migrate()


def after_migrate():
	# Both are safe to repeat: layouts change only while they have none of our sections,
	# and the page scripts always match page_scripts/*.js.
	setup_crm_layouts()
	sync_form_scripts()
