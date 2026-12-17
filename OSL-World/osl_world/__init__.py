# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""OSL World. Self-contained World presets with matching node and OSL shaders."""

__author__ = "Chromaspring"

from pathlib import Path

import bpy
import bpy.utils.previews
from bpy.props import BoolProperty, EnumProperty, IntProperty
from .engine import (
    ACTIVE, BACKUP, CAMERA, ENGINE, GRADIENT, IDENT, PATTERN, ROOM, ROTATE, SCRIPT, STRENGTH,
    BLEND, BLEND_ROTATE, BLEND_FAMILY, BLEND_INDEX, DEFAULT_BLEND, MAX_CYCLES,
    apply_preset, setup_world, blend_enabled, set_blend, ensure_gradient,
)
from . import live_preview, viewport
from .presets import PRESETS, GRADIENT_FAMILY, PSY_FAMILY, ROOM_FAMILY
from .remap import AMOUNT as OLD_REMAP, remap_enabled, set_remap


FAMILY = "_osl_world_family"
FAMILIES = ('All', 'Studio', 'Color', 'Daylight', 'Twilight', 'Metal Studio', GRADIENT_FAMILY, PSY_FAMILY, ROOM_FAMILY)
FILTERS = [(name.upper().replace(" ", "_"), name, "Browse " + name.lower() + " presets", i)
           for i, name in enumerate(FAMILIES)]
SETS = [tuple(i for i, p in enumerate(PRESETS) if j == 0 or p[1] == name)
        for j, name in enumerate(FAMILIES)]
_icons = None
_items = []
RAMPS = [
    ('EASE', "Ease", "Smooth transitions at each color stop", 0),
    ('LINEAR', "Linear", "Interpolate evenly between colors", 1),
    ('SMOOTHER', "Smoother Step", "Extend the flat part of each transition", 2),
    ('CONSTANT', "Constant", "Separate the three colors into solid bands", 3),
]
SHAPES = [
    ('DIRECTIONAL', "Directional", "Project along the tilted axis", 0),
    ('SPHERICAL', "Spherical", "Space colors by angle from the tilted axis", 1),
    ('RADIAL', "Radial", "Sweep colors around the tilted axis", 2),
]


def _cycle_count(get, setter):
    return IntProperty(name="Cycles", min=1, max=MAX_CYCLES, default=1, get=get, set=setter,
                       description="Number of passes through the ramp. Each pass reverses direction",
                       options=set())


def _gradient_option(secondary, key, title, items=None):
    low, high = (0, len(items) - 1) if items else (1, MAX_CYCLES)

    def get(w):
        if _ready(w):
            gradient = w.node_tree.nodes.get(GRADIENT + (" B" if secondary else ""))
            if gradient and key in gradient.inputs:
                return max(low, min(high, round(gradient.inputs[key].default_value)))
        return low

    def set_value(w, value):
        if _ready(w) and w.is_editable and (not secondary or BLEND_ROTATE in w.node_tree.nodes):
            ensure_gradient(w, secondary).inputs[key].default_value = value

    if items is None:
        return _cycle_count(get, set_value)
    return EnumProperty(name=title, items=items, get=get, set=set_value, options=set())


def _family(w):
    return int(w.get(FAMILY, 0))


def _active(w):
    return int(w.get(ACTIVE, 0))


def _set_family(w, family):
    if not _ready(w):
        return
    if _active(w) not in SETS[family]:
        apply_preset(w, SETS[family][0])
    w[FAMILY] = family


def _options(w, context):
    return live_preview.items_for(w, _items[_family(w)], _active(w), False)


def _set_look(w, value):
    if _ready(w):
        apply_preset(w, value)


def _blend_family(w):
    return int(w.get(BLEND_FAMILY, FAMILIES.index(GRADIENT_FAMILY)))


def _blend_active(w):
    return int(w.get(BLEND_INDEX, DEFAULT_BLEND))


def _blend_options(w, context):
    return live_preview.items_for(w, _items[_blend_family(w)], _blend_active(w), True)


def _set_blend_family(w, family):
    if _ready(w) and BLEND in w.node_tree.nodes:
        if _blend_active(w) not in SETS[family]:
            apply_preset(w, SETS[family][0], secondary=True)
        w[BLEND_FAMILY] = family


def _set_blend_look(w, index):
    if _ready(w) and BLEND in w.node_tree.nodes:
        apply_preset(w, index, secondary=True)


def _get_clean(w):
    return _ready(w) and w.node_tree.nodes[CAMERA].inputs[1].default_value > .5


def _set_clean(w, value):
    if _ready(w):
        w.node_tree.nodes[CAMERA].inputs[1].default_value = float(value)


def _ready(w):
    return bool(w and w.get(IDENT) and w.node_tree and
                all(k in w.node_tree.nodes for k in (CAMERA, ROTATE, STRENGTH, ENGINE)))


def _osl_ready(context):
    s = context.scene
    if s.render.engine != 'CYCLES' or not getattr(s.cycles, 'shading_system', False):
        return False
    prefs = context.preferences.addons.get("cycles")
    return s.cycles.device == 'CPU' or bool(prefs and prefs.preferences.compute_device_type == 'OPTIX')


class OSL_WORLD_OT_setup(bpy.types.Operator):
    bl_idname = "osl_world.setup"
    bl_label = "Use OSL World"
    bl_description = "Make a new lighting World and keep a reference to the original World"
    bl_options = {'REGISTER', 'UNDO'}

    use_osl: BoolProperty(name="Use OSL", default=False, options={'SKIP_SAVE'})

    def execute(self, context):
        if self.use_osl and not _osl_ready(context):
            self.report({'WARNING'}, "Enable OSL in Cycles with CPU or OptiX first")
            return {'CANCELLED'}
        s = context.scene
        previous = s.world if _ready(s.world) else None
        if previous:
            family = _family(previous)
        else:
            selected = context.window_manager.osl_world_category
            family = next(i for i, item in enumerate(FILTERS) if item[0] == selected)
        try:
            world = setup_world(s, self.use_osl)
            _set_family(world, family)
            viewport.setup(previous, world)
        except Exception as exc:
            self.report({'ERROR'}, f"Could not set up OSL World. {exc}")
            return {'CANCELLED'}
        return {'FINISHED'}


class OSL_WORLD_OT_step(bpy.types.Operator):
    bl_idname = "osl_world.step"
    bl_label = "Cycle Lighting"
    bl_description = "Cycle through presets in the selected category"
    bl_options = {'UNDO'}

    secondary: BoolProperty(name="Second preset", default=False, options={'SKIP_SAVE'})
    step: IntProperty(default=1, min=-1, max=1, options={'SKIP_SAVE'})

    def execute(self, context):
        w = context.scene.world
        if not _ready(w) or not w.is_editable:
            return {'CANCELLED'}
        if self.secondary and not blend_enabled(w):
            return {'CANCELLED'}
        choices = SETS[_blend_family(w) if self.secondary else _family(w)]
        active = _blend_active(w) if self.secondary else _active(w)
        i = (choices.index(active) + self.step) % len(choices)
        apply_preset(w, choices[i], secondary=self.secondary)
        return {'FINISHED'}


class OSL_WORLD_OT_restore(bpy.types.Operator):
    bl_idname = "osl_world.restore"
    bl_label = "Restore Original World"
    bl_description = "Return to the World that was active before OSL World"
    bl_options = {'UNDO'}

    def execute(self, context):
        scene = context.scene
        w = scene.world
        if not w or not w.get(IDENT):
            return {'CANCELLED'}
        scene.world = w.get(BACKUP)
        return {'FINISHED'}


class OSL_WORLD_OT_preview(bpy.types.Operator):
    bl_idname = "osl_world.preview"
    bl_label = "Preview Scene World"
    bl_description = "Show the scene World in this viewport using Rendered shading"
    bl_options = {'INTERNAL'}

    def execute(self, context):
        shading = context.space_data.shading
        shading.type = 'RENDERED'
        shading.use_scene_world_render = True
        return {'FINISHED'}


def _dropdown(layout, label, owner, prop):
    # Leave room for the entire Ramp Type label even in a narrow sidebar.
    row = layout.split(factor=.40, align=True)
    row.label(text=label)
    row.prop(owner, prop, text="")


def _picker(layout, w, secondary=False):
    prefix = "osl_world_blend_" if secondary else "osl_world_"
    layout.prop(w, prefix + "family", text="Category", expand=False)
    center = layout.row()
    center.alignment = 'CENTER'
    center.template_icon_view(w, prefix + "look", show_labels=True,
                              scale=3.5 if secondary else 5.0, scale_popup=5.0)
    row = layout.row(align=True)
    row.scale_y = 1.2
    prev = row.operator("osl_world.step", text="", icon='TRIA_LEFT')
    prev.step, prev.secondary = -1, secondary
    row.prop(w, prefix + "look", text="")
    nxt = row.operator("osl_world.step", text="", icon='TRIA_RIGHT')
    nxt.step, nxt.secondary = 1, secondary
    index = _blend_active(w) if secondary else _active(w)
    if PRESETS[index][1] == GRADIENT_FAMILY:
        options = layout.column(align=True)
        _dropdown(options, "Ramp Type", w, prefix + "gradient_ramp")
        _dropdown(options, "Shape", w, prefix + "gradient_shape")
        options.prop(w, prefix + "gradient_cycles")


def _blend_panel(layout, w):
    nodes = w.node_tree.nodes
    layout.prop(w, "osl_world_blend", text="Blend Preset")
    if not blend_enabled(w):
        if OLD_REMAP in nodes:
            layout.prop(w, "osl_world_remap", text="Use Saved Remap")
        return
    box = layout.box()
    blend = nodes[BLEND]
    box.prop(blend, "blend_type", text="Mode")
    box.prop(blend.inputs[0], "default_value", text="Amount", slider=True)
    _picker(box, w, secondary=True)
    box.prop(nodes[BLEND_ROTATE].inputs["Angle"], "default_value", text="Rotation Offset")


class OSL_WORLD_PT_world(bpy.types.Panel):
    bl_label = "OSL World"
    bl_idname = "OSL_WORLD_PT_world"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'OSL World'

    def draw(self, context):
        layout = self.layout
        w = context.scene.world
        if not (w and w.get(IDENT)):
            layout.label(text=f"{len(PRESETS)} procedural Worlds", icon='WORLD')
            layout.prop(context.window_manager, "osl_world_category", text="Category", expand=False)
            row = layout.row()
            row.scale_y = 1.4
            row.operator('osl_world.setup', icon='ADD').use_osl = False
            layout.label(text="Keeps your original World.")
            return

        if not _ready(w):
            layout.label(text="World nodes changed", icon='INFO')
            layout.operator("osl_world.restore", icon='LOOP_BACK')
            return

        body = layout.column()
        body.enabled = w.is_editable
        _picker(body, w)
        body.separator()
        nodes = w.node_tree.nodes
        col = body.column(align=True)
        col.prop(nodes[ROTATE].inputs["Angle"], "default_value", text="Rotation")
        col.prop(nodes[STRENGTH].inputs["Strength"], "default_value", text="Power")
        body.prop(w, "osl_world_viewport_gradient")
        if viewport.enabled(w):
            _dropdown(body, "Ramp Type", nodes[viewport.RAMP].color_ramp, "interpolation")
            body.prop(w, "osl_world_viewport_cycles")
        family = PRESETS[_active(w)][1]
        _blend_panel(body, w)
        if family == ROOM_FAMILY and ROOM in nodes:
            inputs = nodes[ROOM].inputs
            panel = body.column(align=True)
            panel.use_property_split = True
            panel.use_property_decorate = False
            for key in ("Depth", "Height", "Skylight", "Wall", "Window", "Accent"):
                panel.prop(inputs[key], "default_value", text=key)
        elif family == PSY_FAMILY and PATTERN in nodes:
            inputs = nodes[PATTERN].inputs
            params = body.column(align=True)
            for key in ("Phase", "Repeats", "Twist", "Warp"):
                params.prop(inputs[key], "default_value", text=key)
        elif family == GRADIENT_FAMILY and GRADIENT in nodes:
            inputs = nodes[GRADIENT].inputs
            group = body.column(align=True)
            group.use_property_split = True
            group.use_property_decorate = False
            for key in ("Top", "Middle", "Base", "Tilt", "Contrast"):
                group.prop(inputs[key], "default_value", text="Tilt (°)" if key == "Tilt" else key)
        if (family not in {PSY_FAMILY, GRADIENT_FAMILY, ROOM_FAMILY} or
                (blend_enabled(w) and PRESETS[_blend_active(w)][1] not in {PSY_FAMILY, GRADIENT_FAMILY, ROOM_FAMILY})):
            body.prop(w, "osl_world_clean", text="Clean Render Background" if viewport.enabled(w) else "Clean Background")
        if w.users > 1:
            body.label(text="Shared World", icon='LINKED')
        shade = context.space_data.shading
        if (shade.type not in {'RENDERED','MATERIAL'} or
            (shade.type == 'MATERIAL' and not shade.use_scene_world) or
            (shade.type == 'RENDERED' and not shade.use_scene_world_render)):
            layout.operator("osl_world.preview", icon='SHADING_RENDERED')
        layout.separator()
        if w.get(SCRIPT):
            if not _osl_ready(context):
                layout.label(text="OSL unavailable", icon='ERROR')
            layout.operator("osl_world.setup", text="Use Native Nodes", icon='NODETREE').use_osl = False
        elif _osl_ready(context):
            layout.operator("osl_world.setup", text="Use OSL Script", icon='TEXT').use_osl = True
        layout.operator("osl_world.restore", icon='LOOP_BACK')


CLASSES = (OSL_WORLD_OT_setup, OSL_WORLD_OT_step, OSL_WORLD_OT_restore,
           OSL_WORLD_OT_preview, OSL_WORLD_PT_world)


def register():
    global _icons
    _icons = bpy.utils.previews.new()
    files = Path(__file__).parent / 'previews'
    for i in range(len(PRESETS)):
        _icons.load(str(i), str(files / f"{i:02}.jpg"), 'IMAGE')
    # Keep the strings alive for Blender's dynamic EnumProperty callbacks.
    for indices in SETS:
        _items.append([(f"P{i:02}", PRESETS[i][0], PRESETS[i][1] + " / " + PRESETS[i][0],
                        _icons[str(i)].icon_id, i) for i in indices])
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.osl_world_category = EnumProperty(
        name="Category", items=FILTERS, default="ALL", options={'SKIP_SAVE'})
    bpy.types.World.osl_world_family = EnumProperty(
        name="Category", items=FILTERS, get=_family, set=_set_family, options=set())
    bpy.types.World.osl_world_look = EnumProperty(
        name="Preset", items=_options, get=_active, set=_set_look, options=set())
    bpy.types.World.osl_world_blend = BoolProperty(
        name="Blend Preset", description="Combine the base World with another lighting preset",
        get=blend_enabled, set=set_blend, options=set())
    bpy.types.World.osl_world_blend_family = EnumProperty(
        name="Blend Category", items=FILTERS, get=_blend_family, set=_set_blend_family, options=set())
    bpy.types.World.osl_world_blend_look = EnumProperty(
        name="Blend Preset", items=_blend_options, get=_blend_active, set=_set_blend_look, options=set())
    bpy.types.World.osl_world_remap = BoolProperty(
        name="Use Saved Remap", description="Use the color ramp already saved in this older World",
        get=remap_enabled, set=set_remap, options=set())
    bpy.types.World.osl_world_clean = BoolProperty(
        name="Clean Background", description="Hide light shapes from the camera while keeping their lighting and reflections",
        get=_get_clean, set=_set_clean, options=set())
    for secondary in (False, True):
        prefix = "osl_world_blend_" if secondary else "osl_world_"
        setattr(bpy.types.World, prefix + "gradient_ramp",
                _gradient_option(secondary, "RampType", "Ramp Type", RAMPS))
        setattr(bpy.types.World, prefix + "gradient_shape",
                _gradient_option(secondary, "Shape", "Shape", SHAPES))
        setattr(bpy.types.World, prefix + "gradient_cycles",
                _gradient_option(secondary, "Cycles", "Cycles"))
    bpy.types.World.osl_world_viewport_cycles = _cycle_count(viewport.cycles, viewport.set_cycles)
    bpy.types.World.osl_world_viewport_gradient = BoolProperty(
        name="Viewport Gradient", description="Show a vertical ramp of environment colors in the viewport only",
        get=viewport.enabled, set=viewport.set_enabled, options=set())
    live_preview.register()


def unregister():
    global _icons
    live_preview.unregister()
    del bpy.types.WindowManager.osl_world_category
    for name in ('osl_world_blend_look', 'osl_world_blend_family', 'osl_world_blend',
                 'osl_world_remap', 'osl_world_clean', 'osl_world_look', 'osl_world_family',
                 'osl_world_viewport_gradient', 'osl_world_gradient_ramp', 'osl_world_gradient_shape',
                 'osl_world_blend_gradient_ramp', 'osl_world_blend_gradient_shape',
                 'osl_world_gradient_cycles', 'osl_world_blend_gradient_cycles', 'osl_world_viewport_cycles'):
        delattr(bpy.types.World, name)
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
    bpy.utils.previews.remove(_icons)
    _icons = None
    _items.clear()
