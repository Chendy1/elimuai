# Update local main after a merge and show what it contains. Works from any folder.
Set-Location (Split-Path -Parent $PSScriptRoot)
git checkout main
git pull
Write-Host ""
Write-Host "Latest commits on main:"
git log --oneline -5
Write-Host ""
Write-Host "Branch you are on: $((git branch --show-current).Trim())"
$stashes = git stash list
if ($stashes) { Write-Host "Old stashes (drop them with 'git stash drop' once you are sure):"; $stashes }
