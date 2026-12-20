# Lint + tests in the backend container. Works from any folder.
# Installs the dev tools only if they are missing (lost on rebuild), with retries for slow networks.
Set-Location (Split-Path -Parent $PSScriptRoot)
docker compose exec backend sh -c "(command -v ruff >/dev/null && command -v pytest >/dev/null) || pip install -q --default-timeout=120 --retries 5 --root-user-action=ignore -r requirements-dev.txt; ruff check . && pytest -q"
