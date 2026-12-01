# Android packaging for Piano Coach — build with:  buildozer android debug
# See the "Android" section of CLAUDE.md.

[app]
title = Piano Coach
package.name = pianocoach
package.domain = org.pianocoach
version = 0.1.0

# main.py is the entry point; ship only the app's Python files and assets
source.dir = .
source.include_exts = py,png,ttf
source.exclude_dirs = tests,tools,sheet_music,android,bin,.buildozer,.venv,.git,.vscode,.claude

# python-rtmidi has no Android backend — MIDI goes through android/src/.../MidiBridge.java
# Python is pinned to 3.10: python-for-android's pygame recipe is pygame 2.1.0, whose
# generated C code includes longintrepr.h, which Python 3.11+ no longer provides.
# python3 and hostpython3 must be the same version.
requirements = python3==3.10.14,hostpython3==3.10.14,pygame,pyjnius

icon.filename = %(source.dir)s/assets/piano_icon.png
orientation = landscape
fullscreen = 1

android.api = 34
android.minapi = 24
# 64-bit only: with several archs, python-for-android rebuilds its shared pip venv once per
# arch and leaves a half-upgraded pip that can't import ("open_rich_spinner" ImportError)
android.archs = arm64-v8a
android.accept_sdk_license = True

# Java MIDI receiver, and the <uses-feature> declaring MIDI support
android.add_src = android/src
android.extra_manifest_xml = android/extra_manifest.xml

p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
