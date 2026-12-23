from ajyad_investment.client_statuses import setup_client_statuses


def after_install():
	# install-app marks every patch as done without running it, so set up here too.
	setup_client_statuses()
