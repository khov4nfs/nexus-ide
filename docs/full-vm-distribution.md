# Full-system VM distribution review (blocking, not approved)

## Actual source review

Repository rules (AGENTS.md) require upstream notices and evidence. Nexus root LICENSE was absent at the initial review. This follow-up proposes GPL-2.0-only for original Nexus code where the owner has licensing authority; merge only after confirming that choice and rights over contributions. Third-party components retain their own terms. This is not a combined-work distribution approval. Do not distribute a QEMU-linked IPA until the owner has reviewed the combined-work licensing, including the already integrated runtime. Dynamic loading in the same process does not by itself establish a GPL exception.

| Component | Evidence / initial findings | Required action |
|---|---|---|
| QEMU 10.0.12 UTM fork | [LICENSE](https://github.com/utmapp/qemu/blob/6601422e1fff2da1376faafb1e4c2c5cdb2d8003/LICENSE), [COPYING](https://github.com/utmapp/qemu/blob/6601422e1fff2da1376faafb1e4c2c5cdb2d8003/COPYING): emulator as a whole GPLv2; TCG code has mixed file-specific licenses. | Review combined work, distribute complete corresponding source with modifications/build scripts and required license notices. |
| UTM build tooling | [Apache-2.0 LICENSE](https://github.com/utmapp/UTM/blob/3d4b8d8cb1ce93a8b1a9610695c12487685f0c15/LICENSE); scripts are patched for the Nexus build. | Preserve notices and review applicable compatibility of any code actually linked (not merely host build scripts). |
| GLib 2.83.0 | [COPYING LGPL 2.1](https://github.com/GNOME/glib/blob/2.83.0/COPYING) | Preserve license, corresponding library source/modifications and relinking rights where applicable. |
| libffi 3.5.0 | [MIT-style LICENSE](https://github.com/libffi/libffi/blob/v3.5.0/LICENSE) | Preserve copyright and permission text. |
| libucontext | [ISC-style LICENSE](https://github.com/utmapp/libucontext/blob/9b1d8f01a6e99166f9808c79966abe10786de8b6/LICENSE) | Preserve notice; include exact fork source as required. |
| libslirp 4.9.1 | [COPYRIGHT](https://github.com/utmapp/libslirp/blob/v4.9.1-release-mirror/COPYRIGHT): BSD-style terms with other file-specific copyrights. | Include actual copyright notices and review each bundled component. |
| libiconv 1.16, gettext 0.22.5, pixman 0.38.0, pkg-config 0.29.2 | Pinned inputs in [UTM sources](https://github.com/utmapp/UTM/blob/3d4b8d8cb1ce93a8b1a9610695c12487685f0c15/patches/sources). | Inspect downloaded archive notices, distinguish host tools from linked libraries, review any static objects and relinking/source obligations. Not yet fully reviewed. |
| QEMU firmware / Meson subprojects | [pc-bios README](https://github.com/utmapp/qemu/blob/6601422e1fff2da1376faafb1e4c2c5cdb2d8003/pc-bios/README) lists separately licensed firmware. | Review every actually shipped firmware hash and subproject source; don't assume QEMU COPYING covers firmware. |
| Existing user-mode runtime / Rust | Pinned litter-ish and RuntimeBridge Cargo.toml. Exact Cargo.lock was not present in repository during review. | Inventory resolved Rust packages, C runtime dependencies, upstream notices, patches and complete corresponding source. Root LICENSE lookup for the pinned litter-ish revision was inconclusive. |
| SwiftTerm 1.19.0 | [MIT-style LICENSE](https://github.com/migueldeicaza/SwiftTerm/blob/464df5207fc2432e16c9a23abe538187196daf5f/LICENSE) | Preserve existing bundled license and provenance. |
| Ubuntu rootfs / kernel / Docker / Compose / BusyBox | Actual signed Ubuntu package versions are exported in packages.tsv for the full VM. | Review per-package copyright/source (including installed dependencies). VM disk is NOT bundled in IPA or published by CI. |
| OpenVSCode / Node and dependencies | Pinned source commit and upstream LICENSE/ThirdPartyNotices already staged for workbench. | Review exact binary release and bundled components, source obligations. |
| AGY, Codex, Claude | User imports reviewed permitted executables; not redistributed by this workflow. | Keep this policy; do not include proprietary binaries or credentials. |

The new iOS CI produces source-inventory.json, provenance.json and DependencyNotices. These are review inputs, not a completed SBOM/legal opinion: static transitive components, firmware-specific rights, the prior runtime and guest package notices need further human verification. No assertion that all licenses are compatible has been made. The repo owner must decide the applicable distribution license and source availability. If constraints cannot be reconciled, keep the full VM build for private research and do not publish the combined app. This is a technical compliance checklist, not legal advice.

## Final workflow

The ordinary workflow default remains unchanged. The optional full_vm flag is wired into Experimental iOS guest build on main only. Selecting it also requires license_reviewed=true, an owner-authored docs/full-vm-distribution-review.json and a root LICENSE. The record must have:
- ownerApproved, combinedWorkLicenseReviewed, allDependenciesReviewed, correspondingSourceReviewed: explicit true only after actual review;
- repositoryLicenseSHA256, sourceInventorySHA256, sourceArchiveSHA256: exact lowercase SHA-256 values;
- sourceArchiveURL: stable public HTTPS URL for the complete corresponding-source archive.

No approval record is created automatically. The same workflow requires successful host TCI Docker/Compose and network regression, builds the actual iPhoneOS framework, verifies the exact inventory and downloaded corresponding-source archive, sets NEXUS_FULL_VM for Release, then checks the IPA framework and notices. It binds additional VM evidence and adds physical iPhone VM checks to the untouched device template. A build success is not device acceptance.

## Prepare a local import image

On a trusted ARM64 Linux build host with Docker, sudo, e2fsprogs, Python and curl:

    bash scripts/prepare-full-vm-image.sh ./nexus-vm-import
    cd nexus-vm-import
    sha256sum -c SHA256SUMS

The script prepares Ubuntu ARM64 kernel (raw Image), initrd, 4 GiB raw ext4 disk, package inventory and SHA256SUMS. Packages are retrieved from signed Ubuntu repositories; exact selected versions are recorded, not claimed bit-for-bit reproducible. It includes the test PID 1 and Docker/Compose. The host regression uses a copy of the disk, not the original import artifact. CI does not publish the image. Review guest package source/license obligations before transferring/distributing it.

Import kernel, initrd and disk separately in the Full VM tab with corresponding SHA-256. For this prepared image, enable the acceptance-boot option and choose 1024 MiB. Enable restricted network only for the network test. After NEXUS_VM_FORWARD_READY, tap Verify local container HTTP. The expected guest markers include actual Docker run, Compose volume, Compose internal DNS/HTTP, host loopback forwarding and clean shutdown. The network mode deliberately has no Internet or LAN egress and cannot pull registry images; this is not general network acceptance. Do not use it to expose sensitive services. Ordinary guest boot requires a separately configured guest console/login; this test image's primary intended use is explicit acceptance boot.

Physical iPhone acceptance must separately test re-launch and persistent disk, clean poweroff, resource pressure, signed framework loading and real providers. No final IPA dispatch is performed by this change.

## Additional Workbench language dependencies

The persistent Workbench lane adds Ubuntu noble clangd-18=1:18.1.3-1 (LLVM/Clang, generally Apache-2.0 with LLVM exceptions, file-specific notices and separate transitive dependencies). Review the exact llvm-toolchain-18 source package, LLVM exceptions, libclang-cpp18/libllvm18, gRPC, protobuf and other selected dependencies and their corresponding source obligations. The same-run rootfs records /opt/nexus-lsp-package-inventory.tsv for the actual packages, including Python LSP and clangd. The existing owner review is not automatically extended or approved by this inventory. No public release is authorized by adding these packages.

## Optional reviewed Workbench server bundles

TypeScript/JavaScript, Rust, Go and Bash profiles can now be staged using a separately owner-reviewed offline bundle. This is not part of the default release workflow; no new optional binaries are bundled or licensed by this change. If used, review exact TypeScript and typescript-language-server packages, npm lockfiles, rust-analyzer/rustc/cargo/std source, gopls/Go module dependencies, bash-language-server/shellcheck and all actually redistributed components, including notices and corresponding source where required. The bundle manifest and hashes are integrity inputs, not license approval.


## Inventory evidence and pending owner review (2026-11-29)

PR #35 merged at `dc36d9c736c3a682632b9699596b3479f69be1cf`. The actual [integrated CI artifact](https://github.com/khov4nfs/nexus-ide/actions/runs/46244221459/artifacts/15306065481) contains 12 source entries, 120 firmware inventory entries and 15 notices. The downloaded inventory SHA-256 is `fef83c6b08ac0a126887fcbba8292a5a16f3375b58534b6fd49738f788b6dbb9`, matching provenance. All 15 notice file hashes match; the firmware binary bytes were not in this artifact. The GPLv2 text in the proposed root LICENSE matches the exact pinned QEMU COPYING Git blob `00ccfbb62888382f5a4ce201a9d5e4bf85bbc373` and SHA-256 `6f04ae8364d0079a192b14635f4b1da294ce18724c034c39a6a41d1b09df6100`.

The new review JSON records these observations and intentionally leaves all four approval fields false. It is not a release authorization. GLib notice coverage, all firmware corresponding sources, static dependencies, the user-mode runtime and Rust dependency resolution, Ubuntu/Workbench package source and notices, and compatibility of the combined work still need actual review. No complete corresponding-source archive URL or digest is established. The verifier remains unchanged and must reject this pending record. Before approving, ensure the inventory for the final candidate still matches, verify the complete source archive at its stable HTTPS URL, and record the owner decision and real hashes. Do not substitute an ordinary GitHub source snapshot for complete corresponding source if it omits dependencies or build inputs.

## Unsigned iOS delivery

The integrated workflow builds an unsigned ARM64 iPhoneOS IPA with `CODE_SIGNING_ALLOWED=NO`, `CODE_SIGNING_REQUIRED=NO` and empty `CODE_SIGN_IDENTITY`. No Apple developer signing key, signing certificate or provisioning profile is required in GitHub Actions. This does not waive distribution obligations. An unsigned IPA is not directly installable on a stock iPhone: SideStore or another legitimate installer signs it on the user's side. Do not collect or commit signing keys, pairing files, certificates, provisioning profiles or Apple account credentials. This follow-up changes licensing documentation only; no signing configuration, release checks or runtime behavior are changed.


## Verified upstream license conflict and source collection

The pinned litter-ish revision has [LICENSE.md](https://github.com/dnakov/litter-ish/blob/c8e9dcb954963b0d9f359b3ad9da871f19b28652/LICENSE.md) (blob 21ee4d545a192e8400a4baa16301491450bd827d), [LICENSE.IOS](https://github.com/dnakov/litter-ish/blob/c8e9dcb954963b0d9f359b3ad9da871f19b28652/LICENSE.IOS) (blob 106cfd4667fac19391c49aebd1d4c96e04436d00) and [embed/Cargo.toml](https://github.com/dnakov/litter-ish/blob/c8e9dcb954963b0d9f359b3ad9da871f19b28652/embed/Cargo.toml). The workspace declares GPL-3.0-or-later and the embedded host inherits that declaration. The legacy iSH license includes an additional GPLv2 grant for certain contributions. It is not yet established whether the entire linked Rust/C runtime and its dependency closure can use that grant. The pinned QEMU LICENSE (blob f19b018486a61aedb113b79f47d04845249666ae) states GPLv2 for the whole emulator. See the [GNU license FAQ](https://www.gnu.org/licenses/gpl-faq.html#v2v3Compatibility). The original GPLv2-only proposal needs owner and compatibility review, not a mechanical license substitution. Obtain explicit compatible licensing from applicable rights holders or redesign the combination and obtain a qualified review; neither is accomplished by this change. The additional iOS terms do not resolve GPL version compatibility.

The Workbench PR lane now collects the actual patched native tracked sources (including recursive submodules), matches the VM source archive digests/revisions against the actual inventory, verifies firmware and notice hashes, captures Cargo vendor sources using the resolved lock, and captures the pinned OpenVSCode checkout plus guest package status. Download `native-corresponding-source-review` from the successful CI run. A separate ARM64 job uses the exact prepared rootfs and signed Ubuntu source indices to download each source package/version. Download `ubuntu-corresponding-source-review`; compare downloaded.tsv with source-packages.tsv and missing.tsv, and verify SHA256SUMS. An empty missing.tsv does not prove complete coverage of the entire app.

These are source-review inputs, not a GPL corresponding-source offer. The native report deliberately sets correspondingSourceComplete and ownerApproved false. Validate generated sources, Cargo and npm dependency/license coverage, exact OpenVSCode/Node build inputs, firmware source, Ubuntu package correspondence and relinking requirements; resolve the combined-work licensing issue first. CI artifacts expire and are not stable public source URLs. Only then assemble an owner-reviewed complete archive, hash it, publish to a stable HTTPS URL and update the distribution record. Do not set approval flags based on artifact generation. Unsigned IPA build remains unchanged. No Apple key is required. New source-collection CI is unverified as of this edit.
