# Apollo email engine

This folder is the email step of the Startup Finder desktop app. It is no longer run on
its own: the app (see the root `README.md`) starts it, passes it the companies from the
discovery step, and shows its progress.

## What it does

For each company it asks Apollo's official API, with your own API key, who works there,
picks the best contact, and spends at most one credit to get a verified email. From that email it works out the team's address pattern, guesses the rest of the
team's emails and MX-checks the domain. The result is written to the run's Excel file.

The credit ledger (SQLite) records every company it has looked up. A company that was
charged once is never charged again, and every run has a hard credit cap. A company where
Apollo had nobody cost nothing, so it is checked again after 7 days.

It never opens Apollo in a browser. Without an API key saved in the app's Settings, a run that
finds emails does not start. Per company it makes free People API Search calls
(`mixed_people/api_search`: `q_organization_domains_list`, `page`, `per_page`, and
`person_titles` for the title search), then one People Enrichment call (`people/match`: the
person `id`, with `reveal_personal_emails`, `reveal_phone_number`, `run_waterfall_email` and
`run_waterfall_phone` all `false`). That asks for the work email only, which costs 1 credit. Only
an email Apollo marks `verified` is saved as verified; anything else is set aside for review.

## Package layout

- `apollo_tool/apollo_api.py` calls Apollo's API.
- `apollo_tool/runner.py` runs one input file and keeps the credit ledger honest.
- `apollo_tool/db.py` is the ledger.
- `apollo_tool/selection.py` and `names.py` pick the contact.
- `apollo_tool/patterns.py` and `email_check.py` guess and check team emails.
- `apollo_tool/excel_input.py` reads input lists; `apollo_tool/excel_output.py` writes the workbook.
- `apollo_tool/config.py` holds settings; the app sets them through `APOLLO_*`
  environment variables.

## Tests

```powershell
.venv\Scripts\python -m pytest Apollo/tests
```
