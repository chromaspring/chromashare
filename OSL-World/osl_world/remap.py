# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""Preserve saved 1.2 remaps on existing Worlds and backend switches."""

STRENGTH = "OSL World · Strength"
RAMP = "OSL World · Gradient Remap"
AMOUNT = "OSL World · Remap Amount"
MIDPOINT = "OSL World · Remap Midpoint"

# Scene-linear RGBA.
DEFAULT_STOPS = (
    (0.00, (.006, .003, .036, 1)),
    (0.34, (.009, .330, .385, 1)),
    (0.68, (1.00, .360, .185, 1)),
    (1.00, (1.00, .950, .830, 1)),
)


def _target(world):
    if not world or not world.get("_osl_world_v1") or not world.node_tree:
        return None
    bg = world.node_tree.nodes.get(STRENGTH)
    return bg.inputs.get("Color") if bg else None


def remap_enabled(world):
    target = _target(world)
    return bool(target and target.is_linked and target.links[0].from_node.name == AMOUNT)


def _stops(ramp, values):
    elements = ramp.elements
    while len(elements) > 1:
        elements.remove(elements[-1])
    for i, (position, color) in enumerate(values):
        stop = elements.new(position) if i else elements[0]
        stop.position = position
        stop.color = color


def _build(tree, source):
    def add(kind, name, x, y):
        n = tree.nodes.new("ShaderNode" + kind)
        n.name = name
        n.label = name.split(" · ")[-1]
        n.location = (x, y)
        return n

    connect = tree.links.new
    bw = add("RGBToBW", "OSL World · Luminance", 90, -150)
    connect(source, bw.inputs[0])
    lum = bw.outputs[0]

    # Map the selected luminance to the halfway point of the ramp. The
    # denominator stays positive even for a black pixel at a zero midpoint.
    midpoint = add("Math", MIDPOINT, 90, -350)
    midpoint.operation = 'MAXIMUM'
    midpoint.inputs[0].default_value = .4
    midpoint.inputs[1].default_value = .001
    total = add("Math", "OSL World · Remap Range", 300, -350)
    total.operation = 'ADD'
    connect(lum, total.inputs[0])
    connect(midpoint.outputs[0], total.inputs[1])
    factor = add("Math", "OSL World · Remap Coordinate", 510, -280)
    factor.operation = 'DIVIDE'
    connect(lum, factor.inputs[0])
    connect(total.outputs[0], factor.inputs[1])
    ramp = add("ValToRGB", RAMP, 720, -250)
    ramp.color_ramp.interpolation = 'EASE'
    _stops(ramp.color_ramp, DEFAULT_STOPS)
    connect(factor.outputs[0], ramp.inputs[0])

    # Keep highlights above 1.0 bright enough to light the scene.
    gain = add("Math", "OSL World · Highlight Gain", 720, -575)
    gain.operation = 'MAXIMUM'
    gain.inputs[1].default_value = 1
    connect(lum, gain.inputs[0])
    scaled = add("VectorMath", "OSL World · Remapped Light", 1020, -250)
    scaled.operation = 'SCALE'
    connect(ramp.outputs[0], scaled.inputs[0])
    connect(gain.outputs[0], scaled.inputs["Scale"])
    amount = add("MixRGB", AMOUNT, 1230, -120)
    amount.blend_type = 'MIX'
    amount.inputs[0].default_value = 1
    connect(source, amount.inputs[1])
    connect(scaled.outputs[0], amount.inputs[2])
    return amount


def set_remap(world, enabled):
    target = _target(world)
    if not target or not world.is_editable or not target.is_linked or remap_enabled(world) == enabled:
        return
    tree = world.node_tree
    amount = tree.nodes.get(AMOUNT)
    if enabled:
        if amount is None:
            amount = _build(tree, target.links[0].from_socket)
        tree.links.new(amount.outputs[0], target)
    elif amount.inputs[1].is_linked:
        # Bypass the full branch without discarding edits or animation.
        tree.links.new(amount.inputs[1].links[0].from_socket, target)


def copy_remap(old_world, new_world):
    if not _target(old_world):
        return
    src = old_world.node_tree.nodes
    if not all(key in src for key in (RAMP, MIDPOINT, AMOUNT)):
        return
    set_remap(new_world, True)
    dst = new_world.node_tree.nodes
    old = src[RAMP].color_ramp
    new = dst[RAMP].color_ramp
    new.color_mode = old.color_mode
    new.interpolation = old.interpolation
    new.hue_interpolation = old.hue_interpolation
    _stops(new, [(e.position, tuple(e.color)) for e in old.elements])
    for key in (MIDPOINT, AMOUNT):
        dst[key].inputs[0].default_value = src[key].inputs[0].default_value
    set_remap(new_world, remap_enabled(old_world))
