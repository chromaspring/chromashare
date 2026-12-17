# SPDX-License-Identifier: GPL-3.0-or-later
"""Verify that the saved native World renders with no extension loaded."""
import bpy
from pathlib import Path

world = bpy.context.scene.world
rooms = Path(bpy.data.filepath).name == 'rooms.blend'
assert world['_osl_world_preset'] == (48 if rooms else 42)
assert world['_osl_world_original'].name == 'World'
assert not hasattr(world, 'osl_world_family')
assert not hasattr(world, 'osl_world_blend')
assert world.node_tree.nodes['OSL World · Viewport Only'].inputs[1].default_value == 0
mix = world.node_tree.nodes['OSL World · Strength'].inputs['Color'].links[0].from_node
assert mix.name == 'OSL World · Blend'
if rooms:
    assert world['_osl_world_blend_index'] == 59
    assert mix.blend_type == 'MULTIPLY' and mix.inputs[0].default_value == .625
else:
    assert mix.blend_type == 'ADD' and mix.inputs[0].default_value == .375
assert mix.inputs[1].is_linked and mix.inputs[2].is_linked
assert not any(i.source == 'FILE' and i.filepath for i in bpy.data.images)
assert bpy.ops.render.render() == {'FINISHED'}
print("OSL World standalone render passed")
