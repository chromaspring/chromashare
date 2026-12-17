# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""Analytic interiors. Emit the same directional lighting field as nodes or OSL."""

from functools import lru_cache
import bpy

PROFILES = ("Industrial", "Cathedral", "Atrium", "Hangar")
CONTROLS = ("Depth", "Height", "Pitch", "Bays", "Width", "Sill", "Opening", "Rows", "Strip", "Skylight")
COLORS = ("Wall", "Window", "Accent")


def _field(profile, make, inputs):
    """Intersect a ray with a pitched hall, then shade its architectural surfaces."""
    class F:
        def __init__(self, value): self.v = value
        def __add__(self, other): return op("ADD", self, other)
        def __sub__(self, other): return op("SUBTRACT", self, other)
        def __rsub__(self, other): return op("SUBTRACT", other, self)
        def __truediv__(self, other): return op("DIVIDE", self, other)
        def __mul__(self, other): return op("MULTIPLY", self, other)
        def __abs__(self): return op("ABSOLUTE", self)
        def __lt__(self, other): return op("LESS_THAN", self, other)
        def __gt__(self, other): return op("GREATER_THAN", self, other)
        __radd__ = __add__
        __rmul__ = __mul__

    def op(kind, *args):
        return F(make(kind, *(v.v if isinstance(v, F) else v for v in args)))

    def high(a, b): return op("MAXIMUM", a, b)
    def low(a, b): return op("MINIMUM", a, b)
    def cell(a): return abs(op("FRACT", a + .5)-.5)
    def sat(a): return low(high(a, 0), 1)
    def ease(a): return sat(a*60+.5)
    def pane(a, width): return ease(width-abs(a))

    x, y, z, depth, height, pitch, bays, width, sill, opening, rows, strip, skylight = map(F, inputs)
    floor_z = .24
    depth = high(depth, .5)
    height = high(height, pitch+.18)
    side_ray, end_ray = abs(x), abs(y)/depth
    top_ray = (z + pitch*side_ray)/height
    bottom_ray = z*(-1/floor_z)
    wall_ray = high(side_ray, end_ray)
    inv_t = high(high(top_ray, bottom_ray), wall_ray)
    u, v, h = x/inv_t, y/inv_t, z/inv_t
    ax = abs(u)
    top = top_ray > wall_ray
    floor = bottom_ray > wall_ray
    walls = 1-top-floor
    end = end_ray > side_ray
    side = 1-end
    vertical = (h+floor_z)/(height+floor_z-pitch*ax)
    lateral = end*u + side*v
    bay = cell(lateral*bays)
    rib = cell(v*bays)
    frame = pane(bay, .454)
    roof_grid = pane(rib, .45)
    light_lane = cell(u*rows + .5)
    roof_light = pane(light_lane, strip)*roof_grid
    # Recess the wall panels and pick out the columns, cornice, and base course.
    panels = (.34+.66*frame)*(.38+.62*vertical)
    molding = pane(vertical-.085, .019) + pane(vertical-.934, .021)
    wall_tone = .095 + .77*panels + .28*molding + .12*pane(bay-.45, .016)
    height_in_pane = (vertical-sill)/opening
    edge = bay/width
    arch = 1-.28*edge*edge if profile == 1 else 1.0
    opening_mask = ease(width-bay)*ease(height_in_pane)*ease(arch-height_in_pane)
    panes = (1-.91*pane(bay, .014))*(1-.89*pane(height_in_pane-.47,.023))
    windows = opening_mask*panes
    accent = pane(vertical-.11,.008)*frame
    roof_tone = .09+.34*roof_grid*(.42+.58*pane(light_lane,.464))
    floor_tone = .19+.29*ax + .09*abs(v)/depth
    floor_tone = floor_tone*(1-.25*pane(rib-.5,.009))*(1-.2*pane(cell(u*2),.009))
    floor_glow = (.018+.075*ax*ax)*(.4+.6*pane(rib,.34))

    if profile == 0:
        # Glazed warehouse side bays, a loading door and structural trusses.
        door = pane(u,.48)*ease(.53-vertical)
        slats = .4+.38*pane(cell(vertical*18),.42)
        wall_tone = wall_tone*(1-end*door) + end*door*slats
        windows = windows*(1-end*door)*(1-.84*pane(cell(bay*5),.026))
        accent = accent + end*pane(ax-.49,.012)*ease(.53-vertical)
        truss = pane(abs(rib-.25)-.2*cell(u*4),.015)
        roof_tone = roof_tone*(1-.62*truss)
        roof_light = roof_light*(1-.9*truss)
    elif profile == 1:
        # Lancets, a stained-glass rose on each end wall and a ribbed vault.
        dz = h-height*.51
        radius = op("SQRT", u*u+dz*dz)
        spokes = abs(op("SINE", op("ARCTAN2",dz,u)*7))
        rose = pane(radius,.365)*ease(spokes-.12)*(1-.91*pane(radius-.21,.012))
        tracery = (.15+.85*pane(radius,.125)) + .7*pane(spokes-.68,.22)
        below = end*ease(.38-vertical)
        windows = windows*side + end*rose*tracery + below*pane(u,.09)*.45
        accent = accent + end*rose*(1-.65*tracery) + side*opening_mask*panes*pane(height_in_pane-.72,.13)
        wall_tone = wall_tone*(1-.68*end*pane(radius,.41))
        vault = pane(rib-ax*.48,.032)
        roof_tone = roof_tone*(1-.79*vault)
        roof_light = roof_light*.55*(1-vault)
        floor_tone = floor_tone*(1-.73*pane(u,.245))
        floor_glow = floor_glow*.6
    elif profile == 2:
        # Layered gallery rail and hanging ceiling panels.
        rail = pane(vertical-.44,.025)
        windows = windows*(1-.96*rail)*(1-.74*pane(cell(height_in_pane*3),.046))
        accent = .54*pane(vertical-.475,.009) + .18*accent
        wall_tone = wall_tone + .34*rail
        roof_light = roof_light*(1-.7*pane(cell(v*bays*3),.033))
        floor_glow = floor_glow + .042*skylight*pane(light_lane,strip)
    else:
        # Full-width arched door, long ceiling strips and inset runway lights.
        door = pane(u, .79)*ease(.79-.54*u*u-vertical)
        bars = 1-.9*pane(cell(u*3.75),.035)
        windows = windows*side + end*door*bars*(.4+.6*vertical)
        accent = side*pane(vertical-.24,.017) + end*pane(ax-.84,.018)*ease(.55-vertical)
        roof_light = pane(light_lane, strip)*(.22+.78*roof_grid)
        floor_tone = floor_tone+.5*pane(ax-.39,.018)
        floor_glow = floor_glow+.22*pane(ax-.48,.015)*pane(rib,.29)

    solid = walls*wall_tone + floor*floor_tone + top*roof_tone
    sky = walls*windows + top*roof_light*high(skylight,0) + floor*floor_glow
    trim = walls*accent + top*.09*pane(rib-.459,.009)
    return [mask.v for mask in (solid, sky, trim)]


def room_kernel(profile):
    name = "OSL World · " + PROFILES[profile] + " v1"
    cached = next((g for g in bpy.data.node_groups
                   if not g.library and g.get('osl_world_kernel') == name), None)
    if cached:
        return cached
    t = bpy.data.node_groups.new(name, 'ShaderNodeTree')
    t.interface.new_socket(name='Direction', in_out='INPUT', socket_type='NodeSocketVector').hide_value = True
    for key in COLORS:
        t.interface.new_socket(name=key, in_out='INPUT', socket_type='NodeSocketColor')
    for key in CONTROLS:
        socket = t.interface.new_socket(name=key, in_out='INPUT', socket_type='NodeSocketFloat')
        socket.min_value = {"Depth":.5, "Height":.3, "Width":.01, "Opening":.01}.get(key,0)
        socket.max_value = 12
    t.interface.new_socket(name='Room', in_out='OUTPUT', socket_type='NodeSocketColor')
    def add(kind, x, y):
        n = t.nodes.new(kind)
        n.location = (x, y)
        return n
    g = add('NodeGroupInput', -440, 0).outputs
    xyz = add('ShaderNodeSeparateXYZ', -230, 0)
    t.links.new(g["Direction"], xyz.inputs[0])
    rows = {}
    def make(kind, *args):
        col = 1 + max((v[1] for v in args if isinstance(v, tuple)), default=0)
        n = add('ShaderNodeMath', col*170, rows.get(col,0))
        n.operation = kind
        n.hide = True
        rows[col] = n.location.y-72
        for i,arg in enumerate(args):
            if isinstance(arg, tuple):
                t.links.new(arg[0], n.inputs[i])
            else:
                n.inputs[i].default_value = arg
        return n.outputs[0], col
    masks = _field(profile, make, [(s,0) for s in xyz.outputs] + [(g[k],0) for k in CONTROLS])
    col = max(layer for _,layer in masks)*170+190
    total = None
    for i,(key,(mask,_)) in enumerate(zip(COLORS, masks)):
        n = add("ShaderNodeVectorMath",col,-250*i)
        n.operation = 'SCALE'
        t.links.new(g[key],n.inputs[0])
        t.links.new(mask,n.inputs["Scale"])
        if total is None:
            total = n.outputs[0]
        else:
            plus = add("ShaderNodeVectorMath", col+i*200, -160*i)
            plus.operation='ADD'
            t.links.new(total,plus.inputs[0])
            t.links.new(n.outputs[0],plus.inputs[1])
            total = plus.outputs[0]
    t.links.new(total,add("NodeGroupOutput",col+620,-290).inputs[0])
    t["osl_world_kernel"] = name
    return t


@lru_cache(maxsize=1)
def room_source():
    # Serialize the field once to an embedded OSL text, using uniform branches.
    ops = dict(ADD="{0}+{1}", SUBTRACT="{0}-{1}", MULTIPLY="{0}*{1}", DIVIDE="{0}/{1}",
               ABSOLUTE="abs({0})", LESS_THAN="float({0}<{1})", GREATER_THAN="float({0}>{1})",
               MINIMUM="min({0},{1})", MAXIMUM="max({0},{1})", SINE="sin({0})",
               FRACT="{0}-floor({0})", SQRT="sqrt({0})", ARCTAN2="atan2({0},{1})")
    head = ["vector Direction=vector(0,1,0)", "int Profile=0"]
    head += ["color "+key+"=1" for key in COLORS]
    head += ["float "+key+"=1" for key in CONTROLS]
    head += ["output color Room=0"]
    lines = ["// SPDX-License-Identifier: GPL-3.0-or-later", "shader osl_world_interior("+", ".join(head)+") {"]
    def make(kind, *args):
        var = "v"+str(len(lines))
        terms = [a if isinstance(a,str) else "("+repr(float(a))+")" for a in args]
        lines.append("    float "+var+" = "+ops[kind].format(*terms)+";")
        return var
    for profile in range(len(PROFILES)):
        lines.append("  if (Profile == "+str(profile)+") {")
        a,b,c = _field(profile,make,["Direction[0]","Direction[1]","Direction[2]",*CONTROLS])
        lines.append(f"    Room = Wall*{a} + Window*{b} + Accent*{c};")
        lines.append("  }")
    return "\n".join(lines+["}",""])
