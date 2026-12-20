# Playwright tests without clashing with the Docker frontend (they share frontend\.next).
# Works from any folder.
Set-Location (Split-Path -Parent $PSScriptRoot)
docker compose stop frontend
Push-Location frontend
try { npm run test:e2e } finally {
  Pop-Location
  Remove-Item -Recurse -Force frontend\.next -ErrorAction SilentlyContinue
  docker compose start frontend
}
