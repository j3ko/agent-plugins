#!/usr/bin/env bash
# Installs tea from dl.gitea.com, picking the binary for the container's architecture and
# verifying it against the published sha256 before putting it on the PATH.
set -euo pipefail

VERSION="${VERSION:-0.16.0}"

case "$(uname -m)" in
	x86_64) ARCH=amd64 ;;
	aarch64 | arm64) ARCH=arm64 ;;
	armv7l) ARCH=arm-7 ;;
	*) echo "Unsupported architecture: $(uname -m)" >&2; exit 1 ;;
esac

missing=()
command -v curl >/dev/null || missing+=(curl ca-certificates)
command -v xz >/dev/null || missing+=(xz-utils)
if [ ${#missing[@]} -gt 0 ]; then
	apt-get update && apt-get install -y --no-install-recommends "${missing[@]}"
	rm -rf /var/lib/apt/lists/*
fi

ASSET="tea-${VERSION}-linux-${ARCH}.xz"
URL="https://dl.gitea.com/tea/${VERSION}/${ASSET}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

curl -fsSL -o "$TMP/$ASSET" "$URL"
curl -fsSL -o "$TMP/$ASSET.sha256" "$URL.sha256"
(cd "$TMP" && sha256sum -c "$ASSET.sha256")

xz -d "$TMP/$ASSET"
install -m 0755 "$TMP/tea-${VERSION}-linux-${ARCH}" /usr/local/bin/tea
tea --version
