# Commit, push and open a pull request, refusing anything unsafe. Works from any folder.
#   powershell -ExecutionPolicy Bypass -File C:\Users\geek\projects\elimuai\scripts\ship.ps1 -Message "feat: what changed"
param([Parameter(Mandatory = $true)][string]$Message)

Set-Location (Split-Path -Parent $PSScriptRoot)
$branch = (git branch --show-current).Trim()
if ($branch -eq "main") {
  Write-Host "Refusing to commit on main. Create a branch first: git checkout -b feat/short-name"
  exit 1
}

git add -A
$unsafe = git diff --cached --name-only | Select-String -Pattern '(^|/)data/|\.pdf$'
if ($unsafe) {
  Write-Host "Refusing to commit: these files must never be committed (copyrighted sources):"
  $unsafe | ForEach-Object { Write-Host "  $_" }
  git reset | Out-Null
  exit 1
}

git commit -m $Message
if ($LASTEXITCODE -ne 0) { Write-Host "Nothing was committed."; exit 1 }
git push -u origin $branch
if ($LASTEXITCODE -ne 0) { Write-Host "Push failed."; exit 1 }

gh pr create --fill --base main
gh pr checks --watch
Write-Host ""
Write-Host "If all three checks are green, merge with:  gh pr merge --squash --delete-branch"
Write-Host "Then run:  scripts\sync-main.ps1"
