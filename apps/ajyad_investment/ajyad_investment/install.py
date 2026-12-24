from ajyad_investment.client_statuses import setup_client_statuses
from ajyad_investment.permissions import ensure_compliance_role, setup_permissions


def before_install():
	# Our DocTypes give the Compliance role permissions, so it must exist before they sync.
	ensure_compliance_role()


def after_install():
	# install-app marks every patch as done without running it, so set up here too.
	setup_client_statuses()
	setup_permissions()
