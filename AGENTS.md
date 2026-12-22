# Repository instructions

AlienX Orders: the Home Assistant custom integration for the ordering system
(`AlienX420710/alienx-orders`) that runs AlienX Breakfast Burritos. The system
and integration are "AlienX Orders"; the site, its service and its device are
"AlienX Breakfast Burritos". The domain stays `alienx_burritos`: changing it
would break existing entities and automations. The site's API contract lives there
(README "Home Assistant" and `src/routes/api.ts`); change both repos together
through linked PRs when the API changes.

- Python 3.13. Before publishing run `pip install -r requirements_test.txt`,
  then `ruff check .`, `ruff format --check .` and `pytest -q`. Tests not run
  are not passed. CI also runs hassfest and HACS validation.
- Never put an API key, customer name or order detail from production in
  code, tests, issues, PRs or logs. Test data is made up. Keys travel only in
  the `Authorization: Bearer` header, never in a URL.
- Keep the site address https only. Keep `manifest.json` `version` in step
  with release tags: bump it in the PR, and after merge the Release workflow
  (`.github/workflows/release.yml`) tags and publishes `vX.Y.Z` once Validate
  passes on `main`. Never create or move tags by hand to work around it.
- The workplace the burritos are delivered to is never named.
