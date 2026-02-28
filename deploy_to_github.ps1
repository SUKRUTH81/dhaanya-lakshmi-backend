param(
    [Parameter(Mandatory = $true)] [string] $GitHubUsername,
    [Parameter(Mandatory = $true)] [string] $RepoName,
    [Parameter(Mandatory = $true)] [string] $GitHubToken,
    [string] $GitUserName = "Dhaanya Deploy Bot",
    [string] $GitUserEmail = "deploy@local.dev"
)

$ErrorActionPreference = 'Stop'

$repoPath = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $repoPath

$gh = 'C:\Program Files\GitHub CLI\gh.exe'
if (-not (Test-Path $gh)) {
    throw 'GitHub CLI not found at C:\Program Files\GitHub CLI\gh.exe'
}

$env:GH_TOKEN = $GitHubToken

if (-not (Test-Path '.git')) {
    git init
}

git config user.name $GitUserName
git config user.email $GitUserEmail

git add .
try {
    git commit -m "Initial production backend for Dhaanya Lakshmi"
} catch {
    Write-Host "No new changes to commit; continuing."
}

& $gh repo create "$GitHubUsername/$RepoName" --private --source . --remote origin --push

Write-Host "Repository pushed: https://github.com/$GitHubUsername/$RepoName"
Write-Host "Next: In Render dashboard, create Blueprint and select this repo."
Write-Host "Set DATABASE_URL (Neon/Supabase) and LICENSE_HMAC_SECRET in Render env vars."
