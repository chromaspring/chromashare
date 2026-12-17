# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""Render the OSL World reference gallery using Blender in background mode.

From the OSL-World folder, run
blender -b --factory-startup scene/OSL-World-Studio.blend --python-exit-code 1 --python scene/render_gallery.py
The .blend is never re-saved. Existing matching thumbnails will be replaced.
"""
import re
import sys
from pathlib import Path

import bpy

root = Path(__file__).resolve().parents[1]
if not bpy.app.background or Path(bpy.data.filepath).resolve() != root / 'scene' / 'OSL-World-Studio.blend':
    raise RuntimeError("Open the reference scene in background mode as described in the script header.")
sys.path.insert(0, str(root))
from osl_world.engine import ROTATE, STRENGTH, apply_preset, blend_enabled
from osl_world.presets import PRESETS

scene = bpy.context.scene
world = scene.world
assert not blend_enabled(world) and not any(obj.type == 'LIGHT' for obj in scene.objects)
world.node_tree.nodes[ROTATE].inputs['Angle'].default_value = 0
world.node_tree.nodes[STRENGTH].inputs['Strength'].default_value = 1
scene.render.resolution_x = 640
scene.render.resolution_y = 400
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'JPEG'
scene.render.image_settings.quality = 93
scene.render.use_stamp_filename = False
scene.render.use_stamp_date = False
scene.cycles.samples = 40
scene.render.use_persistent_data = True
dest = root / 'gallery' / 'thumbnails'
dest.mkdir(parents=True, exist_ok=True)
for index, (name, category, *_) in enumerate(PRESETS):
    slug = re.sub('[^a-z0-9]+', '-', name.lower()).strip('-')
    path = dest / f'{index+1:02}-{slug}.jpg'
    apply_preset(world, index)
    bpy.context.view_layer.update()
    if bpy.ops.render.render() != {'FINISHED'}:
        raise RuntimeError(f"Could not render {name}")
    bpy.data.images["Render Result"].save_render(str(path), scene=scene)
    print(f"{index+1:02}/{len(PRESETS)}  {category}  {name}", flush=True)
