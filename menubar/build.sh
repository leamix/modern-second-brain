#!/bin/sh
# Сборка и установка BrainBar. --local устанавливает отдельное локальное приложение.
set -e
cd "$(dirname "$0")"
BRAIN_BUILD_ROOT="$(cd .. && pwd -P)"
app_name=BrainBar
build_only=0
for option in "$@"; do
    case "$option" in
        --build-only) build_only=1 ;;
        --local) app_name="BrainBar Local" ;;
        *) echo "Usage: $0 [--local] [--build-only]" >&2; exit 2 ;;
    esac
done
BUILD="build/$app_name.app"
APP="$HOME/Applications/$app_name.app"

rm -rf "$BUILD"
mkdir -p "$BUILD/Contents/MacOS"
cp Info.plist "$BUILD/Contents/Info.plist"
/usr/bin/python3 - "$BUILD/Contents/Info.plist" "$BRAIN_BUILD_ROOT" "${BRAIN_AGENT_LABEL:-}" "$app_name" <<'PY'
import plistlib, sys
path, brain_dir, agent_label, app_name = sys.argv[1:]
with open(path, 'rb') as f:
    info = plistlib.load(f)
info['BrainDirectory'] = brain_dir
if app_name == 'BrainBar Local':
    info['CFBundleIdentifier'] = 'com.leamix.brainbar'
    info['CFBundleName'] = info['CFBundleDisplayName'] = app_name
    agent_label = agent_label or 'com.leamix.brain-sync'
info['BrainAgentLabel'] = agent_label or 'local.brain.sync'
with open(path, 'wb') as f:
    plistlib.dump(info, f)
PY
xcrun swiftc -O -swift-version 5 -target "$(uname -m)-apple-macosx13.0" -parse-as-library -module-cache-path "$PWD/build/module-cache" \
    -o "$BUILD/Contents/MacOS/BrainBar" BrainBar.swift MenuViews.swift ModelSettings.swift
codesign --force --sign - "$BUILD"
if [ "$build_only" = 1 ]; then
    echo "собрано: $PWD/$BUILD"
    exit 0
fi

running=0
# Обе сборки используют исполняемый файл BrainBar. Перезапускаем только установленную по этому пути.
for pid in $(pgrep -x BrainBar || true); do
    [ "$(ps -p "$pid" -o comm=)" = "$APP/Contents/MacOS/BrainBar" ] || continue
    running=1
    kill "$pid"
    attempts=0
    while kill -0 "$pid" 2>/dev/null; do
        if [ "$attempts" -ge 50 ]; then
            echo "Не удалось завершить $APP" >&2
            exit 1
        fi
        sleep 0.1
        attempts=$((attempts + 1))
    done
done
mkdir -p "$HOME/Applications"
rm -rf "$APP"
cp -R "$BUILD" "$APP"
echo "установлено: $APP"
if [ "$running" = 1 ] || [ "$app_name" = "BrainBar Local" ]; then
    open "$APP"
    echo "запущен: $app_name"
fi
exit 0
