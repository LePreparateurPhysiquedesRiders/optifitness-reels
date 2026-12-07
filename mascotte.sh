#!/usr/bin/env bash
# Installe Blender (module Python bpy) pour la mascotte 3D « Le Rider ». À lancer seulement quand un montage utilise la mascotte (~400 Mo).
set -u
K="${OPTI_HOME:-$HOME/opti}"; mkdir -p "$K"; cp "$(cd "$(dirname "$0")" && pwd)/mascotte.py" "$K"/
cd "$K"; [ -x bl/bin/python ] || uv venv -q -p 3.13 bl
uv pip install -q --python bl/bin/python bpy && bl/bin/python -c "import bpy; print('Blender', bpy.app.version_string, 'OK')"
