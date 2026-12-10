from crm.automation.document_reminders import setup_default_reminder_flow


def execute():
	"""Set up the draft reminder email templates and the reminder flow (disabled) on existing sites."""
	setup_default_reminder_flow()
