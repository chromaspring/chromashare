# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""Small, scene-independent direction samples shared by the picker and viewport."""
import math
from functools import lru_cache
from typing import NamedTuple

import numpy as np

from . import engine, remap
from .presets import GRADIENT_FAMILY, PRESETS, PSY_FAMILY, PSY_SETTINGS, ROOM_FAMILY
from .preview_fields import sample
from .preview_mix import mix

SIZE = 128
LUMA = np.array((.2126, .7152, .0722), np.float32)


class Layer(NamedTuple):
    index: int
    angle: float
    params: dict

    @property
    def family(self):
        return PRESETS[self.index][1]

    def evaluate(self, xyz):
        x, y, z = xyz
        a, b = math.cos(self.angle), math.sin(self.angle)
        return sample(self.index, self.params, a*x+b*y, a*y-b*x, z)


class State(NamedTuple):
    base: Layer
    power: float
    second: Layer = None
    mode: str = 'MIX'
    amount: float = 0
    legacy: tuple = None


def read(world):
    """Use immutable socket values so equality detects edits without an RNA callback."""
    nodes = world.node_tree.nodes
    angle = nodes[engine.ROTATE].inputs["Angle"].default_value
    power = nodes[engine.STRENGTH].inputs["Strength"].default_value

    def layer(index, turn, suffix=""):
        params = engine.PARAMS[index].copy()
        key = {GRADIENT_FAMILY: engine.GRADIENT, ROOM_FAMILY: engine.ROOM,
               PSY_FAMILY: engine.PATTERN}.get(PRESETS[index][1])
        if key:
            inputs = nodes[key + suffix].inputs
            for name in params:
                socket = inputs.get(name)
                if socket:
                    value = socket.default_value
                    params[name] = value if socket.type == 'VALUE' else tuple(value)
        return Layer(index, turn, params)

    base = layer(world[engine.ACTIVE], angle)
    if engine.blend_enabled(world):
        blend = nodes[engine.BLEND]
        turn = angle + nodes[engine.BLEND_ROTATE].inputs["Angle"].default_value
        other = layer(world[engine.BLEND_INDEX], turn, " B")
        return State(base, power, other, blend.blend_type, blend.inputs[0].default_value)
    if remap.remap_enabled(world):
        ramp = nodes[remap.RAMP].color_ramp
        stops = tuple((s.position, tuple(s.color)) for s in ramp.elements)
        return State(base, power, legacy=(nodes[remap.AMOUNT].inputs[0].default_value,
                     nodes[remap.MIDPOINT].inputs[0].default_value, ramp.color_mode,
                     ramp.interpolation, ramp.hue_interpolation, stops))
    return State(base, power)


def evaluate(world, state, field):
    values = field(state.base)
    if state.second:
        return mix(values, field(state.second), state.mode, state.amount)
    if state.legacy:
        amount, mid = state.legacy[:2]
        ramp = world.node_tree.nodes[remap.RAMP].color_ramp
        lut = np.array([ramp.evaluate(i/255)[:3] for i in range(256)], np.float32)
        y = values @ LUMA
        index = np.rint(255*y/(y + max(.001, mid))).astype(np.int32)
        return mix(values, lut[index]*np.maximum(1, y)[..., None], 'MIX', amount)
    return values


@lru_cache(maxsize=1)
def _sphere():
    # A uniform grid in height and azimuth gives equal solid-angle samples.
    az = np.linspace(-math.pi, math.pi, 96, endpoint=False, dtype=np.float32)
    a, z = np.meshgrid(az, np.linspace(-.98, .98, 48, dtype=np.float32))
    r = np.sqrt(1 - z*z)
    return r*np.sin(a), r*np.cos(a), z


def _colors(layer):
    p = layer.params
    if layer.family == GRADIENT_FAMILY:
        low, mid, high = np.array([p[k][:3] for k in ("Base", "Middle", "Top")], np.float32)
        return np.array([low, (low+mid)/2, mid, (mid+high)/2, high])
    if layer.family == PSY_FAMILY:
        *_, gain, stops = PSY_SETTINGS[PRESETS[layer.index][0]]
        return np.array([engine.rgb(s, gain)[:3] for s in stops], np.float32)
    # Capture dark materials as well as windows, strips and small sun discs.
    field = layer.evaluate(_sphere()).reshape(-1, 3)
    ordered = field[np.argsort(field @ LUMA)]
    return np.array([band.mean(axis=0) for band in np.split(ordered,
                     [int(len(field)*q) for q in (.18, .52, .86, .985)])])


def palette(world, state):
    stops = np.maximum(0, evaluate(world, state, _colors))
    # Compress each stop's peak uniformly, preserving the hue of very bright lights.
    return stops / (1 + stops.max(axis=1, keepdims=True))


@lru_cache(maxsize=10)
def _projection(kind, lens, pitch):
    t = (np.arange(SIZE, dtype=np.float32) + .5) * (2/SIZE) - 1
    u, v = np.meshgrid(t, t)
    mask = None
    if kind == 'mirror':
        # Orthographic reflection of the view ray in a polished sphere.
        sx, sz = u / .905, (v - .045) / .905
        r2 = sx*sx + sz*sz
        depth = np.sqrt(np.maximum(0, 1-r2))
        x, y, z = 2*sx*depth, 1-2*depth*depth, 2*sz*depth
        edge = np.clip((1-r2)*(SIZE*.25) + .5, 0, 1)
        shadow = np.exp(-5*u*u - 85*(v+.85)**2)
        mask = edge[..., None], ((.15 - .065*v) * (1-.92*shadow))[..., None]
    else:
        x, z = u*(18/lens), v*(18/lens)
        y = 1/np.sqrt(1+x*x+z*z)
        x, z = x*y, z*y
    a, b = math.cos(pitch), math.sin(pitch)
    return (x, y*a-z*b, z*a+y*b), mask


def pixels(world, state):
    """Return packed display RGBA with Blender's bottom row first."""
    layer = state.base
    if layer.family == ROOM_FAMILY:
        xyz, mask = _projection('room', 15, .217 if layer.index in (51, 52, 53) else .1)
    elif layer.family == PSY_FAMILY:
        lens = (30, 32, 29, 32, 32, 33)[PSY_SETTINGS[PRESETS[layer.index][0]][0]]
        xyz, mask = _projection('pattern', lens, 0)
    else:
        xyz, mask = _projection('mirror', 0, -.18)
    color = np.maximum(evaluate(world, state, lambda layer: layer.evaluate(xyz)), 0)
    if mask:
        edge, floor = mask
        ambient = np.minimum(color, 1).mean(axis=(0, 1))
        color = color*edge + floor*(.22 + ambient)*(1-edge)
    color *= state.power
    # A fixed shoulder makes exposure edits visible without clipping HDR emitters.
    color /= 1 + color
    rgba = np.full((*color.shape[:2], 4), 255, dtype=np.uint8)
    rgba[..., :3] = np.rint(np.power(color, 1/2.2) * 255)
    return rgba
