# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""Vectorized scene-linear environment sampling for the sidebar preview."""

import math
from functools import lru_cache

import numpy as np

from .engine import rgb
from .presets import GRADIENT_FAMILY, PRESETS, PSY_FAMILY, PSY_SETTINGS, ROOM_FAMILY, ROOM_SETTINGS
from .rooms import COLORS, CONTROLS, _field


def _smooth(t):
    return t * t * (3 - 2 * t)


def _gradient(h, top, middle, base, ramp=1):
    # Both halves interpolate outwards from the middle. h is a fresh array.
    np.clip(h, -1, 1, out=h)
    pos = np.maximum(h, 0)
    neg = np.maximum(-h, 0)
    if ramp > 2.5:
        pos, neg = pos > .5, neg > .5
    elif ramp > 1.5:
        def smoother(t):
            return t*t*t * (t*(t*6 - 15) + 10)
        pos, neg = smoother(pos), smoother(neg)
    elif ramp <= .5:
        pos, neg = _smooth(pos), _smooth(neg)
    out = np.empty(h.shape + (3,), np.float32)
    for channel in range(3):
        m = middle[channel]
        out[..., channel] = m + (top[channel] - m)*pos + (base[channel] - m)*neg
    return out


def _lights(p, x, y, z, backdrop):
    out = _gradient(z*p["Slope"], p["Sky"], p["Horizon"], p["Ground"])
    if backdrop:
        return out

    def dot(axis):
        return x*axis[0] + y*axis[1] + z*axis[2]

    rounding = p["Roundness"]
    for i in range(1, 5):
        tint = p[f"Tint{i}"]
        if not (tint[0] or tint[1] or tint[2]):
            continue
        u = dot(p[f"AxisU{i}"])
        v = dot(p[f"AxisV{i}"])
        if rounding == 1:
            radius = np.sqrt(u*u + v*v)
        else:
            radius = np.maximum(np.abs(u), np.abs(v))
            if rounding:
                radius += rounding * (np.sqrt(u*u + v*v) - radius)
        edge = dot(p[f"Forward{i}"])
        edge -= radius
        edge /= max(1e-8, p[f"Edge{i}"])
        np.clip(edge, 0, 1, out=edge)
        weight = _smooth(edge)
        for channel in range(3):
            out[..., channel] += tint[channel]*weight
    return out


@lru_cache(maxsize=24)
def _palette(name):
    _, _, _, _, _, gain, stops = PSY_SETTINGS[name]
    return np.asarray([rgb(s, gain)[:3] for s in (*stops, stops[0])], np.float32)


def _pattern(name, p, x, y, z):
    # Match the six phase fields and evenly spaced EASE color stops in patterns.osl.
    mode = PSY_SETTINGS[name][0]
    n = max(1, math.floor(p["Repeats"] + .5))
    twist, warp = p["Twist"], p["Warp"]
    sin, cos = np.sin, np.cos
    if mode in (0, 2, 4, 5):
        a = np.arctan2(z, x)
        r = np.arccos(np.clip(y, -1, 1))
    if mode == 0:
        f = n*a/math.tau + twist*r + .28*warp*sin(3*a - 7*r)
    elif mode == 1:
        f = n*.76*z + .63*warp*sin(2*x*n + twist*sin(4*z + 2*y)) + .23*cos(5*y + 5*x)
    elif mode == 2:
        f = 2.1*r + .62*warp*cos(n*a + twist*sin(4*r)) + .16*cos(12*r - n*a)
    elif mode == 3:
        f = .45*sin(2*n*x + twist*sin(5*z)) + .38*cos(2*n*z + 2*warp*sin(6*y + 3*x))
        f += .32*warp*sin(3*n*(x+y) - 2*sin(5*z))
    elif mode == 4:
        fold = np.abs(sin(.5*n*a))
        f = np.abs(2.6*r - fold*(.5+warp)) + .18*cos(13*r + 4*fold*twist)
    else:
        f = .64*n*r + .38*warp*sin(5*a + 3*r) + .18*cos(7*r + twist*sin(3*a))
    f += p["Phase"]
    f -= np.floor(f)
    f *= 5
    # Small negative phases can round up to exactly 1 after taking fract.
    i = np.minimum(f.astype(np.intp), 4)
    f -= i
    colors = _palette(name)
    left = colors[i]
    right = colors[i+1]
    right -= left
    right *= _smooth(f)[..., None]
    left += right
    return left


# Reuse the exact field definition that generates both the nodes and OSL.
_ROOM_OPS = {
    'ADD': np.add, 'SUBTRACT': np.subtract, 'MULTIPLY': np.multiply,
    'ABSOLUTE': np.abs, 'MINIMUM': np.minimum, 'MAXIMUM': np.maximum,
    'SQRT': np.sqrt, 'SINE': np.sin, 'ARCTAN2': np.arctan2,
}


def _room_op(operation, a, *args):
    if operation == 'FRACT':
        return a - np.floor(a)
    if operation == 'LESS_THAN':
        return np.less(a, args[0]).astype(np.float32)
    if operation == 'GREATER_THAN':
        return np.greater(a, args[0]).astype(np.float32)
    if operation == 'DIVIDE':
        # Match the node's safe divide, including masked zero directions.
        b = args[0]
        if np.ndim(b):
            return np.divide(a, b, out=np.zeros_like(a), where=b != 0)
        return a/b if b != 0 else np.zeros_like(a)
    return _ROOM_OPS[operation](a, *args)


def _room(name, p, x, y, z):
    controls = [np.float32(p[k]) for k in CONTROLS]
    wall, window, accent = _field(ROOM_SETTINGS[name][0], _room_op, [x, y, z, *controls])
    colors = [p[k] for k in COLORS]
    out = np.empty(x.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = wall*colors[0][c] + window*colors[1][c] + accent*colors[2][c]
    return out


def sample(index, values, x, y, z, *, backdrop=False):
    """Sample rotated unit directions. Return unclamped float32 RGB, before Strength."""
    name, family = PRESETS[index][:2]
    if family == ROOM_FAMILY:
        return _room(name, values, x, y, z)
    if family == PSY_FAMILY:
        return _pattern(name, values, x, y, z)
    if family == GRADIENT_FAMILY:
        a = math.radians(values["Tilt"])
        shape = values.get("Shape", 0)
        if shape > 1.5:
            h = np.arctan2(y, x*math.cos(a) - z*math.sin(a)) / math.pi
        else:
            h = x*math.sin(a) + z*math.cos(a)
            if shape > .5:
                h = np.arcsin(np.clip(h, -1, 1)) * (2 / math.pi)
        cycles = values.get("Cycles", 1)
        if cycles != 1:
            h = 1 - np.abs(np.remainder((h + 1) * cycles, 4) - 2)
        h *= max(.01, values["Contrast"])
        return _gradient(h, values["Top"], values["Middle"], values["Base"], values.get("RampType", 0))
    return _lights(values, x, y, z, backdrop)
