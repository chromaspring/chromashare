# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""Analytic directional lights for Blender 5.x. No image dependencies."""

import math
from pathlib import Path
import bpy
from .presets import GRADIENT_FAMILY, GRADIENT_SETTINGS, PRESETS, PSY_FAMILY, PSY_SETTINGS
from .patterns import pattern_kernel
from .presets import ROOM_FAMILY, ROOM_SETTINGS
from .rooms import room_kernel, room_source, CONTROLS
from .remap import AMOUNT as OLD_REMAP, copy_remap, remap_enabled

ENGINE = "OSL World · Environment"
ROOM = "OSL World · Room"
GRADIENT = "OSL World · Gradient"
MAX_CYCLES = 64
GRADIENT_OPTIONS = dict(RampType=0.0, Shape=0.0, Cycles=1.0)
PATTERN = "OSL World · Pattern"
PALETTE = "OSL World · Spectrum"
ROTATE = "OSL World · Rotation"
CAMERA = "OSL World · Camera"
STRENGTH = "OSL World · Strength"
IDENT = "_osl_world_v1"
BACKUP = "_osl_world_original"
ACTIVE = "_osl_world_preset"
SCRIPT = "_osl_world_osl"
BLEND = "OSL World · Blend"
BLEND_ROTATE = "OSL World · Blend Rotation"
BLEND_CAMERA = "OSL World · Blend Camera"
BLEND_INDEX = "_osl_world_blend_index"
BLEND_FAMILY = "_osl_world_blend_family"
LEGACY_ON = "_osl_world_return_to_remap"
DEFAULT_BLEND = next(i for i, preset in enumerate(PRESETS) if preset[1] == GRADIENT_FAMILY)


def rgb(text, power=1):
    def linear(c):
        return c / 12.92 if c < .04045 else ((c + .055) / 1.055) ** 2.4
    return tuple(power * linear(c / 255) for c in bytes.fromhex(text)) + (1.0,)


def parameters(preset):
    name, category, sky, horizon, ground, slope, lights = preset
    if category == ROOM_FAMILY:
        profile, wall, window, power, accent, gain, *settings = ROOM_SETTINGS[name]
        return dict(Wall=rgb(wall), Window=rgb(window, power), Accent=rgb(accent, gain),
                    **dict(zip(CONTROLS, settings, strict=True)))
    if category == PSY_FAMILY:
        mode, repeats, twist, warp, phase, gain, palette = PSY_SETTINGS[name]
        return dict(Repeats=float(repeats), Twist=twist, Warp=warp, Phase=phase)
    if category == GRADIENT_FAMILY:
        tilt, gain = GRADIENT_SETTINGS[name]
        return dict(Top=rgb(sky, gain), Middle=rgb(horizon, gain), Base=rgb(ground, gain),
                    Contrast=slope, Tilt=float(tilt), **GRADIENT_OPTIONS)
    params = dict(Sky=rgb(sky), Horizon=rgb(horizon), Ground=rgb(ground),
                  Slope=slope, Roundness=float(category in {'Daylight', 'Twilight'}))
    for i in range(4):
        az, el, width, height, edge, tint, power = (lights[i] if i < len(lights)
                else (0, 0, 90, 90, .5, "000000", 0))
        a, b = math.radians(az), math.radians(el)
        sa, ca, sb, cb = math.sin(a), math.cos(a), math.sin(b), math.cos(b)
        u = 1 / math.tan(math.radians(width / 2))
        v = 1 / math.tan(math.radians(height / 2))
        j = i + 1
        params[f"Forward{j}"] = (sa*cb, -ca*cb, sb)
        params[f"AxisU{j}"] = (ca*u, sa*u, 0.0)
        params[f"AxisV{j}"] = (-sa*sb*v, ca*sb*v, cb*v)
        params[f"Edge{j}"] = edge
        params[f"Tint{j}"] = rgb(tint, power)
    return params


PARAMS = tuple(parameters(p) for p in PRESETS)


def node(tree, kind, x, y, name=""):
    n = tree.nodes.new(kind)
    n.location = (x, y)
    if name:
        n.name = name
        n.label = name.split(" · ")[-1]
    return n


def link(t, value, socket):
    if isinstance(value, bpy.types.NodeSocket):
        t.links.new(value, socket)
    else:
        socket.default_value = value


def group(name, inputs, outputs):
    t = bpy.data.node_groups.new(name, "ShaderNodeTree")
    t["osl_world_kernel"] = name
    for spec, side in [(inputs, 'INPUT'), (outputs, 'OUTPUT')]:
        for key, kind in spec.items():
            s = t.interface.new_socket(name=key, in_out=side, socket_type="NodeSocket" + kind)
            if kind == "Vector":
                s.hide_value = True
    return t


def calc(t, op, a, b, x, y, clamp=False):
    n = node(t, "ShaderNodeMath", x, y)
    n.operation = op
    n.use_clamp = clamp
    link(t, a, n.inputs[0])
    if b is not None:
        link(t, b, n.inputs[1])
    return n.outputs[0]


def vector(t, op, a, b, x, y):
    n = node(t, "ShaderNodeVectorMath", x, y)
    n.operation = op
    link(t, a, n.inputs[0])
    link(t, b, n.inputs[1])
    return n.outputs[1 if op == 'DOT_PRODUCT' else 0]


def mix(t, factor, a, b, x, y, operation='MIX'):
    n = node(t, "ShaderNodeMixRGB", x, y)
    n.blend_type = operation
    for index, val in enumerate((factor, a, b)):
        link(t, val, n.inputs[index])
    return n.outputs[0]


def emitter():
    t = group("OSL World · Area v1", dict(Direction="Vector", Forward="Vector",
              AxisU="Vector", AxisV="Vector", Edge="Float", Roundness="Float",
              Tint="Color"), dict(Light="Color"))
    g = node(t, "NodeGroupInput", -1100, 100).outputs
    d = g["Direction"]
    f = vector(t, 'DOT_PRODUCT', d, g["Forward"], -880, 340)
    u = vector(t, 'DOT_PRODUCT', d, g["AxisU"], -880, 80)
    v = vector(t, 'DOT_PRODUCT', d, g["AxisV"], -880, -170)
    au = calc(t, 'ABSOLUTE', u, None, -680, 80)
    av = calc(t, 'ABSOLUTE', v, None, -680, -170)
    box = calc(t, 'MAXIMUM', au, av, -460, 80)
    xy = node(t, "ShaderNodeCombineXYZ", -460, -180)
    link(t, u, xy.inputs[0])
    link(t, v, xy.inputs[1])
    length = node(t, "ShaderNodeVectorMath", -260, -180)
    length.operation = 'LENGTH'
    link(t, xy.outputs[0], length.inputs[0])
    radius = node(t, "ShaderNodeMix", -40, 50)
    radius.data_type = 'FLOAT'
    link(t, g["Roundness"], radius.inputs[0])
    link(t, box, radius.inputs[2])
    link(t, length.outputs[1], radius.inputs[3])
    delta = calc(t, 'SUBTRACT', f, radius.outputs[0], 170, 250)
    edge = node(t, "ShaderNodeMapRange", 380, 220)
    edge.interpolation_type = 'SMOOTHSTEP'
    link(t, delta, edge.inputs[0])
    link(t, g["Edge"], edge.inputs[2])
    color = mix(t, edge.outputs[0], (0, 0, 0, 1), g["Tint"], 610, 110)
    link(t, color, node(t, "NodeGroupOutput", 840, 120).inputs["Light"])
    return t


def native_kernel():
    name = "OSL World · Lighting v1"
    shared = next((g for g in bpy.data.node_groups if g.get("osl_world_kernel") == name
                   and not g.library), None)
    if shared:
        return shared
    spec = dict(Direction="Vector")
    for key, val in PARAMS[0].items():
        spec[key] = "Float" if isinstance(val, (float, int)) else ("Color" if len(val)==4 else "Vector")
    t = group(name, spec, dict(Lighting="Color", Backdrop="Color"))
    g = node(t, "NodeGroupInput", -1100, 100).outputs
    z = node(t, "ShaderNodeSeparateXYZ", -880, 420)
    link(t, g["Direction"], z.inputs[0])
    h = calc(t, 'MULTIPLY', z.outputs[2], g["Slope"], -680, 440)
    neg = calc(t, 'MULTIPLY', h, -1.0, -470, 560)
    bottom = mix(t, neg, g["Horizon"], g["Ground"], -240, 480)
    sky = mix(t, h, bottom, g["Sky"], -20, 480)
    kernel = emitter()
    cumulative = sky
    for i in range(4):
        area = node(t, "ShaderNodeGroup", -480 + 210*i, 40 - i*130, f"Light {i+1}")
        area.node_tree = kernel
        for socket in area.inputs:
            suffix = "" if socket.name in {"Direction", "Roundness"} else str(i+1)
            link(t, g[socket.name+suffix], socket)
        cumulative = vector(t, 'ADD', cumulative, area.outputs[0], 215 + i*195, 310 - i*125)
    output = node(t, "NodeGroupOutput", 1010, 150)
    link(t, cumulative, output.inputs["Lighting"])
    link(t, sky, output.inputs["Backdrop"])
    return t


def gradient_kernel():
    name = "OSL World · Gradient v3"
    shared = next((t for t in bpy.data.node_groups
                   if not t.library and t.get("osl_world_kernel") == name), None)
    if shared:
        return shared
    t = group(name, dict(Direction="Vector", Top="Color", Middle="Color", Base="Color",
                         Contrast="Float", Tilt="Float", RampType="Float", Shape="Float", Cycles="Float"),
              dict(Gradient="Color"))
    for key, lo, hi in (("Contrast", .01, 12), ("Tilt", -180, 180),
                        ("RampType", 0, 3), ("Shape", 0, 2), ("Cycles", 1, MAX_CYCLES)):
        socket = t.interface.items_tree[key]
        socket.min_value, socket.max_value = lo, hi
    t.interface.items_tree["Cycles"].default_value = 1
    g = node(t, "NodeGroupInput", -2500, 100).outputs

    def choose(key, threshold, a, b, x, y):
        test = calc(t, 'GREATER_THAN', g[key], threshold, x, y+240)
        n = node(t, "ShaderNodeMix", x, y)
        n.data_type = 'FLOAT'
        link(t, test, n.inputs[0])
        link(t, a, n.inputs[2])
        link(t, b, n.inputs[3])
        return n.outputs[0]

    # Rotate into the gradient's frame. Local Z is the original directional dot
    # product, latitude gives spherical distance, and longitude gives a radial sweep.
    radians = calc(t, 'RADIANS', g["Tilt"], None, -2300, 0)
    rotate = node(t, "ShaderNodeVectorRotate", -2100, 100)
    rotate.rotation_type = 'Y_AXIS'
    rotate.invert = True
    link(t, g["Direction"], rotate.inputs["Vector"])
    link(t, radians, rotate.inputs["Angle"])
    separate = node(t, "ShaderNodeSeparateXYZ", -1900, 100)
    link(t, rotate.outputs[0], separate.inputs[0])
    x, y, z = separate.outputs
    latitude = calc(t, 'ARCSINE', z, None, -1700, 100)
    longitude = calc(t, 'ARCTAN2', y, x, -1700, -140)
    spherical = calc(t, 'MULTIPLY', latitude, 2/math.pi, -1500, 100)
    radial = calc(t, 'MULTIPLY', longitude, 1/math.pi, -1500, -140)
    h = choose("Shape", .5, z, spherical, -1300, 100)
    h = choose("Shape", 1.5, h, radial, -1100, -160)
    # One pass spans [-1, 1]. Fold before contrast so each pass uses the full ramp.
    phase = calc(t, 'ADD', h, 1.0, -900, 100)
    phase = calc(t, 'MULTIPLY', phase, g["Cycles"], -700, 100)
    wave = calc(t, 'PINGPONG', phase, 2.0, -500, 100)
    h = calc(t, 'SUBTRACT', wave, 1.0, -300, 100)
    side = calc(t, 'GREATER_THAN', h, 0.0, -100, 340)
    end = mix(t, side, g["Base"], g["Top"], 100, 340)
    distance = calc(t, 'ABSOLUTE', h, None, -100, -50)
    contrast = calc(t, 'MAXIMUM', g["Contrast"], .01, -100, -300)
    linear = calc(t, 'MULTIPLY', distance, contrast, 100, -50, clamp=True)

    def curve(kind, y):
        n = node(t, "ShaderNodeMapRange", 300, y)
        n.interpolation_type = kind
        link(t, linear, n.inputs[0])
        return n.outputs[0]

    ease = curve('SMOOTHSTEP', 20)
    smoother = curve('SMOOTHERSTEP', -320)
    constant = calc(t, 'GREATER_THAN', linear, .5, 300, -660)
    factor = choose("RampType", .5, ease, linear, 500, 20)
    factor = choose("RampType", 1.5, factor, smoother, 700, -260)
    factor = choose("RampType", 2.5, factor, constant, 900, -540)
    color = mix(t, factor, g["Middle"], end, 1100, 100)
    link(t, color, node(t, "NodeGroupOutput", 1300, 100).inputs["Gradient"])
    return t


def osl_node(tree, filename="osl_world.osl", name=ENGINE, existing=None):
    from cycles import osl
    src = (room_source() if filename == "large_rooms.osl" else
           Path(__file__).with_name(filename).read_text(encoding="utf-8"))
    text = next((b for b in bpy.data.texts if b.name.startswith(filename)
                 and b.as_string() == src and b.is_in_memory), None)
    if text is None:
        text = bpy.data.texts.new(filename)
        text.write(src)
    n = existing or node(tree, 'ShaderNodeScript', -420, 240, name)
    previous = n.script
    n.mode = 'INTERNAL'
    n.script = text
    if not osl.update_script_node(n, lambda level, message: print("OSL World", message)):
        if existing is None:
            tree.nodes.remove(n)
        else:
            n.script = previous
        raise RuntimeError(f"Cycles could not compile {filename}")
    return n


def _layer_name(key, secondary):
    return key + " B" if secondary else key


def ensure_gradient(world, secondary=False):
    """Create or upgrade one layer's gradient, retaining v1 sockets and their links."""
    t = world.node_tree
    name = _layer_name(GRADIENT, secondary)
    n = t.nodes.get(name)
    if n is not None and all(key in n.inputs for key in GRADIENT_OPTIONS):
        return n
    # Changing the group interface shifts the output socket identifier. Record
    # connections by name before swapping the kernel or recompiling the script.
    if n is not None:
        values = {s.name: s.default_value if s.type == 'VALUE' else tuple(s.default_value)
                  for s in n.inputs}
        sources = {s.name: edge.from_socket for s in n.inputs for edge in s.links}
        targets = [edge.to_socket for edge in n.outputs["Gradient"].links]
    creating = n is None
    if world.get(SCRIPT):
        n = osl_node(t, "gradient.osl", name, existing=n)
    else:
        if creating:
            n = node(t, "ShaderNodeGroup", -420, 620, name)
        n.node_tree = gradient_kernel()
    if creating:
        n.location = (-420, -1700 if secondary else 620)
        n.width = 210
        direction = t.nodes[BLEND_ROTATE if secondary else ROTATE].outputs[0]
        link(t, direction, n.inputs["Direction"])
    else:
        for key, value in values.items():
            n.inputs[key].default_value = value
        for key, source in sources.items():
            if not n.inputs[key].is_linked:
                link(t, source, n.inputs[key])
        for target in targets:
            if not target.is_linked:
                link(t, n.outputs["Gradient"], target)
    return n


def _base_mix(t):
    # The lighting and visible background share a single clean-background switch.
    return next(edge.to_node for edge in t.nodes[CAMERA].outputs[0].links
                if edge.to_node.name != BLEND_CAMERA)


def _layer_source(world, index, secondary):
    """Resolve one independent set of shader inputs, sharing immutable kernels."""
    t = world.node_tree
    preset, family = PRESETS[index][:2]
    offset = -2320 if secondary else 0
    direction = t.nodes[BLEND_ROTATE if secondary else ROTATE].outputs[0]
    if family == ROOM_FAMILY:
        key, filename, height = ROOM, "large_rooms.osl", 1650
    elif family == PSY_FAMILY:
        key, filename, height = PATTERN, "patterns.osl", 1000
    elif family == GRADIENT_FAMILY:
        key, filename, height = GRADIENT, "gradient.osl", 620
    else:
        key, filename, height = ENGINE, "osl_world.osl", 240
    name = _layer_name(key, secondary)
    n = ensure_gradient(world, secondary) if key == GRADIENT else t.nodes.get(name)
    if n is None:
        if world.get(SCRIPT):
            n = osl_node(t, filename, name)
        else:
            n = node(t, "ShaderNodeGroup", -420, height + offset, name)
            if key not in (PATTERN, ROOM):
                n.node_tree = native_kernel()
        n.location = (-420, height + offset)
        n.width = 210

    if key == ROOM:
        profile = ROOM_SETTINGS[preset][0]
        if world.get(SCRIPT):
            n.inputs["Profile"].default_value = profile
        else:
            kernel = room_kernel(profile)
            if n.node_tree != kernel:
                n.node_tree = kernel
        sources = (n.outputs["Room"],) * 2
    elif key == PATTERN:
        mode, _, _, _, _, gain, palette = PSY_SETTINGS[preset]
        if world.get(SCRIPT):
            n.inputs["Pattern"].default_value = mode
        else:
            kernel = pattern_kernel(mode)
            if n.node_tree != kernel:
                n.node_tree = kernel
        ramp_name = _layer_name(PALETTE, secondary)
        ramp = t.nodes.get(ramp_name)
        if ramp is None:
            ramp = node(t, "ShaderNodeValToRGB", -140, height + offset, ramp_name)
            ramp.color_ramp.interpolation = 'EASE'
            for k in range(1, 5):
                ramp.color_ramp.elements.new(k / 5)
        if not ramp.inputs[0].is_linked:
            link(t, n.outputs["Cycle"], ramp.inputs[0])
        for i, stop in enumerate(ramp.color_ramp.elements):
            stop.color = rgb(palette[i % 5], gain)
        sources = (ramp.outputs[0],) * 2
    elif key == GRADIENT:
        sources = (n.outputs["Gradient"],) * 2
    else:
        sources = n.outputs["Lighting"], n.outputs["Backdrop"]

    if not n.inputs["Direction"].is_linked:
        link(t, direction, n.inputs["Direction"])
    for socket, value in PARAMS[index].items():
        if key == GRADIENT and socket in GRADIENT_OPTIONS:
            continue  # Retain the layer's ramp options while browsing presets.
        n.inputs[socket].default_value = value
        if (key == ENGINE and secondary) or (key == ROOM and socket in CONTROLS[2:-1]):
            n.inputs[socket].hide = True
    n.label = ("B · " if secondary else "") + preset
    camera_mix = t.nodes[BLEND_CAMERA] if secondary else _base_mix(t)
    for i, source in enumerate(sources, 1):
        socket = camera_mix.inputs[i]
        if not socket.is_linked or socket.links[0].from_socket != source:
            link(t, source, socket)


def blend_enabled(world):
    if not world or not world.get(IDENT) or not world.node_tree:
        return False
    bg = world.node_tree.nodes.get(STRENGTH)
    return bool(bg and bg.inputs["Color"].is_linked and
                bg.inputs["Color"].links[0].from_node.name == BLEND)


def _sampling(world):
    if not hasattr(world, "cycles"):
        return
    indices = [world.get(ACTIVE, 0)]
    if blend_enabled(world):
        indices.append(world.get(BLEND_INDEX, DEFAULT_BLEND))
    suns = (light for i in indices for light in PRESETS[i][-1] if light[-1] > 40)
    tightest = min((min(light[2:4]) for light in suns), default=180)
    world.cycles.sampling_method = 'MANUAL'
    world.cycles.sample_map_resolution = 1536 if tightest <= 5 else (1024 if tightest <= 10 else 512)


def apply_preset(world, index, secondary=False):
    _layer_source(world, index, secondary)
    world[BLEND_INDEX if secondary else ACTIVE] = index
    _sampling(world)


def _make_blend(world):
    t = world.node_tree
    turn = node(t, 'ShaderNodeVectorRotate', -690, -600, BLEND_ROTATE)
    turn.rotation_type = 'Z_AXIS'
    turn.invert = True
    link(t, t.nodes[ROTATE].outputs[0], turn.inputs["Vector"])
    source = _base_mix(t).outputs[0]
    camera = node(t, "ShaderNodeMixRGB", 200, -830, BLEND_CAMERA)
    link(t, t.nodes[CAMERA].outputs[0], camera.inputs[0])
    apply_preset(world, world.get(BLEND_INDEX, DEFAULT_BLEND), secondary=True)
    layer = node(t, 'ShaderNodeMixRGB', 480, -810, BLEND)
    layer.blend_type = 'MIX'
    layer.inputs[0].default_value = .5
    link(t, source, layer.inputs[1])
    link(t, camera.outputs[0], layer.inputs[2])
    return layer


def set_blend(world, enabled):
    if not world.get(IDENT) or not world.is_editable or blend_enabled(world) == enabled:
        return
    t = world.node_tree
    output = t.nodes[STRENGTH].inputs["Color"]
    if enabled:
        # A saved 1.2 remap stays dormant while blending. Never stack both effects.
        world[LEGACY_ON] = remap_enabled(world)
        layer = t.nodes.get(BLEND) or _make_blend(world)
        source = layer.outputs[0]
    elif world.get(LEGACY_ON) and OLD_REMAP in t.nodes:
        source = t.nodes[OLD_REMAP].outputs[0]
    else:
        source = _base_mix(t).outputs[0]
    link(t, source, output)
    _sampling(world)


def _copy_layers(old, world):
    before, after = old.node_tree.nodes, world.node_tree.nodes
    copy_remap(old, world)
    if BLEND in before:
        for key in (BLEND_FAMILY, BLEND_INDEX):
            if key in old:
                world[key] = old[key]
        layer = _make_blend(world)
        layer.blend_type = before[BLEND].blend_type
        layer.inputs[0].default_value = before[BLEND].inputs[0].default_value
        after[BLEND_ROTATE].inputs["Angle"].default_value = before[BLEND_ROTATE].inputs["Angle"].default_value
        if blend_enabled(old):
            set_blend(world, True)
            world[LEGACY_ON] = bool(old.get(LEGACY_ON))
    for secondary, prop in ((False, ACTIVE), (True, BLEND_INDEX)):
        if prop not in old:
            continue
        index = old[prop]
        # Preserve a dormant gradient's non-default options across backend changes.
        gradient = _layer_name(GRADIENT, secondary)
        if gradient in before and gradient not in after:
            inputs = before[gradient].inputs
            if any(k in inputs and inputs[k].default_value != default
                   for k, default in GRADIENT_OPTIONS.items()):
                target = ensure_gradient(world, secondary)
                for key in GRADIENT_OPTIONS:
                    if key in inputs:
                        target.inputs[key].default_value = inputs[key].default_value
        special = {GRADIENT_FAMILY: GRADIENT, PSY_FAMILY: PATTERN, ROOM_FAMILY: ROOM}.get(PRESETS[index][1])
        if special:
            name = _layer_name(special, secondary)
            if name in before and name in after:
                for key in PARAMS[index]:
                    if key in before[name].inputs:
                        after[name].inputs[key].default_value = before[name].inputs[key].default_value


def setup_world(scene, use_osl=False):
    original = scene.world
    old = original if original and original.get(IDENT) else None
    previous = old.get(BACKUP) if old else original
    world = bpy.data.worlds.new("OSL World · Script" if use_osl else "OSL World")
    try:
        if previous:
            world[BACKUP] = previous
        world[IDENT] = 1
        world[SCRIPT] = bool(use_osl)
        t = world.node_tree
        t.nodes.clear()
        tex = node(t, 'ShaderNodeTexCoord', -890, 240)
        turn = node(t, 'ShaderNodeVectorRotate', -680, 240, ROTATE)
        turn.rotation_type = 'Z_AXIS'
        turn.invert = True
        link(t, tex.outputs["Generated"], turn.inputs["Vector"])
        if use_osl:
            n = osl_node(t)
        else:
            n = node(t, "ShaderNodeGroup", -420, 240, ENGINE)
            n.node_tree = native_kernel()
        n.width = 210
        link(t, turn.outputs[0], n.inputs["Direction"])
        for s in n.inputs:
            if not s.is_linked:
                s.hide = True
        path = node(t, "ShaderNodeLightPath", -420, -160)
        camera = node(t, "ShaderNodeMath", -130, -110, CAMERA)
        camera.label = "Hide emitters from camera"
        camera.operation = 'MULTIPLY'
        camera.inputs[1].default_value = 0
        link(t, path.outputs["Is Camera Ray"], camera.inputs[0])
        color = mix(t, camera.outputs[0], n.outputs["Lighting"], n.outputs["Backdrop"], 90, 250)
        bg = node(t, 'ShaderNodeBackground', 310, 250, STRENGTH)
        link(t, color, bg.inputs["Color"])
        link(t, bg.outputs[0], node(t, 'ShaderNodeOutputWorld', 540, 250).inputs["Surface"])
        if old:
            before = old.node_tree.nodes
            for name, key in ((ROTATE, "Angle"), (CAMERA, 1), (STRENGTH, "Strength")):
                if name in before:
                    t.nodes[name].inputs[key].default_value = before[name].inputs[key].default_value
        index = int(old.get(ACTIVE, 0)) if old else 0
        apply_preset(world, index)
        if old:
            _copy_layers(old, world)
        scene.world = world
    except Exception:
        bpy.data.worlds.remove(world)
        raise
    return world
