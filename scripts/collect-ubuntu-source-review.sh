#!/usr/bin/env bash
# Collect actual Ubuntu source packages for a prepared CI rootfs, never its
# binaries or credentials. Missing source versions remain explicit blockers.
set -euo pipefail
test "$(uname -m)" = aarch64
rootfs="$(realpath "$1")"
out="$2"
test -f "$rootfs"
mkdir -p "$out"
out="$(realpath "$out")"
test -z "$(ls -A "$out")"
image="$(docker import --platform linux/arm64 "$rootfs")"
trap 'docker image rm "$image" >/dev/null || true' EXIT
docker run --rm --platform linux/arm64 --mount "type=bind,src=$out,dst=/review" \
  --entrypoint /bin/bash "$image" -eu -c '
set -o pipefail
export LC_ALL=C
export DEBIAN_FRONTEND=noninteractive
umask 022
test -f /usr/share/keyrings/ubuntu-archive-keyring.gpg
dpkg-query -W -f="\${source:Package}\t\${source:Version}\n" | sort -u > /review/source-packages.tsv
test -s /review/source-packages.tsv
for suite in noble noble-updates noble-security; do
    printf "deb-src [signed-by=/usr/share/keyrings/ubuntu-archive-keyring.gpg] https://ports.ubuntu.com/ubuntu-ports %s main universe restricted multiverse\n" "$suite"
done >/tmp/nexus-source.list
aptopts=(-o Dir::Etc::sourcelist=/tmp/nexus-source.list -o Dir::Etc::sourceparts=- -o Acquire::Retries=2 -o APT::Update::Error-Mode=any)
apt-get "${aptopts[@]}" update
mkdir /review/packages
: >/review/downloaded.tsv
: >/review/missing.tsv
while IFS=$'"'"'\t'"'"' read -r package version; do
    [[ "$package" =~ ^[a-z0-9][a-z0-9+.-]*$ && "$version" =~ ^[0-9][A-Za-z0-9:.+~_-]*$ ]] || exit 1
    dest="$(mktemp -d "/review/packages/$package.XXXXXX")"
    if (cd "$dest" && timeout 180 apt-get "${aptopts[@]}" -q source --download-only "$package=$version") &&
       compgen -G "$dest/*.dsc" >/dev/null; then
        printf "%s\t%s\t%s\n" "$package" "$version" "${dest##*/}" >> /review/downloaded.tsv
    else
        rm -rf "$dest"
        printf "%s\t%s\n" "$package" "$version" >> /review/missing.tsv
    fi
done </review/source-packages.tsv
cd /review
find packages -type f -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS
test ! -s SHA256SUMS || sha256sum -c SHA256SUMS >/dev/null
printf "Collected %s source packages; %s missing. Review only, not a complete source offer.\n" "$(wc -l <downloaded.tsv)" "$(wc -l <missing.tsv)"
chmod -R a+rX /review
'
