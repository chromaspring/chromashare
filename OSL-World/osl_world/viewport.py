# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""A screen-space World branch for direct viewport rays only."""
import bpy
from bpy.app.handlers import persistent

from . import swatches
from .engine import CAMERA, IDENT, MAX_CYCLES, STRENGTH, node, link

ENABLED = "_osl_world_viewport_gradient"
RAMP = "OSL World · Viewport Ramp"
CYCLES = "OSL World · Viewport Cycles"
GATE = "OSL World · Viewport Only"
BG = "OSL World · Viewport Background"
SWITCH = "OSL World · Viewport Switch"
_saving = _rendering = False


def enabled(w):
    return bool(w and w.get(IDENT) and w.get(ENABLED) and w.node_tree and
                all(k in w.node_tree.nodes for k in (RAMP, GATE, BG, SWITCH)))


def cycles(w):
    if w and w.get(IDENT) and w.node_tree:
        scale = w.node_tree.nodes.get(CYCLES)
        if scale:
            return max(1, min(MAX_CYCLES, round(scale.inputs[1].default_value)))
    return 1


def set_cycles(w, count):
    if not w or not w.get(IDENT) or not w.is_editable or not w.node_tree:
        return
    tree = w.node_tree
    ramp = tree.nodes.get(RAMP)
    if not ramp or not ramp.inputs[0].is_linked:
        return
    scale = tree.nodes.get(CYCLES)
    if scale is None:
        if count == 1:
            return
        # Insert on first edit so existing viewport graphs stay untouched at one.
        source = ramp.inputs[0].links[0].from_socket
        x, y = ramp.location
        scale = node(tree, 'ShaderNodeMath', x - 390, y + 140, CYCLES)
        scale.operation = 'MULTIPLY'
        wave = node(tree, 'ShaderNodeMath', x - 185, y + 140, "OSL World · Viewport Wave")
        wave.operation = 'PINGPONG'
        wave.inputs[1].default_value = 1
        scale.hide = wave.hide = True
        link(tree, source, scale.inputs[0])
        link(tree, scale.outputs[0], wave.inputs[0])
        link(tree, wave.outputs[0], ramp.inputs[0])
    scale.inputs[1].default_value = count


def _build(w):
    tree = w.node_tree
    nodes = tree.nodes
    original = nodes[STRENGTH].outputs[0]
    targets = [edge.to_socket for edge in original.links if edge.to_node.type == 'OUTPUT_WORLD']
    if not targets or not nodes[CAMERA].inputs[0].is_linked or any(k in nodes for k in (RAMP, GATE, BG, SWITCH)):
        return False
    # Leave the entire lighting and blend chain intact, including saved 1.2 remaps.
    coords = node(tree, 'ShaderNodeTexCoord', 150, 1000)
    split = node(tree, 'ShaderNodeSeparateXYZ', 360, 1000)
    link(tree, coords.outputs["Window"], split.inputs[0])
    ramp = node(tree, 'ShaderNodeValToRGB', 560, 1000, RAMP)
    ramp.color_ramp.interpolation = 'EASE'
    for i in range(1, 4):
        ramp.color_ramp.elements.new(i/4)
    link(tree, split.outputs["Y"], ramp.inputs[0])
    bg = node(tree, 'ShaderNodeBackground', 870, 1000, BG)
    link(tree, ramp.outputs["Color"], bg.inputs["Color"])
    gate = node(tree, 'ShaderNodeMath', 700, 600, GATE)
    gate.operation = 'MULTIPLY'
    gate.inputs[1].default_value = 0
    link(tree, nodes[CAMERA].inputs[0].links[0].from_socket, gate.inputs[0])
    switch = node(tree, 'ShaderNodeMixShader', 1100, 450, SWITCH)
    link(tree, gate.outputs[0], switch.inputs[0])
    link(tree, original, switch.inputs[1])
    link(tree, bg.outputs[0], switch.inputs[2])
    for target in targets:
        target.node.location.x = 1350
        link(tree, switch.outputs[0], target)
    return True


def _gate(w, show):
    socket = w.node_tree.nodes[GATE].inputs[1]
    if socket.default_value != float(show):
        socket.default_value = float(show)


def update(w, state):
    nodes = w.node_tree.nodes
    power = nodes[BG].inputs["Strength"]
    if power.default_value != state.power:
        power.default_value = state.power
    ramp = nodes[RAMP].color_ramp
    stops = ramp.elements
    # With stepped interpolation a final stop exactly at 1 would be invisible.
    spacing = 1 / (len(stops) if ramp.interpolation == 'CONSTANT' else len(stops)-1)
    for i, (stop, color) in enumerate(zip(stops, swatches.palette(w, state))):
        if abs(stop.position - i*spacing) > 1e-6:
            stop.position = i*spacing
        rgba = (*color.tolist(), 1.0)
        if any(abs(a-b) > 1e-5 for a, b in zip(stop.color, rgba)):
            stop.color = rgba


def set_enabled(w, show):
    if not w or not w.get(IDENT) or not w.is_editable or not w.node_tree:
        return
    if show:
        if GATE not in w.node_tree.nodes and not _build(w):
            return
        w[ENABLED] = True
        if enabled(w):
            update(w, swatches.read(w))
            activate(w)
    elif enabled(w):
        _gate(w, False)
        w[ENABLED] = False


def setup(previous, w):
    if previous and RAMP not in previous.node_tree.nodes:
        return
    set_enabled(w, True)
    if previous and enabled(w):
        w.node_tree.nodes[RAMP].color_ramp.interpolation = previous.node_tree.nodes[RAMP].color_ramp.interpolation
        set_cycles(w, cycles(previous))
        update(w, swatches.read(w))
        if not enabled(previous):
            set_enabled(w, False)


def paused():
    return _saving or _rendering or bpy.app.is_job_running('RENDER')


def activate(w):
    if not bpy.app.background and not paused():
        _gate(w, True)


def suspend():
    # A saved .blend must render its normal World even with the extension absent.
    for w in bpy.data.worlds:
        if w.is_editable and enabled(w):
            _gate(w, False)


@persistent
def _save_pre(*_):
    global _saving
    _saving = True
    suspend()


@persistent
def _save_end(*_):
    global _saving
    _saving = False


@persistent
def _render_init(*_):
    global _rendering
    _rendering = True
    suspend()


@persistent
def _render_end(*_):
    global _rendering
    _rendering = False


@persistent
def _load_post(*_):
    _render_end()
    _save_end()


_HANDLERS = (('render_init', _render_init), ('render_cancel', _render_end),
             ('render_complete', _render_end), ('save_pre', _save_pre),
             ('save_post', _save_end), ('save_post_fail', _save_end), ('load_post', _load_post))


def register():
    for name, callback in _HANDLERS:
        getattr(bpy.app.handlers, name).append(callback)


def unregister():
    for name, callback in _HANDLERS:
        handlers = getattr(bpy.app.handlers, name)
        if callback in handlers:
            handlers.remove(callback)
    if not bpy.app.background and hasattr(bpy.data, 'worlds'):
        suspend()
    _load_post()
