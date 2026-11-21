"""Verify the exact Organizer 0.4.24 signing input and detached signature."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from suite_core.discovery.component_release_signature import verify_component_artifact, verify_component_release
from suite_core.installation import ComponentId


MANIFEST_SHA256 = "98ac8e4ea5f7c05316161781aed802313907e15348790a0776346c376f93e91a"
ARCHIVE_SHA256 = "71285fb00ad7dfff1e0fb08b2e7f92d320e90e76785a8dc1edd5db69b459b07e"
INVENTORY_SHA256 = "b23079501c2ad4accb84a367efd68bfff8daffd1f96bb5995ecaa9161467476a"
ARCHIVE_NAME = "MediaOrganizer-a.0.4.24-windows-x64.zip"
TRUST_SHA256 = "ef58994610d2684cbfbb97ddb29b171d27e4d76aa51339a11a0964367a97b826"
VERSION = "0.4.24-alpha.1"
SIGNER = "tag-manager-release-2026"


def verify_candidate(candidate, signature, trust):
    manifest = (candidate / "release-manifest.input.json").read_bytes()
    if hashlib.sha256(manifest).hexdigest() != MANIFEST_SHA256:
        raise ValueError("The exact reviewed manifest input is required.")
    archive = candidate / ARCHIVE_NAME
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != ARCHIVE_SHA256:
            raise ValueError("The exact rebuilt Organizer archive is required.")
    with ZipFile(archive) as package:
        if hashlib.sha256(package.read("BOOTSTRAP_INVENTORY.json")).hexdigest() != INVENTORY_SHA256:
            raise ValueError("The exact rebuilt Organizer inventory is required.")
    trust_bytes = trust.read_bytes()
    if hashlib.sha256(trust_bytes).hexdigest() != TRUST_SHA256:
        raise ValueError("The existing Organizer public trust is required.")
    release = verify_component_release(
        manifest, signature.read_bytes(), trust_bytes,
        expected_component=ComponentId("collectigen.media-organizer"),
        expected_version=VERSION, expected_channel="beta",
        expected_os="windows", expected_architecture="x86_64",
    )
    if (release.key_id != SIGNER or release.artifact.name != ARCHIVE_NAME
            or release.artifact.sha256 != ARCHIVE_SHA256
            or release.artifact.portable_manifest_sha256 != INVENTORY_SHA256):
        raise ValueError("The exact signer, archive and inventory are required.")
    verify_component_artifact(archive, release)
    return {
        "version": VERSION,
        "signer": release.key_id,
        "manifest_sha256": release.manifest_sha256,
        "archive_sha256": release.artifact.sha256,
        "inventory_sha256": release.artifact.portable_manifest_sha256,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("signature", type=Path, help="Detached public signature only")
    parser.add_argument("trust", type=Path, help="Existing public trust JSON")
    args = parser.parse_args()
    try:
        result = verify_candidate(args.candidate, args.signature, args.trust)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Candidate admission refused: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
