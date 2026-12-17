# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""Scene-linear MixRGB operations for the live World swatches."""

import numpy as np


def _hsv_target(a, b, mode):
    # Hue is encoded by each channel's position between min and max. Scaling
    # that interval directly avoids quantizing HDR colors through an HSV wheel.
    va = a.max(axis=-1, keepdims=True)
    vb = b.max(axis=-1, keepdims=True)
    if mode == 'VALUE':
        # Black has zero saturation, so it gains value as neutral gray.
        unit = np.divide(a, va, out=np.ones_like(a), where=va != 0)
        return unit * vb

    low_b = b.min(axis=-1, keepdims=True)
    cb = vb - low_b
    if mode == 'COLOR':
        ratio = np.divide(va, vb, out=np.zeros_like(va), where=vb != 0)
        return np.where(cb == 0, a, b * ratio)

    low_a = a.min(axis=-1, keepdims=True)
    ca = va - low_a
    if mode == 'HUE':
        scale = np.divide(ca, cb, out=np.zeros_like(ca), where=cb != 0)
        return np.where(cb == 0, a, low_a + (b - low_b) * scale)

    # Saturation leaves gray inputs unchanged, even for a colorful second layer.
    sat_b = np.divide(cb, vb, out=np.zeros_like(cb), where=vb != 0)
    scale = np.divide(va * sat_b, ca, out=np.zeros_like(ca), where=ca != 0)
    return va - (va - a) * scale


def mix(a, b, mode, amount):
    """Blend matching (..., 3) float32 arrays without modifying either input."""
    t = max(0.0, min(1.0, float(amount)))
    keep = 1.0 - t
    if mode == 'MIX':
        return keep * a + t * b
    if mode == 'MULTIPLY':
        return a * (keep + t * b)
    if mode == 'ADD':
        return a + t * b
    if mode == 'SCREEN':
        return 1 - (1 - a) * (1 - t * b)
    if mode == 'OVERLAY':
        return np.where(a < .5, a * (keep + 2 * t * b),
                        1 - (1 - a) * (keep + 2 * t * (1 - b)))
    if mode == 'SUBTRACT':
        return a - t * b
    if mode == 'DIVIDE':
        quotient = np.divide(a, b, out=a.copy(), where=b != 0)
        return keep * a + t * quotient
    if mode == 'DIFFERENCE':
        return keep * a + t * np.abs(a - b)
    if mode == 'EXCLUSION':
        return np.maximum(0, a + t * b * (1 - 2 * a))
    if mode == 'DARKEN':
        return keep * a + t * np.minimum(a, b)
    if mode == 'LIGHTEN':
        return keep * a + t * np.maximum(a, b)
    if mode == 'DODGE':
        den = 1 - t * b
        result = np.divide(a, den, out=np.ones_like(a), where=den > 0)
        return np.where(a == 0, 0, np.minimum(1, result))
    if mode == 'BURN':
        den = keep + t * b
        loss = np.divide(1 - a, den, out=np.ones_like(a), where=den > 0)
        return np.clip(1 - loss, 0, 1)
    if mode == 'SOFT_LIGHT':
        return a + t * a * (1 - a) * (2 * b - 1)
    if mode == 'LINEAR_LIGHT':
        return a + t * (2 * b - 1)
    if mode in {'HUE', 'SATURATION', 'VALUE', 'COLOR'}:
        return keep * a + t * _hsv_target(a, b, mode)
    return keep * a + t * b
