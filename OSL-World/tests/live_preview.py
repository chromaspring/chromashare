# SPDX-License-Identifier: GPL-3.0-or-later
"""Check live picker pixels and render a viewport branch in an isolated file."""
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
import numpy as np
from bl_ext.user_default.osl_world import engine, live_preview, swatches, viewport

s = bpy.context.scene
assert bpy.ops.osl_world.setup() == {'FINISHED'}
w = s.world
nodes = w.node_tree.nodes
power = nodes[engine.STRENGTH].inputs["Strength"]
turn = nodes[engine.ROTATE].inputs["Angle"]
assert w.osl_world_viewport_gradient
for i in range(60):
    w.osl_world_look = f"P{i:02}"
    turn.default_value, power.default_value = 0, 1
    state = swatches.read(w)
    card = swatches.pixels(w, state)
    assert np.ptp(card[..., :3]) and np.isfinite(swatches.palette(w, state)).all()
    turn.default_value = 1.25
    shifted = swatches.pixels(w, swatches.read(w))
    assert not np.array_equal(card, shifted), i
    power.default_value = 2
    assert live_preview.refresh(w)
    assert not live_preview.refresh(w)
    assert swatches.pixels(w, swatches.read(w))[..., :3].mean() > shifted[..., :3].mean()
    assert nodes[viewport.BG].inputs["Strength"].default_value == 2
    assert not swatches.pixels(w, state._replace(power=0))[..., :3].any()

w.osl_world_look = "P51"
w.osl_world_blend = True
assert live_preview.refresh(w)
assert len(live_preview._previews) == 2
assert len(live_preview._cache) == 2
for mode in nodes[engine.BLEND].bl_rna.properties["blend_type"].enum_items:
    nodes[engine.BLEND].blend_type = mode.identifier
    assert np.isfinite(swatches.palette(w, swatches.read(w))).all()
nodes[engine.BLEND].blend_type = 'MIX'
nodes[engine.BLEND].inputs[0].default_value = .4
nodes[engine.BLEND_ROTATE].inputs['Angle'].default_value = .77
assert live_preview.refresh(w)
assert not live_preview.refresh(w)

s.render.engine = 'CYCLES'
s.cycles.device = 'CPU'
s.cycles.use_denoising = False
s.cycles.samples = 4
s.render.resolution_x, s.render.resolution_y = 96, 64
s.render.resolution_percentage = 100
s.render.image_settings.file_format = 'OPEN_EXR'
s.render.image_settings.color_depth = '32'
for obj in s.objects:
    if obj != s.camera:
        obj.hide_render = True


def render(path):
    assert bpy.ops.render.render() == {'FINISHED'}
    bpy.data.images["Render Result"].save_render(str(path), scene=s)
    im = bpy.data.images.load(str(path), check_existing=False)
    pixels = np.array(im.pixels[:]).reshape(64, 96, -1)[..., :3]
    bpy.data.images.remove(im)
    return pixels


with TemporaryDirectory() as directory:
    path = Path(directory) / 'view.exr'
    w.osl_world_viewport_cycles = 4
    w.osl_world_viewport_gradient = False
    original = render(path)
    w.osl_world_viewport_gradient = True
    assert w.osl_world_viewport_cycles == 4
    viewport._gate(w, True)
    assert np.allclose(original, render(path), atol=.0001)
    assert nodes[viewport.GATE].inputs[1].default_value == 0
    # Route viewport rays into a test render instead of opening a window.
    viewport.unregister()
    w.osl_world_viewport_cycles = 1
    viewport._gate(w, True)
    a = render(path)
    s.camera.rotation_euler.x += .7
    s.camera.rotation_euler.z += .5
    b = render(path)
    print("Viewport differences", np.abs(a-b).mean(), np.ptp(a, axis=1).mean(),
          a[0].mean(), a[-1].mean())
    assert np.abs(a-b).mean() < .005
    assert np.ptp(a, axis=1).mean() < .04
    assert np.abs(a[0] - a[-1]).mean() > .1
    assert np.abs(a-original).mean() > .1
    s.camera.data.type = 'ORTHO'
    ortho = render(path)
    print("Ortho difference", np.abs(ortho-a).mean())
    assert np.abs(ortho-a).mean() < .005

    # Downsample the single ramp and compare alternate passes in reverse order.
    # Averaging rows across the image suppresses Cycles pixel filter jitter.
    for count in (2, 4):
        w.osl_world_viewport_cycles = count
        wave = render(path)
        forward = ortho.reshape(64//count, count, 96, 3).mean(axis=(1, 2))
        expected = np.tile(np.concatenate((forward, forward[::-1])), (count//2, 1))
        assert np.abs(wave.mean(axis=1) - expected).mean() < .02

    # A mirror in front of the camera must reflect the original room at every pixel.
    from mathutils import Vector
    center = s.camera.location + s.camera.rotation_euler.to_matrix() @ Vector((0, 0, -12))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=s.camera.data.ortho_scale*.26, location=center)
    sphere = bpy.context.object
    mirror = bpy.data.materials.new("Mirror")
    bsdf = mirror.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Metallic"].default_value = 1
    bsdf.inputs["Roughness"].default_value = 0
    sphere.data.materials.append(mirror)
    with_ramp = render(path)
    viewport._gate(w, False)
    without_ramp = render(path)
    assert np.abs(with_ramp[:8, :8] - without_ramp[:8, :8]).mean() > .01
    assert np.allclose(with_ramp[18:46, 34:62], without_ramp[18:46, 34:62], atol=.0001)
    viewport.register()

print("Live icons, power, rotation, repeated viewport gradient and final render checks passed")
