# Deploy Climate Scheduler to Production
# Target: homeassistant.local

$ErrorActionPreference = "Stop"

# Anchor paths to the repository root so the script works from any directory
# (e.g. when run from tools\ as .\deploy-to-production.ps1).
$repoRoot = Split-Path $PSScriptRoot -Parent
$SOURCE = Join-Path $repoRoot "custom_components\climate_scheduler"
$TARGET = "\\homeassistant.local\config\custom_components\climate_scheduler"

Write-Host "=== Deploying Climate Scheduler to Production ===" -ForegroundColor Cyan
Write-Host "Source: $SOURCE" -ForegroundColor Gray
Write-Host "Target: $TARGET" -ForegroundColor Gray
Write-Host ""

# Build TypeScript first
Write-Host "Building TypeScript files..." -ForegroundColor Yellow
$npmCmd = Get-Command npm -ErrorAction SilentlyContinue
if (-not $npmCmd) {
    Write-Host "ERROR: npm is not available in PATH. Install Node.js and retry." -ForegroundColor Red
    exit 1
}

$rollupBin = Join-Path $repoRoot "node_modules\.bin\rollup.cmd"
if (-not (Test-Path $rollupBin)) {
    Write-Host "Local Rollup binary not found. Installing project dependencies..." -ForegroundColor Yellow
    if (Test-Path (Join-Path $repoRoot "package-lock.json")) {
        npm ci
    }
    else {
        npm install
    }

    if ($LASTEXITCODE -ne 0) {
        Write-Host "ERROR: Failed to install npm dependencies required for frontend build" -ForegroundColor Red
        exit 1
    }
}

npm run build
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: Build failed!" -ForegroundColor Red
    exit 1
}
Write-Host "Build complete" -ForegroundColor Green
Write-Host ""

# Check if source exists
if (-not (Test-Path $SOURCE)) {
    Write-Host "ERROR: Source directory not found!" -ForegroundColor Red
    exit 1
}

# Check if target is accessible
if (-not (Test-Path "\\homeassistant.local\config")) {
    Write-Host "ERROR: Cannot access Samba share. Please check:" -ForegroundColor Red
    Write-Host "  1. Samba add-on is running" -ForegroundColor Yellow
    Write-Host "  2. Network connectivity to homeassistant.local" -ForegroundColor Yellow
    Write-Host "  3. Credentials are correct" -ForegroundColor Yellow
    exit 1
}

# Backup existing installation if present
if (Test-Path $TARGET) {
    $timestamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $backupPath = "\\homeassistant.local\config\backups\climate_scheduler_$timestamp"
    Write-Host "Backing up existing installation to:" -ForegroundColor Yellow
    Write-Host "  $backupPath" -ForegroundColor Gray
    New-Item -ItemType Directory -Force -Path "\\homeassistant.local\config\backups" | Out-Null
    Copy-Item -Recurse $TARGET $backupPath
    Write-Host "Backup complete" -ForegroundColor Green
    Write-Host ""
    # Keep only the latest backup for climate_scheduler -- remove older ones
    try {
        $allBackups = Get-ChildItem -Path "\\homeassistant.local\config\backups" -Directory | Where-Object { $_.Name -like "climate_scheduler_*" } | Sort-Object -Property Name -Descending
        if ($allBackups.Count -gt 1) {
            $toRemove = $allBackups | Select-Object -Skip 1
            foreach ($dir in $toRemove) {
                try {
                    Remove-Item -Path $dir.FullName -Recurse -Force -ErrorAction SilentlyContinue
                    Write-Host "Removed old backup: $($dir.FullName)" -ForegroundColor Gray
                } catch {
                    Write-Host "Warning: failed to remove old backup $($dir.FullName): $_" -ForegroundColor Yellow
                }
            }
        }
    } catch {
        Write-Host "Warning: could not prune old backups: $_" -ForegroundColor Yellow
    }
    
    # Remove old installation
    Write-Host "Removing old installation..." -ForegroundColor Yellow
    try {
        # First try to remove all files
        Get-ChildItem -Path $TARGET -Recurse -File | Remove-Item -Force -ErrorAction SilentlyContinue
        # Then remove all directories from deepest to shallowest
        Get-ChildItem -Path $TARGET -Recurse -Directory | Sort-Object -Property FullName -Descending | Remove-Item -Force -Recurse -Confirm:$false -ErrorAction SilentlyContinue
        # Finally remove the root directory
        Remove-Item -Path $TARGET -Force -Recurse -Confirm:$false -ErrorAction Stop
        Write-Host "Old installation removed" -ForegroundColor Green
    } catch {
        Write-Host "Warning: Could not fully remove old installation: $_" -ForegroundColor Yellow
        Write-Host "Attempting to continue with deployment..." -ForegroundColor Yellow
    }
    Write-Host ""
}

# Deploy new version
Write-Host "Deploying new version..." -ForegroundColor Cyan

# Resolve the version to deploy.
#
# manifest.json is the integration's identity and is parsed by release tooling,
# so it is only ever written with a release version. The cache-busting value that
# identifies exactly which code is deployed lives in frontend/.version, which is
# what the frontend fetches and what drives the Lovelace resource ?v=.
#
# A build is only a *release* when manifest.json's version is tagged and that tag
# points at the commit being deployed. Otherwise (e.g. a develop branch that has
# moved past its release tag) the git hash is appended to the .version value.
. (Join-Path $PSScriptRoot "deploy-version.ps1")

$manifestPath = Join-Path $SOURCE "manifest.json"
$manifest = Get-Content $manifestPath -Raw | ConvertFrom-Json
$currentVersion = $manifest.version

$gitInfo = Get-DeployGitInfo -Version $currentVersion
$resolution = Resolve-DeployVersion `
    -CurrentVersion $currentVersion `
    -ShortHash $gitInfo.ShortHash `
    -HeadCommit $gitInfo.HeadCommit `
    -TagCommit $gitInfo.TagCommit

$newVersion = $resolution.Version
Write-Host $resolution.Reason -ForegroundColor Yellow

# Keep manifest.json release-shaped. A release build still bumps the build
# number there; a non-release build leaves it alone and is identified by
# frontend/.version instead.
if ($resolution.IsRelease -and $manifest.version -ne $newVersion) {
    $manifest.version = $newVersion
    $manifest | ConvertTo-Json -Depth 10 | Set-Content $manifestPath
    Write-Host "Updated manifest.json to: $newVersion" -ForegroundColor Green
}

# Stamp the exact deployed code into frontend/.version (fetched by the card and
# panel, and used for the Lovelace resource ?v=).
#
# Dev deployments use the long-standing "<tag>,<unix-timestamp>" comma format:
# the card treats a comma as the dev marker, panel.js strips the tag from the
# ?v= (see getVersion), and the footer shows "v<tag> (dev)". The order is
# tag-first on purpose - writing "<timestamp>,<tag>" makes the UI display the
# timestamp and breaks the cache-busting param.
$versionFilePath = Join-Path $SOURCE "frontend\.version"
$unixTimestamp = [int][double]::Parse((Get-Date -UFormat %s))
$versionContent = "$newVersion,$unixTimestamp"
Set-Content -Path $versionFilePath -Value $versionContent -NoNewline
Write-Host "Updated .version file: $versionContent" -ForegroundColor Green

# Copy all files
Copy-Item -Path $SOURCE -Destination (Split-Path $TARGET -Parent) -Recurse -Force

Write-Host "Files copied successfully" -ForegroundColor Green
if ($resolution.IsRelease) {
    Write-Host "Manifest version: $($manifest.version)" -ForegroundColor Gray
}
else {
    Write-Host "Manifest version: $($manifest.version) (release-shaped; deployed code identified by frontend/.version $newVersion)" -ForegroundColor Gray
}
Write-Host ""

# Verify deployment
$deployedFiles = Get-ChildItem -Recurse $TARGET | Measure-Object
Write-Host "Deployment verified: $($deployedFiles.Count) files deployed" -ForegroundColor Green
Write-Host ""

Write-Host "=== Deployment Complete ===" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Use the 'Reload Integration (Dev)' button in the menu" -ForegroundColor White
Write-Host "  2. Or restart Home Assistant to load new code" -ForegroundColor White
Write-Host ""
Write-Host "Note: Custom panel uses version-based cache busting - changes should load immediately" -ForegroundColor Gray
