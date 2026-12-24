# Ajyad Investment

Investment team CRM for Ajyad Capital, built as a separate Frappe app on top of Frappe CRM.
It customizes CRM only through custom fields, property setters, hooks, form scripts and its
own DocTypes. It never edits the `frappe` or `crm` apps.

The app lives in the CRM fork's repository under `apps/ajyad_investment`. Work happens on a
feature branch off `investments-production`.

## Data protection

Client data is covered by Bahrain's PDPL (Law No. 30 of 2018).

- Never commit client workbooks, signed PDFs or database dumps. The root `.gitignore` blocks
  spreadsheets, CSV, PDF and SQL files everywhere except `tests/dummy/`.
- Code, tests, fixtures and logs use dummy data only (for example `Dummy Person A`, CIF `90001`).
- Import logs may show the tab, row and field name, never the value.

## Development

The dev stack in `docker/docker-compose.dev.yml` mounts this folder into the bench and
installs the app on a separate test site, `ajyad-test.localhost`, which holds dummy data only.

```bash
docker compose -p crm-investments -f docker/docker-compose.dev.yml up -d
docker compose -p crm-investments -f docker/docker-compose.dev.yml exec frappe \
    bash -c "cd frappe-bench && bench --site ajyad-test.localhost run-tests --app ajyad_investment"
```

## Docs

- [Build specification](docs/CRM_BUILD_SPEC.md): the source of truth, with the owner's
  answers applied.
- [Phase 0 report](docs/phase-0-report.md): the installed CRM's real field names, the
  conversion function, and the owner's decisions so far.
- [Phase 1 notes](docs/phase-1-notes.md): what phase 1 built and the choices to confirm.
- [Phase 2 notes](docs/phase-2-notes.md): client rules, statuses and the choices to confirm.
- [Phase 3 notes](docs/phase-3-notes.md): related parties, bank accounts, CIF and conversion.
- [Phase 4 notes](docs/phase-4-notes.md): products, subscriptions, transactions and distributions.
- [Phase 5 notes](docs/phase-5-notes.md): screens, client list, reports and what each role can see.
- [Phase 6 notes](docs/phase-6-notes.md): the client import and how to run it on the company server.
