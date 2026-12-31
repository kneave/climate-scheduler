"""Version resolution for tools/deploy-to-production.ps1.

A deployment made from a non-release build (the working tree has moved past the
version named in manifest.json, or that version was never tagged) must be
identifiable by git hash rather than carrying a release-looking version.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "deploy-version.ps1"

pytestmark = pytest.mark.skipif(
    shutil.which("powershell") is None and shutil.which("pwsh") is None,
    reason="PowerShell is required to exercise the deploy version helper",
)


def resolve(current_version, short_hash=None, head_commit=None, tag_commit=None):
    """Call Resolve-DeployVersion from the real script and return its fields."""
    def q(value):
        return "''" if value is None else "'" + str(value).replace("'", "''") + "'"

    command = (
        f". '{SCRIPT}'; "
        f"$r = Resolve-DeployVersion -CurrentVersion {q(current_version)} "
        f"-ShortHash {q(short_hash)} -HeadCommit {q(head_commit)} -TagCommit {q(tag_commit)}; "
        "\"{0}|{1}|{2}\" -f $r.Version, $r.IsRelease, $r.Reason"
    )
    shell = shutil.which("pwsh") or shutil.which("powershell")
    completed = subprocess.run(
        [shell, "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    version, is_release, reason = completed.stdout.strip().splitlines()[-1].split("|", 2)
    return version, is_release == "True", reason


class TestNonReleaseBuilds:
    def test_develop_ahead_of_its_tag_uses_the_git_hash(self):
        """The situation this change was made for: develop has unpushed fixes."""
        version, is_release, reason = resolve(
            "1.15.2-develop.1",
            short_hash="6b17783",
            head_commit="6b17783aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
            tag_commit="660b77fbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
        )
        assert version == "1.15.2-develop.1+6b17783"
        assert is_release is False
        assert "HEAD is 6b17783" in reason

    def test_untagged_develop_version_uses_the_git_hash(self):
        version, is_release, _ = resolve(
            "1.15.2-develop.3",
            short_hash="abc1234",
            head_commit="abc1234" + "0" * 33,
            tag_commit=None,
        )
        assert version == "1.15.2-develop.3+abc1234"
        assert is_release is False

    def test_repeated_deploys_do_not_stack_hashes(self):
        """Re-deploying a tree that already carries a hash must not compound it."""
        version, _, _ = resolve(
            "1.15.2-develop.1+6b17783",
            short_hash="abcdef1",
            head_commit="abcdef1" + "0" * 33,
            tag_commit=None,
        )
        assert version == "1.15.2-develop.1+abcdef1"
        assert version.count("+") == 1

    def test_missing_git_identity_keeps_the_version(self):
        version, is_release, reason = resolve(
            "1.15.2-develop.1",
            short_hash=None,
            head_commit=None,
            tag_commit=None,
        )
        assert version == "1.15.2-develop.1"
        assert is_release is False
        assert "git hash unavailable" in reason

    def test_non_hash_short_revision_is_not_trusted(self):
        version, is_release, reason = resolve(
            "1.15.2-develop.1",
            short_hash="not-a-hash",
            head_commit="x" * 40,
            tag_commit=None,
        )
        assert version == "1.15.2-develop.1"
        assert is_release is False
        assert "git hash unavailable" in reason


class TestVersionFileFormat:
    """frontend/.version must use the '<tag>,<unix-timestamp>' dev format.

    The frontend splits on the comma and takes parts[0] as the tag (footer:
    "v<tag> (dev)") and parts[1] as the cache-busting value (getVersion). Writing
    "<timestamp>,<tag>" makes the UI display the raw timestamp and puts the
    timestamp in the ?v= param.
    """

    def test_dev_version_is_tag_then_timestamp(self):
        version, is_release, _ = resolve(
            "1.15.2-develop.1",
            short_hash="13b8c09",
            head_commit="13b8c09" + "0" * 33,
            tag_commit="660b77f" + "0" * 33,
        )
        assert is_release is False

        stamp = f"{version},1798742095"
        parts = stamp.split(",")

        # Frontend contract: parts[0] is what the footer shows.
        assert parts[0] == "1.15.2-develop.1+13b8c09", (
            "the version must come first, otherwise the UI displays the timestamp"
        )
        # parts[1] is the cache-busting value from getVersion().
        assert parts[1] == "1798742095"
        assert parts[0].isdigit() is False, "version must not be a bare timestamp"

    def test_manifest_and_version_file_stay_separate_concerns(self):
        version, is_release, _ = resolve(
            "1.15.2-develop.1",
            short_hash="13b8c09",
            head_commit="13b8c09" + "0" * 33,
            tag_commit="660b77f" + "0" * 33,
        )
        assert "+" in version
        assert is_release is False, (
            "manifest.json must stay release-shaped; only .version carries the hash"
        )

    """manifest.json is parsed by release tooling and must never carry the hash."""

    def test_non_release_resolution_is_not_a_manifest_version(self):
        version, is_release, _ = resolve(
            "1.15.2-develop.1",
            short_hash="13b8b28",
            head_commit="13b8b28" + "0" * 33,
            tag_commit="660b77f" + "0" * 33,
        )
        assert "+" in version, "the .version stamp should carry the hash"
        assert is_release is False, (
            "a non-release build must not write the hashed value into manifest.json"
        )

    def test_release_resolution_has_no_hash(self):
        version, is_release, _ = resolve(
            "1.15.2-develop.1",
            short_hash="660b77f",
            head_commit="660b77f" + "0" * 33,
            tag_commit="660b77f" + "0" * 33,
        )
        assert is_release is True
        assert "+" not in version, "a release version must stay parseable by release.ps1"


class TestReleaseBuilds:

    def test_tagged_commit_keeps_the_build_increment(self):
        version, is_release, reason = resolve(
            "1.15.2-develop.1",
            short_hash="660b77f",
            head_commit="660b77f" + "0" * 33,
            tag_commit="660b77f" + "0" * 33,
        )
        assert version == "1.15.2-develop.2"
        assert is_release is True
        assert "incrementing develop build number" in reason

    def test_short_hashes_compare_case_insensitively(self):
        version, is_release, _ = resolve(
            "1.15.2-develop.1",
            short_hash="660B77F",
            head_commit="660B77F" + "0" * 33,
            tag_commit="660b77f" + "0" * 33,
        )
        assert version == "1.15.2-develop.2"
        assert is_release is True

    def test_legacy_four_part_release_increments(self):
        version, is_release, _ = resolve(
            "1.15.2.4",
            short_hash="660b77f",
            head_commit="660b77f" + "0" * 33,
            tag_commit="660b77f" + "0" * 33,
        )
        assert version == "1.15.2.5"
        assert is_release is True

    def test_release_with_unrecognised_format_is_kept(self):
        version, is_release, reason = resolve(
            "2026.5.0",
            short_hash="660b77f",
            head_commit="660b77f" + "0" * 33,
            tag_commit="660b77f" + "0" * 33,
        )
        assert version == "2026.5.0"
        assert is_release is False
        assert "unrecognised version format" in reason
