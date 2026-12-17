# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the enabled extension on the factory scene in an isolated profile."""
import sys
from pathlib import Path

import bpy
import bl_ext.user_default.osl_world as addon

output = Path(sys.argv[sys.argv.index("--") + 1])
scene = bpy.context.scene
original = scene.world
op = bpy.ops.osl_world


def check_blend(world, category, preset):
    nodes = world.node_tree.nodes
    mix = nodes[addon.BLEND]
    assert world.osl_world_blend
    assert world.osl_world_blend_family == category
    assert world.osl_world_blend_look == preset
    assert nodes[addon.STRENGTH].inputs["Color"].links[0].from_node == mix
    assert mix.inputs[1].is_linked and mix.inputs[2].is_linked
    assert mix.inputs[1].links[0].from_socket != mix.inputs[2].links[0].from_socket
    assert mix.blend_type == "MULTIPLY"
    assert mix.inputs[0].default_value == .625
    assert nodes[addon.BLEND_ROTATE].inputs["Angle"].default_value == .75


assert addon.__author__ == "Chromaspring"
assert addon.OSL_WORLD_PT_world.bl_category == 'OSL World'
assert len(addon.PRESETS) == len(addon._icons) == 60
assert addon.FAMILIES[-1] == "Large Rooms"
assert [i for i, p in enumerate(addon.PRESETS) if p[1] == "Large Rooms"] == list(range(48, 60))
assert op.setup() == {'FINISHED'}
world = scene.world
assert world[addon.BACKUP] == original
assert world.osl_world_family == "ALL"
assert not world.osl_world_blend
assert world.osl_world_blend_family == "SMOOTH_GRADIENTS"
assert world.osl_world_blend_look == "P30"
world.osl_world_blend = True
nodes = world.node_tree.nodes
assert nodes[addon.BLEND].blend_type == "MIX"
assert nodes[addon.BLEND].inputs[0].default_value == .5
nodes[addon.BLEND].blend_type = "MULTIPLY"
nodes[addon.BLEND].inputs[0].default_value = .625
nodes[addon.BLEND_ROTATE].inputs["Angle"].default_value = .75
check_blend(world, "SMOOTH_GRADIENTS", "P30")
assert op.step(step=-1, secondary=True) == {'FINISHED'}
check_blend(world, "SMOOTH_GRADIENTS", "P35")
assert world.osl_world_look == "P00"

# Check the full secondary picker and every filtered loop with a fixed base.
for family in addon.FAMILIES:
    category = family.upper().replace(" ", "_")
    world.osl_world_blend_family = category
    expected = [f"P{i:02d}" for i, p in enumerate(addon.PRESETS)
                if family == "All" or p[1] == family]
    world.osl_world_blend_look = expected[0]
    for preset in expected:
        check_blend(world, category, preset)
        assert world.osl_world_family == "ALL" and world.osl_world_look == "P00"
        assert op.step(step=1, secondary=True) == {'FINISHED'}
    assert world.osl_world_blend_look == expected[0]

world.osl_world_blend_family = "PSYCHEDELIC"
world.osl_world_blend_look = "P39"
for idx in range(60):
    check_blend(world, "PSYCHEDELIC", "P39")
    assert world.osl_world_look == f"P{idx:02d}"
    assert op.step(step=1) == {'FINISHED'}
assert world.osl_world_look == "P00"
op.step(step=-1)
assert world.osl_world_look == "P59"
for family in addon.FAMILIES[1:]:
    world.osl_world_family = family.upper().replace(" ", "_")
    first = world.osl_world_look
    for _ in range(12 if family in {"Psychedelic", "Large Rooms"} else 6):
        assert addon.PRESETS[world[addon.ACTIVE]][1] == family
        check_blend(world, "PSYCHEDELIC", "P39")
        op.step(step=1)
    assert world.osl_world_look == first

scene.render.engine = "CYCLES"
scene.render.resolution_x = 192
scene.render.resolution_y = 108
scene.render.resolution_percentage = 100
scene.cycles.device = "CPU"
scene.cycles.samples = 2
scene.cycles.use_denoising = False

# Verify both filtered pickers wrap independently on the new room collection.
assert world.osl_world_family == "LARGE_ROOMS" and world.osl_world_look == "P48"
assert op.step(step=-1) == {'FINISHED'}
assert world.osl_world_look == "P59"
assert op.step(step=1) == {'FINISHED'}
world.osl_world_blend_family = "LARGE_ROOMS"
check_blend(world, "LARGE_ROOMS", "P48")
assert op.step(step=-1, secondary=True) == {'FINISHED'}
check_blend(world, "LARGE_ROOMS", "P59")
world.node_tree.nodes[addon.ROOM].inputs["Depth"].default_value = 2.25

for use_osl in (False, True):
    if use_osl:
        scene.cycles.shading_system = True
        assert op.setup(use_osl=True) == {'FINISHED'}
        world = scene.world
    assert world.osl_world_look == "P48"
    check_blend(world, "LARGE_ROOMS", "P59")
    for name in (addon.ROOM, addon.ROOM + " B"):
        room = world.node_tree.nodes[name]
        assert all(room.inputs[key].type == "RGBA" for key in ("Wall", "Window", "Accent"))
        assert all(room.inputs[key].type == "VALUE" for key in ("Depth", "Height", "Skylight"))
        if use_osl:
            assert room.bytecode
    assert world.node_tree.nodes[addon.ROOM].inputs["Depth"].default_value == 2.25
    assert bpy.ops.render.render() == {'FINISHED'}
    world.osl_world_blend_family = "SMOOTH_GRADIENTS"
    check_blend(world, "SMOOTH_GRADIENTS", "P30")
    assert bpy.ops.render.render() == {'FINISHED'}
    world.osl_world_blend_family = "LARGE_ROOMS"
    world.osl_world_blend_look = "P59"

assert op.setup(use_osl=False) == {'FINISHED'}
scene.cycles.shading_system = False
world = scene.world
assert world.node_tree.nodes[addon.ROOM].inputs["Depth"].default_value == 2.25
check_blend(world, "LARGE_ROOMS", "P59")
assert bpy.ops.wm.save_as_mainfile(filepath=str(output.with_name("rooms.blend")), compress=True,
                                   copy=True) == {'FINISHED'}
world.osl_world_blend_family = "PSYCHEDELIC"
world.osl_world_blend_look = "P39"
world.osl_world_family = "PSYCHEDELIC"
assert world.osl_world_look == "P36"
check_blend(world, "PSYCHEDELIC", "P39")
assert bpy.ops.render.render() == {'FINISHED'}
world.osl_world_look = "P46"
world.node_tree.nodes[addon.PATTERN].inputs["Phase"].default_value = .5
world.osl_world_blend_look = "P42"
assert world.osl_world_look == "P46"
assert world.node_tree.nodes[addon.PATTERN].inputs["Phase"].default_value == .5
scene.cycles.shading_system = True
assert op.setup(use_osl=True) == {'FINISHED'}
world = scene.world
nodes = world.node_tree.nodes
assert nodes[addon.PATTERN].bytecode and nodes[addon.PATTERN].inputs["Phase"].default_value == .5
check_blend(world, "PSYCHEDELIC", "P42")
assert bpy.ops.render.render() == {'FINISHED'}
world.osl_world_blend = False
assert not world.osl_world_blend
assert nodes[addon.STRENGTH].inputs["Color"].links[0].from_node.name != addon.BLEND
assert op.setup(use_osl=False) == {'FINISHED'}
scene.cycles.shading_system = False
world = scene.world
assert not world.osl_world_blend
world.osl_world_blend = True
check_blend(world, "PSYCHEDELIC", "P42")
world.osl_world_family = "METAL_STUDIO"
assert world.osl_world_look == "P24"
assert bpy.ops.render.render() == {'FINISHED'}
world.osl_world_family = "SMOOTH_GRADIENTS"
assert world.osl_world_look == "P30"
world.osl_world_look = "P32"
gradient = world.node_tree.nodes[addon.GRADIENT]
gradient.inputs["Tilt"].default_value = 45
gradient.inputs["Contrast"].default_value = 1.6
world.osl_world_blend_family = "SMOOTH_GRADIENTS"
world.osl_world_blend_look = "P34"
check_blend(world, "SMOOTH_GRADIENTS", "P34")
assert world.osl_world_look == "P32"
assert gradient.inputs["Tilt"].default_value == 45
assert bpy.ops.render.render() == {'FINISHED'}
scene.cycles.shading_system = True
assert op.setup(use_osl=True) == {'FINISHED'}
world = scene.world
assert world.osl_world_look == "P32"
gradient = world.node_tree.nodes[addon.GRADIENT]
assert gradient.bytecode and gradient.inputs["Tilt"].default_value == 45
check_blend(world, "SMOOTH_GRADIENTS", "P34")
assert bpy.ops.render.render() == {'FINISHED'}
world.osl_world_family = "METAL_STUDIO"
assert world.node_tree.nodes[addon.ENGINE].outputs["Lighting"].is_linked
assert not gradient.outputs["Gradient"].is_linked
assert op.setup(use_osl=False) == {'FINISHED'}
world = scene.world
scene.cycles.shading_system = False
world.osl_world_family = "ALL"
world.osl_world_look = "P06"
world.osl_world_clean = True
world.node_tree.nodes[addon.ROTATE].inputs["Angle"].default_value = 1.125
scene.cycles.shading_system = True
assert op.setup(use_osl=True) == {'FINISHED'}
assert scene.world.osl_world_look == "P06"
assert scene.world.node_tree.nodes[addon.ENGINE].bytecode
assert scene.world.osl_world_clean
assert scene.world.node_tree.nodes[addon.ROTATE].inputs["Angle"].default_value == 1.125
check_blend(scene.world, "SMOOTH_GRADIENTS", "P34")
assert bpy.ops.render.render() == {'FINISHED'}
assert op.setup(use_osl=False) == {'FINISHED'}
scene.cycles.shading_system = False
assert op.restore() == {'FINISHED'}
assert scene.world == original
scene.world = None
op.setup()
op.restore()
assert scene.world is None
scene.world = original
bpy.context.window_manager.osl_world_category = "SMOOTH_GRADIENTS"
op.setup()
assert scene.world.osl_world_look == "P30"
assert op.restore() == {'FINISHED'}
bpy.context.window_manager.osl_world_category = "ALL"
op.setup()
scene.world.osl_world_look = "P42"
scene.world.osl_world_blend = True
scene.world.osl_world_blend_look = "P34"
scene.world.node_tree.nodes[addon.BLEND].blend_type = "ADD"
scene.world.node_tree.nodes[addon.BLEND].inputs[0].default_value = .375
addon.viewport._gate(scene.world, True)
assert bpy.ops.wm.save_as_mainfile(filepath=str(output), compress=True) == {'FINISHED'}
print("OSL World preset blending, OSL render, and restore checks passed")
