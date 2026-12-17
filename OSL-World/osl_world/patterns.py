# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build one small direction-to-phase node group per motif, shared by Worlds."""

import math
import bpy


def pattern_kernel(mode):
    names = ("Vortex", "Waves", "Mandala", "Liquid", "Mirrors", "Ripples")
    title = "OSL World · " + names[mode] + " v1"
    cached = next((g for g in bpy.data.node_groups
                   if not g.library and g.get('osl_world_kernel') == title), None)
    if cached:
        return cached
    t = bpy.data.node_groups.new(title, "ShaderNodeTree")
    t["osl_world_kernel"] = title
    t.interface.new_socket(name='Direction', in_out="INPUT", socket_type="NodeSocketVector").hide_value = True
    for name, lo, hi in (("Repeats", 1, 32), ("Twist", -12, 12), ("Warp", 0, 2), ("Phase", -1000, 1000)):
        socket = t.interface.new_socket(name=name, in_out="INPUT", socket_type="NodeSocketFloat")
        socket.min_value = lo
        socket.max_value = hi
    t.interface.new_socket(name='Cycle', in_out="OUTPUT", socket_type="NodeSocketFloat")
    inputs = t.nodes.new('NodeGroupInput')
    inputs.location = (-460, 0)
    separate = t.nodes.new('ShaderNodeSeparateXYZ')
    separate.location = (-255, 0)
    t.links.new(inputs.outputs['Direction'], separate.inputs[0])
    # Place one column per dependency depth, keeping the generated graph readable.
    heights = {}

    class Value:
        def __init__(self, socket, layer=0):
            self.socket, self.layer = socket, layer

        def __add__(self, b): return op('ADD', self, b)
        def __sub__(self, b): return op('SUBTRACT', self, b)
        def __mul__(self, b): return op('MULTIPLY', self, b)
        __radd__ = __add__
        __rmul__ = __mul__

    def op(operation, *args):
        layer = 1 + max(a.layer for a in args if isinstance(a, Value))
        n = t.nodes.new('ShaderNodeMath')
        n.operation = operation
        n.location = (190 * (layer - 1), heights.get(layer, 0))
        heights[layer] = n.location.y - 206
        for socket, arg in zip(n.inputs, args):
            if isinstance(arg, Value):
                t.links.new(arg.socket, socket)
            else:
                socket.default_value = arg
        return Value(n.outputs[0], layer)

    def sin(a): return op("SINE", a)
    def cos(a): return op("COSINE", a)
    def mag(a): return op("ABSOLUTE", a)

    x, y, z = (Value(s) for s in separate.outputs)
    repeats, twist, warp, phase = (Value(inputs.outputs[k])
                                  for k in ("Repeats", "Twist", "Warp", "Phase"))
    # Integer winding closes the longitude seam. No dependence on UVs or distance.
    n = op('ROUND', repeats)
    if mode in (0, 2, 4, 5):
        a = op("ARCTAN2", z, x)
        r = op("ARCCOSINE", y)
    if mode == 0:
        f = n*a*(1/math.tau) + twist*r + .28*warp*sin(3*a - 7*r)
    elif mode == 1:
        f = n*.76*z + .63*warp*sin(2*x*n + twist*sin(4*z + 2*y)) + .23*cos(5*y + 5*x)
    elif mode == 2:
        f = 2.1*r + .62*warp*cos(n*a + twist*sin(4*r)) + .16*cos(12*r - n*a)
    elif mode == 3:
        f = .45*sin(2*n*x + twist*sin(5*z)) + .38*cos(2*n*z + 2*warp*sin(6*y + 3*x))
        f = f + .32*warp*sin(3*n*(x+y) - 2*sin(5*z))
    elif mode == 4:
        fold = mag(sin(.5*n*a))
        f = mag(2.6*r - fold*(.5+warp)) + .18*cos(13*r + 4*fold*twist)
    else:
        f = .64*n*r + .38*warp*sin(5*a + 3*r) + .18*cos(7*r + twist*sin(3*a))
    result = op("FRACT", f+phase)
    out = t.nodes.new("NodeGroupOutput")
    out.location = (190*result.layer, 0)
    t.links.new(result.socket, out.inputs["Cycle"])
    return t
