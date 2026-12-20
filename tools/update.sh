#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
if [[ ! -d frames || -L frames || ! frames -ef "$HOME/.local/share/omarchy-dynamic-wallpaper/frames" ]]; then
  echo 'Run this from the installed Liftoff clone.' >&2
  exit 1
fi

pack=liftoff-5k.tar.zst
sha=c34959811bbe0a2b56207f33c443ee74824fc54091fa9d0568415e8f8c37dbda
mkdir -p archive
stage=$(mktemp -d archive/before-v0.2.0.XXXXXXXX)
curl -fsSL --retry 2 -o "$stage/$pack" "https://github.com/zhudatou630/omarchy-dynamic-wallpaper/releases/download/v0.2.0/$pack"
echo "$sha  $stage/$pack" | sha256sum -c -
tar --zstd -xf "$stage/$pack" -C "$stage" --strip-components=1 liftoff/frames
if diff -qr frames "$stage/frames" >/dev/null; then
  echo 'Liftoff v0.2.0 is already installed.'
  rm -r -- "$stage"
  exit 0
else
  [[ $? == 1 ]] || exit 1
fi

# The symlink keeps pointing at frames; the old directory becomes the backup.
mv --exchange -T "$stage/frames" frames
printf 'Liftoff updated. To undo: mv --exchange -T %q %q\n' "$PWD/$stage/frames" "$PWD/frames"
if [[ -f $pack ]]; then
  mv --exchange -T "$stage/$pack" "$pack"
else
  mv -T "$stage/$pack" "$pack"
fi
