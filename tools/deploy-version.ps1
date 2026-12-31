# Version resolution for tools/deploy-to-production.ps1
#
# Dot-source this file to reuse (and test) the logic without deploying:
#   . .\tools\deploy-version.ps1
#   Resolve-DeployVersion -CurrentVersion '1.15.2-develop.1' -ShortHash 'abc1234' `
#       -HeadCommit 'deadbeef' -TagCommit 'cafebabe'

$script:GitCommitPattern = '^[0-9a-f]{7,40}$'

function Get-GitValue {
    <#
    .SYNOPSIS
        Run git and return trimmed stdout, or $null when it fails/unavailable.
    #>
    param([Parameter(Mandatory)][string[]]$GitArgs)

    try {
        $output = & git @GitArgs 2>$null
        if ($LASTEXITCODE -ne 0) { return $null }
        $text = (($output | Out-String).Trim())
        if ([string]::IsNullOrWhiteSpace($text)) { return $null }
        return $text
    }
    catch {
        return $null
    }
}

function Get-DeployGitInfo {
    <#
    .SYNOPSIS
        Resolve the git identity of the code being deployed, for a manifest version.
    .DESCRIPTION
        Any '+hash' suffix left by a previous non-release deployment is stripped
        before looking up the release tag, so versions never stack.
    #>
    param([Parameter(Mandatory)][AllowEmptyString()][string]$Version)

    $base = ($Version -replace '\+.*$', '').Trim()

    return [pscustomobject]@{
        BaseVersion = $base
        ShortHash   = Get-GitValue -GitArgs @('rev-parse', '--short', 'HEAD')
        HeadCommit  = Get-GitValue -GitArgs @('rev-parse', 'HEAD')
        TagCommit   = Get-GitValue -GitArgs @('rev-parse', '-q', '--verify', "refs/tags/v$base^{commit}")
    }
}

function Resolve-DeployVersion {
    <#
    .SYNOPSIS
        Decide which version to write for this deployment.

    .DESCRIPTION
        A *release* build is one whose manifest version is tagged AND whose tag
        points at the commit being deployed. Those keep the existing behaviour of
        bumping the build number.

        Anything else is a non-release build - the working tree has moved past the
        release named in manifest.json, or that version was never tagged - and is
        labelled with the current git hash, e.g. '1.15.2-develop.1+6b17783', so the
        deployed code can be identified exactly.

        Returns an object with Version, IsRelease and Reason.
    #>
    param(
        [Parameter(Mandatory)][AllowEmptyString()][string]$CurrentVersion,
        [string]$ShortHash,
        [string]$HeadCommit,
        [string]$TagCommit
    )

    $base = ($CurrentVersion -replace '\+.*$', '').Trim()

    $isRelease =
        -not [string]::IsNullOrWhiteSpace($ShortHash) -and
        -not [string]::IsNullOrWhiteSpace($HeadCommit) -and
        -not [string]::IsNullOrWhiteSpace($TagCommit) -and
        ($HeadCommit -ieq $TagCommit)

    if (-not $isRelease) {
        if ($ShortHash -match $script:GitCommitPattern) {
            $reason =
                if ([string]::IsNullOrWhiteSpace($TagCommit)) {
                    "non-release build: '$base' has no git tag, using commit $ShortHash"
                }
                else {
                    "non-release build: tag for '$base' points at $($TagCommit.Substring(0, 7)), HEAD is $ShortHash"
                }
            return [pscustomobject]@{
                Version   = "$base+$ShortHash"
                IsRelease = $false
                Reason    = $reason
            }
        }

        # No usable git identity: keep the version rather than write a bogus one.
        return [pscustomobject]@{
            Version   = $base
            IsRelease = $false
            Reason    = "git hash unavailable; keeping '$base' unchanged"
        }
    }

    # Release build: bump the build number, matching the previous behaviour.
    if ($base -match '^(\d+)\.(\d+)\.(\d+)-develop\.(\d+)$') {
        $nextBuild = [int]$matches[4] + 1
        $next = "$($matches[1]).$($matches[2]).$($matches[3])-develop.$nextBuild"
        return [pscustomobject]@{
            Version   = $next
            IsRelease = $true
            Reason    = "release build: incrementing develop build number $base -> $next"
        }
    }

    if ($base -match '^(\d+)\.(\d+)\.(\d+)\.(\d+)$') {
        $nextBuild = [int]$matches[4] + 1
        $next = "$($matches[1]).$($matches[2]).$($matches[3]).$nextBuild"
        return [pscustomobject]@{
            Version   = $next
            IsRelease = $true
            Reason    = "release build: incrementing build number $base -> $next"
        }
    }

    return [pscustomobject]@{
        Version   = $base
        IsRelease = $false
        Reason    = "release build with unrecognised version format; keeping '$base' unchanged"
    }
}
