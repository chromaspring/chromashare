# SPDX-License-Identifier: GPL-3.0-or-later
"""Check independent gradient controls and render equivalence in a disposable profile."""
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
import numpy as np
import bl_ext.user_default.osl_world as addon

scene = bpy.context.scene
op = bpy.ops.osl_world
scene.render.engine = 'CYCLES'
scene.cycles.device = 'CPU'
scene.cycles.samples = 1
scene.cycles.use_denoising = False
scene.cycles.use_adaptive_sampling = False
scene.render.resolution_x, scene.render.resolution_y = 96, 48
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'OPEN_EXR'
scene.render.image_settings.color_depth = '32'
scene.camera.data.type = 'PANO'
scene.camera.data.panorama_type = 'EQUIRECTANGULAR'
for obj in scene.objects:
    if obj != scene.camera:
        obj.hide_render = True


def render(path, amount):
    scene.world.node_tree.nodes[addon.BLEND].inputs[0].default_value = amount
    assert bpy.ops.render.render() == {'FINISHED'}
    bpy.data.images["Render Result"].save_render(str(path), scene=scene)
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        pixels = np.array(image.pixels[:], dtype=np.float32).reshape(-1, image.channels)[:, :3]
        assert np.isfinite(pixels).all() and np.ptp(pixels) > .1
        return pixels
    finally:
        bpy.data.images.remove(image)


def settings(w):
    return (w.osl_world_gradient_ramp, w.osl_world_gradient_shape, w.osl_world_gradient_cycles,
            w.osl_world_blend_gradient_ramp, w.osl_world_blend_gradient_shape,
            w.osl_world_blend_gradient_cycles, w.osl_world_viewport_cycles)


def thumbnails(w):
    assert addon.live_preview.refresh(w)
    icons = addon.live_preview._previews
    return [np.array(icons[str((w.session_uid, b))].image_pixels[:]) for b in (False, True)]


assert op.setup() == {'FINISHED'}
w = scene.world
w.osl_world_family = 'SMOOTH_GRADIENTS'
w.osl_world_blend = True
assert settings(w) == ('EASE', 'DIRECTIONAL', 1) * 2 + (1,)
custom = ('LINEAR', 'SPHERICAL', 3, 'SMOOTHER', 'RADIAL', 4, 5)
w.osl_world_gradient_ramp, w.osl_world_gradient_shape = custom[:2]
w.osl_world_blend_gradient_ramp, w.osl_world_blend_gradient_shape = custom[3:5]
start, second = thumbnails(w)
w.osl_world_gradient_cycles = custom[2]
primary, unchanged = thumbnails(w)
assert np.mean(primary != start) > .1 and np.array_equal(unchanged, second)
w.osl_world_blend_gradient_cycles = custom[5]
combined, repeated = thumbnails(w)
assert np.mean(combined != primary) > .1 and np.mean(repeated != second) > .1
w.osl_world_viewport_cycles = custom[6]
for secondary in (False, True):
    assert op.step(step=1, secondary=secondary) == {'FINISHED'}
    assert (w.osl_world_look, w.osl_world_blend_look) == (
        ('P30', 'P31') if secondary else ('P31', 'P30'))
    assert settings(w) == custom
    assert op.step(step=-1, secondary=secondary) == {'FINISHED'}
    assert settings(w) == custom
    assert w.osl_world_look == w.osl_world_blend_look == 'P30'

# Isolate each layer and verify that cycle count changes its rendered lighting.
with TemporaryDirectory() as folder:
    path = Path(folder) / 'gradient.exr'
    native = [render(path, amount) for amount in (0, 1)]
    assert np.mean(np.abs(native[0] - native[1])) > .03
    w.osl_world_gradient_cycles = w.osl_world_blend_gradient_cycles = 1
    for i in (0, 1):
        assert np.mean(np.abs(render(path, i) - native[i])) > .03
    w.osl_world_gradient_cycles, w.osl_world_blend_gradient_cycles = custom[2], custom[5]
    scene.cycles.shading_system = True
    assert op.setup(use_osl=True) == {'FINISHED'}
    w = scene.world
    assert settings(w) == custom
    for i in (0, 1):
        assert np.mean(np.abs(render(path, i) - native[i])) < .002

    w.osl_world_gradient_ramp = 'CONSTANT'
    w.osl_world_blend_gradient_ramp = 'CONSTANT'
    stepped = render(path, .5)
    w.osl_world_family, w.osl_world_blend_family = 'STUDIO', 'COLOR'
    assert op.setup(use_osl=False) == {'FINISHED'}
    scene.cycles.shading_system = False
    w = scene.world
    w.osl_world_family = w.osl_world_blend_family = 'SMOOTH_GRADIENTS'
    assert settings(w) == ('CONSTANT', 'SPHERICAL', 3, 'CONSTANT', 'RADIAL', 4, 5)
    assert np.mean(np.abs(render(path, .5) - stepped)) < .002
    assert np.mean(np.abs(stepped - .5 * (native[0] + native[1]))) > .01

print("Gradient shape, interpolation, ramp cycles, live previews and backend transfer passed")
