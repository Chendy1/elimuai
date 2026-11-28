# Runs lint and tests in the backend container. Installs the dev tools only if they are missing
# (they are lost when the image is rebuilt), with a longer timeout and retries for slow networks.
# Run from the project root:  powershell -ExecutionPolicy Bypass -File scripts\test-backend.ps1
docker compose exec backend sh -c "(command -v ruff >/dev/null && command -v pytest >/dev/null) || pip install -q --default-timeout=120 --retries 5 --root-user-action=ignore -r requirements-dev.txt; ruff check . && pytest -q"
