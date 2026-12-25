#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
[[ "$(uname -sm)" == "Darwin arm64" ]] || { echo 'macOS arm64 required'; exit 1; }
source .venv/bin/activate
python -c 'import platform; assert platform.machine()=="arm64"'
python character_assets.py
QT_QPA_PLATFORM=offscreen python -B -m unittest discover -s tests
version=$(python -c 'from main import VERSION; print(VERSION)')
mkdir -p build release
tmp=$(mktemp -d "$PWD/build/mac.XXXXXX")
mkdir "$tmp/app.iconset" "$tmp/stage" "$tmp/安装 测试"
for n in 16 32 128 256 512; do
  for factor in 1 2; do
    suffix=""
    if [[ $factor == 2 ]]; then suffix="@2x"; fi
    sips -z "$((factor*n))" "$((factor*n))" assets/portraits/illustrated.png --out "$tmp/app.iconset/icon_${n}x${n}$suffix.png" >/dev/null
  done
done
iconutil -c icns "$tmp/app.iconset"
export COMET_ICON="$tmp/app.icns" COMET_VERSION="$version"
python -m PyInstaller --clean --noconfirm --workpath build/work --distpath build/dist mac.spec
app=build/dist/LittleComet.app
python verify_build.py "$app" arm64
codesign --verify --deep --strict "$app"
ditto "$app" "$tmp/stage/LittleComet.app"
ln -s /Applications "$tmp/stage/Applications"
echo "Ad hoc test build. No Developer ID or notarization." > "$tmp/stage/TEST.txt"
dmg="LittleComet-$version-arm64.dmg"
hdiutil create -volname LittleComet -srcfolder "$tmp/stage" -format UDZO "$tmp/$dmg"
hdiutil attach -readonly -nobrowse -mountpoint "$tmp/mount" "$tmp/$dmg"
trap 'hdiutil detach "$tmp/mount"' EXIT
ditto "$tmp/mount/LittleComet.app" "$tmp/安装 测试/LittleComet.app"
hdiutil detach "$tmp/mount"
trap - EXIT
(cd "$tmp" && "./安装 测试/LittleComet.app/Contents/MacOS/LittleComet" --check-art)
cp "$tmp/$dmg" release/
(cd release && shasum -a 256 "$dmg" > "$dmg.sha256")
