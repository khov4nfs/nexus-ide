#!/usr/bin/env python3
"""Capture build inputs for review, not a complete corresponding-source offer.

Run in the actual combined CI build after staging, before cleanup. No .git,
credentials, host caches, compiled app, guest disk or signing assets are copied.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args])


def safe_relative(value):
    p = PurePosixPath(value)
    if not p.parts or p.is_absolute() or ".." in p.parts or ".git" in p.parts:
        raise ValueError("Unsafe source path: " + value)
    return p


def add_file(archive, path, name):
    safe_relative(name)
    if path.is_symlink():
        raise ValueError("Unexpected symlink input: " + name)
    if not path.is_file():
        raise ValueError("Missing regular input: " + name)
    archive.add(path, arcname=name, recursive=False)


def tracked_tree(archive, root, name, revisions):
    """Include the actual modified tracked bytes and recursive gitlinks."""
    revisions[name] = git(root, "rev-parse", "HEAD").decode().strip()
    for record in git(root, "ls-files", "--stage", "-z").split(b"\0"):
        if not record:
            continue
        meta, raw = record.split(b"\t", 1)
        mode, oid, stage = meta.decode().split()
        if stage != "0":
            raise ValueError("Unmerged source input")
        rel = safe_relative(raw.decode())
        path = root.joinpath(*rel.parts)
        dest = name + "/" + rel.as_posix()
        if mode == "160000":
            if git(path, "rev-parse", "HEAD").decode().strip() != oid:
                raise ValueError("Submodule revision mismatch: " + dest)
            tracked_tree(archive, path, dest, revisions)
        elif mode == "120000":
            if not path.is_symlink():
                raise ValueError("Missing tracked symlink: " + dest)
            # Store link itself, never dereference. Refuse links escaping source.
            if not path.resolve().is_relative_to(root.resolve()):
                raise ValueError("Escaping source symlink: " + dest)
            archive.add(path, arcname=dest, recursive=False)
        else:
            add_file(archive, path, dest)


def find_input(root, name, expected):
    if name.startswith("qemu-subproject/"):
        return root / "Vendor/nexus-qemu/subprojects" / safe_relative(name).name
    if name.startswith("qemu-packagecache/"):
        return root / "Vendor/nexus-qemu/subprojects/packagecache" / safe_relative(name).name
    if safe_relative(name).as_posix() != safe_relative(name).name:
        raise ValueError("Unexpected VM inventory key")
    candidates = [p for p in (root / "Vendor/nexus-utm").glob("build-*/" + name)
                  if not p.is_symlink() and (p.is_file() or p.is_dir())]
    if len(expected) == 64:
        candidates = [p for p in candidates if p.is_file() and digest(p) == expected]
    else:
        candidates = [p for p in candidates if p.is_dir() and git(p, "rev-parse", "HEAD").decode().strip() == expected]
    if not candidates:
        raise ValueError("Exact source input missing: " + name)
    return sorted(candidates)[0]


def collect(root, output, workbench, cargo_vendor=None):
    root = root.resolve()
    vm = root / "RuntimeAssets/full-vm"
    inventory_path = vm / "source-inventory.json"
    inventory = json.loads(inventory_path.read_text())
    provenance = json.loads((vm / "provenance.json").read_text())
    if digest(inventory_path) != provenance["sourceInventorySHA256"]:
        raise ValueError("VM inventory mismatch")
    if output.exists():
        raise ValueError("Refusing to overwrite output")
    output.mkdir(parents=True)
    revisions = {}
    sources = {}
    archive_path = output / "native-source-review.tar.gz"
    # Archive current build inputs, not pristine upstream copies.
    with tarfile.open(archive_path, "x:gz", dereference=False) as archive:
        for name, location, expected in (
            ("nexus", root, None),
            ("qemu", root / "Vendor/nexus-qemu", inventory["qemuCommit"]),
            ("utm", root / "Vendor/nexus-utm", inventory["utmCommit"]),
            ("litter-ish", root / "Vendor/litter-ish", "c8e9dcb954963b0d9f359b3ad9da871f19b28652"),
            ("SwiftTerm", root / "Vendor/SwiftTerm", "464df5207fc2432e16c9a23abe538187196daf5f"),
        ):
            tracked_tree(archive, location, name, revisions)
            if expected and revisions[name] != expected:
                raise ValueError("Unexpected source revision: " + name)
        for name, expected in sorted(inventory["sources"].items()):
            if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", expected):
                raise ValueError("Invalid inventory digest")
            path = find_input(root, name, expected)
            dest = "vm-inputs/" + name
            if len(expected) == 64:
                if digest(path) != expected:
                    raise ValueError("Source archive digest mismatch")
                add_file(archive, path, dest)
            else:
                tracked_tree(archive, path, dest, revisions)
                if revisions[dest] != expected:
                    raise ValueError("Source checkout revision mismatch")
            sources[name] = expected
        if digest(root / "scripts/build-ios-vm.sh") != inventory["buildScriptSHA256"]:
            raise ValueError("Build script mismatch")
        if digest(root / "Vendor/nexus-utm/patches/qemu-10.0.12-utm.patch") != inventory["qemuPatchSHA256"]:
            raise ValueError("QEMU patch mismatch")
        for name in ("source-inventory.json", "provenance.json", "QEMU-COPYING", "QEMU-LICENSE", "UTM-LICENSE"):
            add_file(archive, vm / name, "evidence/" + name)
        for name, expected in sorted(inventory["noticeSHA256"].items()):
            path = vm / "DependencyNotices" / safe_relative(name)
            if digest(path) != expected:
                raise ValueError("Notice hash mismatch")
            add_file(archive, path, "evidence/notices/" + name)
        for name, expected in sorted(inventory["firmwareSHA256"].items()):
            path = vm / "Firmware" / safe_relative(name)
            if digest(path) != expected:
                raise ValueError("Firmware hash mismatch")
        # Firmware binaries themselves are not source; do not republish them.
        for relative in ("RuntimeBridge/Cargo.lock", "Vendor/litter-ish/embed/Cargo.lock",
                         "RuntimeAssets/ubuntu-fs/provenance.txt",
                         "RuntimeAssets/ubuntu-fs/data/var/lib/dpkg/status",
                         "RuntimeAssets/ubuntu-fs/data/opt/nexus-lsp-package-inventory.tsv"):
            path = root / relative
            if path.is_file():
                add_file(archive, path, "evidence/" + relative)
        if cargo_vendor:
            if not cargo_vendor.is_dir() or cargo_vendor.is_symlink():
                raise ValueError("Invalid Cargo vendor directory")
            crates = sorted(cargo_vendor.iterdir())
            if not crates or any(not p.is_dir() or p.is_symlink() or not (p / ".cargo-checksum.json").is_file() for p in crates):
                raise ValueError("Missing Cargo vendor checksums")
            for crate in crates:
                for p in sorted(crate.rglob("*")):
                    if p.is_symlink():
                        raise ValueError("Unexpected Cargo source symlink")
                    if p.is_file():
                        add_file(archive, p, "cargo-vendor/" + p.relative_to(cargo_vendor).as_posix())
        if workbench:
            tracked_tree(archive, workbench, "OpenVSCode", revisions)
            if revisions["OpenVSCode"] != "4ffe2270acdf711bbefecc3e8c79f4b3631640e5":
                raise ValueError("Unexpected OpenVSCode source revision")
    report = {
        "schemaVersion": 1, "scope": "native source review inputs; not complete corresponding source",
        "commit": revisions["nexus"], "sourceInventorySHA256": digest(inventory_path),
        "archive": archive_path.name, "archiveSHA256": digest(archive_path),
        "archiveBytes": archive_path.stat().st_size, "revisions": revisions,
        "verifiedVMSourceEntries": sources, "verifiedFirmwareHashes": len(inventory["firmwareSHA256"]),
        "verifiedNoticeHashes": len(inventory["noticeSHA256"]),
        "ownerApproved": False, "correspondingSourceComplete": False,
        "cargoVendorCaptured": cargo_vendor is not None,
        "remaining": ["Resolve GPLv2/GPLv3 combined-work rights",
                      "Review Rust crate coverage and build-generated inputs",
                      "Exact Ubuntu source packages and notices for shipped rootfs",
                      "Exact OpenVSCode/Node build dependencies and npm source coverage",
                      "Firmware source and static dependency correspondence, relinking obligations",
                      "Owner review and stable public source archive URL"]
    }
    (output / "source-review.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    (output / "SHA256SUMS").write_text(report["archiveSHA256"] + "  " + archive_path.name + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workbench-source", type=Path)
    parser.add_argument("--cargo-vendor", type=Path)
    args = parser.parse_args()
    collect(args.root, args.output, args.workbench_source, args.cargo_vendor)
