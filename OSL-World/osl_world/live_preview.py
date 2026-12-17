# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
"""Refresh only the selected thumbnails, outside panel drawing and render jobs."""
import traceback

import bpy
import bpy.utils.previews

from . import engine, swatches, viewport

_previews = None
_cache = {}


def items_for(world, static, index, secondary):
    key = (world.session_uid, secondary)
    cached = _cache.get(key)
    if cached is None or cached[0].base.index != index:
        return static
    icon_id = _previews[str(key)].icon_id
    # All strings are owned by the registered, long-lived enum item lists.
    return [(code, name, desc, icon_id if i == index else icon, i)
            for code, name, desc, icon, i in static]


def _write_icon(key, pixels):
    preview = _previews.get(key) or _previews.new(key)
    size = swatches.SIZE
    preview.image_size = size, size
    preview.image_pixels = pixels.view('int32').ravel().tolist()
    preview.icon_size = 32, 32
    small = pixels.reshape(32, size//32, 32, size//32, 4).mean(axis=(1, 3)).astype('uint8')
    preview.icon_pixels = small.view('int32').ravel().tolist()


def refresh(w):
    state = swatches.read(w)
    ramp = w.node_tree.nodes[viewport.RAMP].color_ramp if viewport.enabled(w) and w.is_editable else None
    if ramp:
        viewport.activate(w)
    changed = False
    for secondary in (False, True):
        if secondary and not state.second:
            break
        key = (w.session_uid, secondary)
        current = swatches.State(state.second, state.power) if secondary else state
        token = (current, ramp.interpolation if ramp and not secondary else None)
        if token == _cache.get(key):
            continue
        if ramp and not secondary:
            viewport.update(w, state)
        _write_icon(str(key), swatches.pixels(w, current))
        _cache[key] = token
        changed = True
    return changed


def _tick():
    try:
        if viewport.paused():
            return .2
        active = set()
        changed = set()
        windows = bpy.context.window_manager.windows
        for window in windows:
            w = window.scene.world
            if not w or not w.get(engine.IDENT) or not w.node_tree or w.session_uid in active:
                continue
            active.add(w.session_uid)
            try:
                if refresh(w):
                    changed.add(w.session_uid)
            except (KeyError, IndexError, ReferenceError):
                # A user may be rebuilding the World nodes manually.
                continue
        for key in list(_cache):
            if key[0] not in active:
                del _cache[key]
                del _previews[str(key)]
        if changed:
            for window in windows:
                if window.scene.world and window.scene.world.session_uid in changed:
                    for area in window.screen.areas:
                        if area.type == 'VIEW_3D':
                            for region in area.regions:
                                if region.type == 'UI':
                                    region.tag_redraw()
        return .045 if active else .35
    except Exception:
        traceback.print_exc()
        return 1.0


def register():
    global _previews
    _previews = bpy.utils.previews.new()
    viewport.register()
    if not bpy.app.background:
        bpy.app.timers.register(_tick, first_interval=.1, persistent=True)


def unregister():
    global _previews
    if bpy.app.timers.is_registered(_tick):
        bpy.app.timers.unregister(_tick)
    viewport.unregister()
    _cache.clear()
    bpy.utils.previews.remove(_previews)
    _previews = None
