#!/usr/bin/env bash
# Build and verify the exact prepared-data contract, outside the runtime image.
set -euo pipefail
export LC_ALL=C
root=$(cd -- "$(dirname -- "$0")/.." && pwd)
output=$root/.prepared/data
address=127.0.0.1
port=18080
bundle=
verify_only=0
fail() { printf 'PROTOS_WEBSITE_DATA=FAIL %s\n' "$*" >&2; exit 1; }
while (($#)); do
    case $1 in
        --verify-only) verify_only=1; shift ;;
        --output|--ca-bundle|--listen-address|--listen-port)
            (($# >= 2)) || fail "missing value for $1"
            case $1 in
                --output) output=$2 ;;
                --ca-bundle) bundle=$2 ;;
                --listen-address) address=$2 ;;
                --listen-port) port=$2 ;;
            esac
            shift 2 ;;
        *) fail "unknown option: $1" ;;
    esac
done
for tool in jq openssl base64 sha256sum iconv; do
    command -v "$tool" >/dev/null || fail "missing tool: $tool"
done
[[ ! -L $output ]] || fail 'output is a symlink'
output=$(realpath -m -- "$output")
[[ $output != / && $output != "$root" ]] || fail 'unsafe output'
mkdir -p -- "$(dirname -- "$output")"
work=$(mktemp -d -- "$(dirname -- "$output")/.data.work.XXXXXXXX")
cleanup() {
    if [[ -d $work/previous && ! -e $output ]]; then
        mv -T -- "$work/previous" "$output" || return
    fi
    rm -rf -- "$work"
}
trap cleanup EXIT

public=(apple-touch-icon.png favicon-16x16.png favicon-32x32.png favicon.ico
    icon-192x192.png icon-512x512.png site.webmanifest
    protos-branding/{protos-banner,protos-logo-blue,protos-logo,protos-symbol}.png
    assets/{site.css,highlight.css,site.js})
shell=(head-start.html head-end.html body-start.html body-end.html)
content=(learn/index.md learn/{getting-started,guide,tutorials,examples}/index.md
    reference/index.md reference/{language,standard-library}/index.md
    design/index.md community/index.md
    reference/language/changelog/protos-spec-changelog-{0.1.041-0.1.099,0.1.100-0.1.199,0.1.200-0.1.299,0.1.300-0.1.399}/index.md)
fixed=()
for name in "${public[@]}"; do fixed+=("public/$name"); done
for name in "${shell[@]}"; do fixed+=("shell/$name"); done
for name in "${content[@]}"; do fixed+=("content/$name"); done

validate_listen() {
    [[ $address =~ ^(0|[1-9][0-9]{0,2})\.(0|[1-9][0-9]{0,2})\.(0|[1-9][0-9]{0,2})\.(0|[1-9][0-9]{0,2})$ ]] || fail 'invalid IPv4 address'
    for octet in "${BASH_REMATCH[@]:1}"; do
        ((octet <= 255)) || fail 'invalid IPv4 octet'
    done
    [[ $port =~ ^[0-9]{1,5}$ ]] || fail 'invalid port'
    port=$((10#$port))
    ((port >= 1 && port <= 65535)) || fail 'invalid port'
}
check_der() {
    local file=$1 size
    size=$(stat -c %s -- "$file")
    ((size >= 64 && size <= 65536)) || fail 'invalid certificate size'
    openssl x509 -inform DER -in "$file" -outform DER | cmp -s -- "$file" - || fail "invalid certificate: $file"
}
# Regenerate the complete manifest from the exact registry and actual anchors.
# Verification compares this manifest to the stored one; no stored path is opened.
inventory() {
    local dir=$1 name file size limit hash n=0 total=0 anchor
    local -a paths=("${fixed[@]}") anchors=()
    local -A seen=()
    [[ -d $dir && ! -L $dir ]] || fail 'missing prepared directory'
    find "$dir" -mindepth 1 ! -type d ! -type f -print > "$work/special"
    [[ ! -s $work/special ]] || fail 'non-regular entry in prepared data'
    find "$dir/trust" -mindepth 1 -maxdepth 1 -type f -printf '%f\n' | sort > "$work/anchors"
    while IFS= read -r name; do
        printf -v anchor 'anchor-%03d.der' "$n"
        [[ $name == "$anchor" ]] || fail 'unexpected trust anchor name'
        file=$dir/trust/$name
        check_der "$file"
        hash=$(sha256sum < "$file"); hash=${hash%% *}
        [[ ! ${seen[$hash]+present} ]] || fail 'duplicate trust anchor'
        seen[$hash]=1
        size=$(stat -c %s -- "$file")
        total=$((total + size)); n=$((n + 1))
        ((n <= 256 && total <= 4194304)) || fail 'trust limit exceeded'
        anchors+=("trust/$name"); paths+=("trust/$name")
    done < "$work/anchors"
    ((n > 0)) || fail 'empty trust set'
    printf '%s\n' "${paths[@]}" | sort > "$work/expected"
    find "$dir" -type f -printf '%P\n' | grep -vx 'inventory.json' | sort > "$work/actual"
    diff -u "$work/expected" "$work/actual" || fail 'unexpected prepared files'
    : > "$work/records"
    for name in "${paths[@]}"; do
        file=$dir/$name
        [[ -f $file && ! -L $file ]] || fail "missing file: $name"
        case $name in
            public/*) limit=4194304 ;;
            shell/*) limit=65536; iconv -f UTF-8 -t UTF-8 "$file" >/dev/null ;;
            content/*) limit=262144; iconv -f UTF-8 -t UTF-8 "$file" >/dev/null ;;
            trust/*) limit=65536 ;;
        esac
        size=$(stat -c %s -- "$file")
        ((size <= limit)) || fail "size limit: $name"
        hash=$(sha256sum < "$file"); hash=${hash%% *}
        jq -nc --arg path "$name" --arg sha256 "$hash" --argjson bytes "$size" '{path:$path,bytes:$bytes,sha256:$sha256}' >> "$work/records"
    done
    printf '%s\n' "${anchors[@]}" | jq -R . | jq -s . > "$work/trust.json"
    jq -s --arg address "$address" --argjson port "$port" --slurpfile trust "$work/trust.json" \
        '{schemaVersion:1,kind:"protos-website-prepared-data",listen:{address:$address,port:$port},trustAnchors:$trust[0],files:sort_by(.path)}' "$work/records"
}
if ((verify_only)); then
    [[ -f $output/inventory.json && ! -L $output/inventory.json ]] || fail 'missing inventory'
    address=$(jq -er '.listen.address | strings' "$output/inventory.json")
    port=$(jq -er '.listen.port | numbers' "$output/inventory.json")
    validate_listen
    inventory "$output" > "$work/inventory.json"
    jq -es --slurpfile expected "$work/inventory.json" 'length == 1 and .[0] == $expected[0]' "$output/inventory.json" >/dev/null || fail 'inventory mismatch'
    printf 'PROTOS_WEBSITE_DATA=VERIFIED files=%s output=%s\n' "$(jq '.files|length' "$work/inventory.json")" "$output"
else
    validate_listen
    [[ -n $bundle && -f $bundle ]] || fail 'select a CA bundle'
    stage=$work/data
    mkdir -p "$stage/trust"
    for name in "${fixed[@]}"; do
        source=$root/$name
        if [[ $name == shell/* ]]; then source=$root/assets/$name; fi
        [[ -f $source && ! -L $source ]] || fail "not a regular repository file: $source"
        mkdir -p -- "$stage/$(dirname -- "$name")"
        cp -- "$source" "$stage/$name"
    done
    # Split the conventional PEM bundle without interpreting comments.
    awk '/^-----BEGIN CERTIFICATE-----\r?$/ {if (inside) exit 1; inside=1; body=""; next}
         /^-----END CERTIFICATE-----\r?$/ {if (!inside || body=="") exit 1; print body; inside=0; next}
         inside {gsub(/[[:space:]]/, ""); body=body $0}
         END {if (inside) exit 1}' "$bundle" > "$work/pem" || fail 'malformed PEM bundle'
    declare -A seen=()
    n=0; total=0
    while IFS= read -r body; do
        printf '%s' "$body" | base64 --decode > "$work/cert.der" || fail 'invalid PEM base64'
        check_der "$work/cert.der"
        hash=$(sha256sum < "$work/cert.der"); hash=${hash%% *}
        if [[ ${seen[$hash]+present} ]]; then continue; fi
        seen[$hash]=1
        size=$(stat -c %s -- "$work/cert.der")
        total=$((total + size))
        ((n < 256 && total <= 4194304)) || fail 'trust limit exceeded'
        printf -v name 'anchor-%03d.der' "$n"
        mv -- "$work/cert.der" "$stage/trust/$name"
        n=$((n + 1))
    done < "$work/pem"
    inventory "$stage" > "$work/inventory.json"
    mv -- "$work/inventory.json" "$stage/inventory.json"
    if [[ -e $output ]]; then
        [[ -d $output && -f $output/inventory.json ]] || fail 'refusing to replace non-prepared directory'
        mv -T -- "$output" "$work/previous"
    fi
    mv -T -- "$stage" "$output"
    printf 'PROTOS_WEBSITE_DATA=PREPARED files=%s trustAnchors=%s output=%s\n' "$(jq '.files|length' "$output/inventory.json")" "$n" "$output"
fi
