# Lint, typecheck and unit tests for the frontend. Works from any folder.
Set-Location (Join-Path (Split-Path -Parent $PSScriptRoot) "frontend")
npm run lint
npm run typecheck
npm test
