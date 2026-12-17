# SPDX-FileCopyrightText: 2026 Chromaspring
# SPDX-License-Identifier: GPL-3.0-or-later
from .outdoors import OUTDOORS
from .metal import METAL
from .gradients import GRADIENTS
from .interiors import ROOMS
from .psychedelic import PSYCHEDELIC

# Name, family, sky / horizon / ground (sRGB), horizon slope, lights.
# Lights: bearing, elevation, angular width / height in degrees,
# fraction of soft edge, sRGB tint, scene-linear multiplier.
STUDIO = [
    ("Softbox", "Studio", "555C68", "81818A", "27282E", 1.8, [
        (-42, 36, 65, 54, .24, "FFF8EF", 5.5),
        (65, 16, 23, 76, .15, "DDEBFF", 3.0),
        (142, 48, 82, 19, .20, "FFFFFF", 6.5)]),
    ("High Key", "Studio", "B9BEC9", "EBEDF3", "8D8B89", 1.4, [
        (39, 48, 98, 62, .45, "FFFFFF", 3.4),
        (-76, 20, 38, 85, .35, "FFF8E9", 2.0),
        (-161, 30, 110, 69, .75, "F2F6FF", 2.4)]),
    ("Porcelain", "Studio", "70706C", "C4B5A4", "55493F", 2.6, [
        (67, 37, 57, 83, .72, "FFF1DC", 5.8),
        (-105, 62, 108, 45, .65, "FFFDFA", 3.5),
        (-32, 9, 13, 45, .24, "FFEED7", 1.3)]),
    ("Rim Light", "Studio", "202329", "363B42", "09090B", 3.5, [
        (-126, 18, 14, 104, .14, "D3E9FF", 16),
        (123, 18, 12, 96, .16, "FBFBFF", 11),
        (0, 54, 65, 21, .95, "D6DEEF", 1.9)]),
    ("North Window", "Studio", "656E82", "96A5B3", "37312E", 2.4, [
        (-72, 26, 26, 70, .12, "E3F1FF", 7.5),
        (-43, 26, 26, 70, .12, "E3F1FF", 7.5),
        (138, 15, 58, 27, .94, "FFD4A8", 2.1)]),
    ("Black Lacquer", "Studio", "171A20", "16171A", "060608", 1.6, [
        (0, 79, 106, 28, .32, "FFFFFF", 5.0),
        (-65, 8, 5, 93, .18, "FAF5F0", 15),
        (49, 16, 9, 77, .24, "FFFFFF", 4),
        (158, 10, 76, 7, .96, "F5EAE1", 3.2)]),
]
COLOR = [
    ("Split Tone", "Color", "191D38", "44516A", "130E19", 2.5, [
        (-48, 30, 62, 76, .46, "61DEFF", 6.3),
        (96, 15, 30, 95, .25, "FF5341", 12),
        (-145, 42, 82, 14, .38, "FFE1CD", 5)]),
    ("Ultraviolet", "Color", "211748", "59438C", "140823", 3.8, [
        (-78, 4, 18, 92, .1, "6437FF", 13),
        (35, 47, 76, 45, .48, "FFA8FC", 4.8),
        (131, 8, 30, 80, .32, "6344FF", 12),
        (-140, 33, 35, 43, .54, "FF339D", 6)]),
    ("Citrus", "Color", "7B7221", "E69B36", "532211", 1.9, [
        (36, 63, 55, 54, .21, "FFF7BF", 7.2),
        (-82, 14, 20, 76, .18, "FF410A", 10.2),
        (129, 9, 34, 76, .42, "EDFF3D", 6)]),
    ("Lagoon", "Color", "19504F", "46BEAB", "051A2A", 3.8, [
        (-55, 48, 96, 53, .62, "A7FFDF", 4.5),
        (95, 18, 20, 98, .33, "18C8FF", 6.0),
        (163, 60, 60, 19, .55, "FDF9D9", 7.4)]),
    ("Red Room", "Color", "350C12", "840D06", "180209", 2.8, [
        (55, 25, 67, 73, .53, "FF1009", 8.2),
        (-82, 20, 21, 67, .16, "FFCC9F", 6.2),
        (-142, 19, 36, 72, .24, "FF0038", 8)]),
    ("Candy Glass", "Color", "72739E", "FFC7DA", "483265", 1.8, [
        (56, 15, 24, 79, .14, "70F6FF", 4.4),
        (-43, 41, 79, 48, .56, "FFD8B3", 4.3),
        (152, 57, 63, 29, .64, "FF75F2", 4.8)]),
]
# The index is saved in the World. Always append categories to this list.
GRADIENT_FAMILY = "Smooth Gradients"
PRESETS = STUDIO + COLOR + OUTDOORS + METAL + [
    (name, GRADIENT_FAMILY, top, mid, base, contrast, [])
    for name, top, mid, base, contrast, tilt, gain in GRADIENTS
]
GRADIENT_SETTINGS = {name: (tilt, gain) for name, *_, tilt, gain in GRADIENTS}

PSY_FAMILY = "Psychedelic"
PSY_SETTINGS = {entry[0]: entry[1:] for entry in PSYCHEDELIC}
PRESETS += [(name, PSY_FAMILY, colors[0], colors[1], colors[2], 1, [])
            for name, *_, colors in PSYCHEDELIC]

ROOM_FAMILY = "Large Rooms"
ROOM_SETTINGS = {entry[0]: entry[1:] for entry in ROOMS}
PRESETS += [(name, ROOM_FAMILY, wall, window, accent, 1, [])
            for name, profile, wall, window, power, accent, *_ in ROOMS]
