#!/usr/bin/env python3
# Typing Fun - a first typing game for young children
# Copyright (C) 2026 stevejun1986
# SPDX-License-Identifier: GPL-3.0-or-later
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""Typing Fun - a first typing game for a young child.

Needs only Python 3.6+ and Tk (Debian/Ubuntu/Mint: sudo apt install python3-tk).
Optional: espeak-ng (speaks letters and words aloud), alsa-utils (sounds).

  python3 typing_fun.py             play, full screen
  python3 typing_fun.py --install   add it to the applications menu
  python3 typing_fun.py --window    play in a window
  python3 typing_fun.py --quiet     no sound or speech
  python3 typing_fun.py --reset     start over: clears ALL players (keeps a .bak copy)

Esc = back to menu.   Ctrl+Q = quit (so key mashing won't close it).
"""
import datetime
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

try:
    import tkinter as tk
except ImportError:
    sys.exit("Tk is missing. On Debian/Ubuntu/Mint run: sudo apt install python3-tk")

VERSION = 2
SAVE = os.path.expanduser("~/.local/share/typing_fun.json")
ROWS = [("QWERTYUIOP", 0), ("ASDFGHJKL", 0.3), ("ZXCVBNM", 0.8)]
# New letters met at each level: home row, then top row, then bottom row.
LEVELS = ["FJ", "DK", "SL", "A", "GH", "RU", "EI", "WO", "QP", "TY",
          "VM", "CB", "XN", "Z"]
STARS_PER_LEVEL = 10
# Every word needs a picture of the same name in PICTURES.
WORD_LEVELS = [
    ["CAT", "DOG", "PIG", "COW", "BEE", "FOX", "OWL", "HEN"],
    ["SUN", "HAT", "BUS", "EGG", "CUP", "CAR"],
    ["FISH", "DUCK", "FROG", "BEAR", "LION", "CRAB"],
    ["BALL", "STAR", "MOON", "TREE", "BOAT", "KITE"],
    ["MOUSE", "SNAKE", "PANDA", "WHALE", "BUNNY", "TIGER"],
    ["TURTLE", "MONKEY", "SPIDER", "PENGUIN", "LADYBUG"],
]
# Sentences come after the words; the second item is the picture to show.
SENTENCES = [("THE CAT SAT", "CAT"), ("A BIG DOG", "DOG"), ("THE PIG IS PINK", "PIG"),
             ("I SEE A BEE", "BEE"), ("THE FOX RAN", "FOX"), ("A FROG CAN HOP", "FROG"),
             ("THE FISH SWIMS", "FISH"), ("THE COW SAYS MOO", "COW"),
             ("A DUCK CAN SWIM", "DUCK"), ("I LIKE BUNNIES", "BUNNY")]
PICTURE_FOR = dict(SENTENCES)
WORD_LEVELS.append([text for text, _ in SENTENCES])
WORD_LEVELS.append([w for ws in WORD_LEVELS for w in ws])       # last level: a mix
MAX_PLAYERS = 6
RECENT = 10             # the progress page looks at the last 10 tries of each letter
HINT_MS = 4000          # wait this long before lighting up the answer
# Colour = which finger. Same finger, same colour.
FINGERS = {"QAZ": "#ff9aa2", "WSX": "#ffc27a", "EDC": "#fff07a",
           "RFVTGB": "#9be89b", "YHNUJM": "#8fd3ff", "IK": "#b5a8ff",
           "OL": "#f5a8f0", "P": "#d9b99b"}
KEYCOLOR = {k: c for ks, c in FINGERS.items() for k in ks}
BG, INK, GOLD = "#fdf6e3", "#30415d", "#ffb800"
BRIGHT = ["#e6394a", "#f3722c", "#2a9d5c", "#277da1", "#7b4bc9", "#d6338a"]


# ---------- pictures: drawn in a box running from -1 to 1 ----------
def star_points(x, y, r):
    pts = []
    for i in range(10):
        a = math.pi * i / 5 - math.pi / 2
        q = r if i % 2 == 0 else r * 0.45
        pts += [x + q * math.cos(a), y + q * math.sin(a)]
    return pts


PICTURES = {
    "SUN": [("line", [math.cos(a) * .6, math.sin(a) * .6, math.cos(a), math.sin(a)], "#ff9800")
            for a in [math.pi * i / 6 for i in range(12)]]
           + [("oval", [-.55, -.55, .55, .55], "#ffd23f")],
    "CAT": [("polygon", [-.7, -.2, -.65, -.95, -.15, -.55], "#f4a259"),
            ("polygon", [.7, -.2, .65, -.95, .15, -.55], "#f4a259"),
            ("oval", [-.75, -.65, .75, .8], "#f4a259"),
            ("oval", [-.4, -.2, -.2, .08], INK), ("oval", [.2, -.2, .4, .08], INK),
            ("polygon", [-.1, .2, .1, .2, 0, .33], "#e6394a"),
            ("line", [-.95, .2, -.3, .28], INK), ("line", [-.95, .48, -.3, .38], INK),
            ("line", [.95, .2, .3, .28], INK), ("line", [.95, .48, .3, .38], INK)],
    "HAT": [("rectangle", [-.5, -.8, .5, .45], INK), ("rectangle", [-.5, .1, .5, .35], "#e6394a"),
            ("oval", [-.95, .35, .95, .65], INK)],
    "BUS": [("rectangle", [-.95, -.55, .95, .45], "#ffb800")]
           + [("rectangle", [x, -.35, x + .35, .02], "#bfe6ff") for x in (-.8, -.36, .08, .52)]
           + [("oval", [x, .25, x + .45, .7], INK) for x in (-.7, .25)],
    "EGG": [("polygon", [.6 * math.cos(a) * (1 + .18 * math.sin(a)) if j else .85 * math.sin(a)
                         for a in [math.pi * i / 20 for i in range(40)] for j in (1, 0)], "#ffe3c2")],
    "CUP": [("oval", [.3, -.3, .95, .35], "#277da1"), ("oval", [.45, -.15, .8, .2], BG),
            ("polygon", [-.7, -.6, .6, -.6, .45, .7, -.55, .7], "#277da1")],
    "CAR": [("polygon", [-.55, -.05, -.3, -.5, .3, -.5, .6, -.05], "#bfe6ff"),
            ("rectangle", [-.95, -.05, .95, .4], "#e6394a"),
            ("oval", [-.7, .15, -.25, .6], INK), ("oval", [.25, .15, .7, .6], INK)],
    "BALL": [("oval", [-.8, -.8, .8, .8], "#e6394a"), ("oval", [-.35, -.8, .35, .8], "#ffffff"),
             ("oval", [-.12, -.8, .12, .8], "#277da1")],
    "STAR": [("polygon", star_points(0, 0, 1), GOLD)],
    "MOON": [("oval", [-.8, -.8, .8, .8], "#ffd23f"), ("oval", [-.3, -.95, 1.2, .55], BG)],
    "TREE": [("rectangle", [-.15, .2, .15, .95], "#8d5a34"), ("oval", [-.7, -.3, .1, .4], "#2a9d5c"),
             ("oval", [-.1, -.3, .7, .4], "#2a9d5c"), ("oval", [-.45, -.9, .45, .1], "#2a9d5c")],
    "FISH": [("polygon", [.4, 0, .95, -.5, .95, .5], "#f3722c"),
             ("oval", [-.9, -.5, .6, .5], "#f3722c"), ("oval", [-.62, -.2, -.42, 0], INK)],
}


def dot(x, y, rx, ry, color):
    return ("oval", [x - rx, y - ry, x + rx, y + ry], color)


def box(a, b, c, d, color):
    return ("rectangle", [a, b, c, d], color)


def eyes(x, y, r=.09, color=INK):
    return [dot(-x, y, r, r * 1.2, color), dot(x, y, r, r * 1.2, color)]


def ears(x, y, r, color, inner):
    return [dot(sx * x, y, r, r, color) for sx in (-1, 1)] + \
           [dot(sx * x, y, r * .55, r * .55, inner) for sx in (-1, 1)]


WHITE, PINK, BROWN, GREEN = "#ffffff", "#f7a8b8", "#9c6b43", "#5cb85c"
SMILE = [("line", [-.2, .42, -.1, .5, 0, .42, .1, .5, .2, .42], INK)]
PICTURES.update({
    "DOG": [dot(0, 0, .65, .7, "#c98d55"), dot(-.68, -.05, .2, .5, "#7a4b2a"),
            dot(.68, -.05, .2, .5, "#7a4b2a"), dot(0, .3, .36, .3, "#f3dcc0")]
           + eyes(.25, -.15) + [dot(0, .15, .13, .09, INK), dot(0, .5, .1, .15, "#e6394a")],
    "PIG": [("polygon", [-.65, -.85, -.6, -.3, -.2, -.6], "#e87f97"),
            ("polygon", [.65, -.85, .6, -.3, .2, -.6], "#e87f97"),
            dot(0, 0, .75, .7, PINK)] + eyes(.32, -.15)
           + [dot(0, .22, .3, .2, "#e87f97")] + eyes(.1, .22, .06, "#a8435c"),
    "COW": [("polygon", [-.5, -.5, -.55, -.95, -.25, -.65], "#d9c9a3"),
            ("polygon", [.5, -.5, .55, -.95, .25, -.65], "#d9c9a3"),
            dot(-.75, -.35, .25, .14, INK), dot(.75, -.35, .25, .14, INK),
            dot(0, 0, .62, .8, INK), dot(0, 0, .58, .76, WHITE), dot(.3, -.25, .24, .3, INK),
            dot(-.25, -.2, .09, .11, INK), dot(.28, -.2, .1, .12, WHITE), dot(.28, -.2, .06, .08, INK),
            dot(0, .45, .5, .32, PINK)] + eyes(.18, .42, .07, "#a8435c"),
    "BEE": [dot(-.1, -.5, .28, .4, "#cfeaff"), dot(.25, -.5, .28, .4, "#cfeaff"),
            ("polygon", [.7, 0, .98, .12, .7, .25], INK), dot(.05, .1, .75, .45, "#ffd23f"),
            box(-.05, -.32, .12, .53, INK), box(.3, -.28, .47, .48, INK),
            dot(-.45, 0, .08, .1, INK), ("line", [-.5, -.25, -.7, -.6], INK),
            ("line", [-.4, -.27, -.45, -.65], INK)],
    "FOX": [("polygon", [-.75, -.95, -.75, -.1, -.1, -.45], "#e8702a"),
            ("polygon", [.75, -.95, .75, -.1, .1, -.45], "#e8702a"),
            ("polygon", [-.8, -.2, 0, -.6, .8, -.2, 0, .85], "#e8702a"),
            ("polygon", [-.8, -.2, -.15, .2, 0, .85], WHITE),
            ("polygon", [.8, -.2, .15, .2, 0, .85], WHITE)]
           + eyes(.27, -.12) + [dot(0, .75, .12, .1, INK)],
    "OWL": [("polygon", [-.6, -.95, -.6, -.3, -.1, -.6], "#7a4b2a"),
            ("polygon", [.6, -.95, .6, -.3, .1, -.6], "#7a4b2a"),
            dot(0, .1, .65, .8, BROWN), dot(0, .45, .4, .4, "#e2c49c")]
           + eyes(.28, -.2, .27, WHITE) + eyes(.28, -.2, .13)
           + [("polygon", [-.1, .02, .1, .02, 0, .25], "#ffb800")],
    "HEN": [dot(-.42, -.82, .12, .14, "#e6394a"), dot(-.25, -.85, .12, .14, "#e6394a"),
            ("polygon", [.4, .1, .95, -.45, .9, .4], "#b5502c"),
            dot(.12, .3, .7, .48, "#d2713f"), dot(-.35, -.4, .3, .36, "#d2713f"),
            ("polygon", [-.3, -.2, -.6, .3, .3, 0], "#d2713f"),
            ("polygon", [-.62, -.48, -.92, -.35, -.62, -.25], "#ffb800"),
            dot(-.58, -.12, .07, .13, "#e6394a"), dot(-.42, -.45, .06, .07, INK),
            dot(.25, .25, .32, .2, "#b5502c"),
            ("line", [0, .75, 0, .97], "#ffb800"), ("line", [.25, .75, .25, .97], "#ffb800")],
    "DUCK": [("polygon", [.4, .3, .98, -.2, .85, .5], "#ffd23f"), dot(.12, .35, .75, .42, "#ffd23f"),
             dot(-.35, -.35, .36, .38, "#ffd23f"),
             ("polygon", [-.65, -.42, -.98, -.25, -.63, -.15], "#f3722c"),
             dot(-.42, -.45, .06, .08, INK), dot(.25, .32, .34, .2, "#f0b800")],
    "FROG": eyes(.4, -.5, .27, GREEN) + [dot(0, .1, .85, .62, GREEN)]
            + eyes(.4, -.52, .17, WHITE) + eyes(.4, -.52, .09)
            + [("line", [-.45, .25, -.2, .4, .2, .4, .45, .25], INK)],
    "BEAR": ears(.52, -.58, .26, BROWN, "#d9b48c") + [dot(0, 0, .75, .72, BROWN),
             dot(0, .28, .35, .28, "#e2c49c")] + eyes(.28, -.12)
            + [dot(0, .16, .12, .09, INK)] + SMILE,
    "LION": [dot(.68 * math.cos(math.pi * i / 6), .68 * math.sin(math.pi * i / 6), .27, .27, "#b5651d")
             for i in range(12)] + [dot(0, 0, .6, .6, "#f5bd4f")] + eyes(.23, -.12)
            + [("polygon", [-.12, .12, .12, .12, 0, .27], "#7a4b2a")] + SMILE,
    "CRAB": [("line", [sx * .5, y, sx * .95, y + .3], "#c22f3d") for sx in (-1, 1) for y in (.1, .28, .45)]
            + [("line", [sx * .5, 0, sx * .75, -.4], "#c22f3d") for sx in (-1, 1)]
            + [dot(sx * .75, -.55, .22, .25, "#e6394a") for sx in (-1, 1)]
            + [("polygon", [sx * .75, -.5, sx * .62, -.85, sx * .88, -.85], BG) for sx in (-1, 1)]
            + [("line", [sx * .2, -.2, sx * .2, -.45], "#c22f3d") for sx in (-1, 1)]
            + [dot(0, .2, .65, .42, "#e6394a")] + eyes(.2, -.45, .1) + [
             ("line", [-.2, .3, 0, .38, .2, .3], INK)],
    "BOAT": [("line", [0, -.9, 0, .3], BROWN), ("polygon", [.07, -.85, .07, .1, .75, .1], "#e6394a"),
             ("polygon", [-.07, -.6, -.07, .1, -.55, .1], "#ffb800"),
             ("polygon", [-.85, .25, .85, .25, .55, .7, -.55, .7], "#277da1")],
    "KITE": [("line", [0, .4, .2, .6, -.05, .75, .15, .97], INK),
             ("polygon", [0, -.95, .6, -.3, 0, .4, -.6, -.3], "#7b4bc9"),
             ("polygon", [0, -.95, .6, -.3, 0, -.3], "#ffb800"),
             ("polygon", [0, .4, -.6, -.3, 0, -.3], "#2a9d5c")],
    "MOUSE": ears(.58, -.5, .36, "#9aa3b2", PINK) + [dot(0, .15, .6, .6, "#9aa3b2")] + eyes(.23, .02)
             + [("line", [sx * .2, .4, sx * .85, .4 + d], INK) for sx in (-1, 1) for d in (-.1, .1)]
             + [dot(0, .35, .12, .1, "#e6394a")],
    "SNAKE": [dot(-.6 + i * .075, .35 + .28 * math.sin(i * .75), .17, .17,
                  "#2a9d5c" if i % 4 < 2 else "#9be04a") for i in range(20)]
             + [("line", [-.8, -.25, -.98, -.2], "#e6394a"), dot(-.6, .05, .17, .3, "#2a9d5c"),
                dot(-.6, -.27, .27, .2, "#2a9d5c"), dot(-.65, -.33, .06, .07, WHITE),
                dot(-.66, -.33, .03, .04, INK)],
    "PANDA": ears(.55, -.58, .26, INK, INK) + [dot(0, 0, .77, .72, INK), dot(0, 0, .73, .68, WHITE)]
             + eyes(.3, -.1, .19) + eyes(.28, -.12, .07, WHITE)
             + [dot(0, .2, .12, .08, INK)] + SMILE,
    "WHALE": [("line", [-.35, -.3, -.35, -.65, -.6, -.8], "#8fd3ff"),
              ("line", [-.35, -.3, -.35, -.65, -.1, -.8], "#8fd3ff"),
              ("polygon", [.45, .2, .65, -.35, .98, -.5, .85, -.1, .75, .3], "#277da1"),
              ("polygon", [.62, -.2, .4, -.5, .75, -.35], "#277da1"),
              dot(-.1, .2, .8, .5, "#277da1"), dot(-.25, .45, .5, .2, "#bfe6ff"),
              dot(-.55, .08, .07, .08, INK)],
    "BUNNY": [dot(sx * .28, -.55, .17, .43, c) for c in ("#b8a99a",) for sx in (-1, 1)]
             + [dot(sx * .28, -.55, .08, .3, PINK) for sx in (-1, 1)]
             + [dot(0, .3, .62, .58, "#b8a99a")] + eyes(.24, .15)
             + [dot(0, .38, .1, .08, "#e6394a"), box(-.09, .52, -.01, .7, WHITE), box(.01, .52, .09, .7, WHITE)],
    "TIGER": ears(.5, -.55, .25, "#f3862c", WHITE) + [dot(0, 0, .75, .72, "#f3862c"),
              dot(0, .3, .38, .28, WHITE)]
             + [("polygon", [x - .07, -.7 + abs(x) * .2, x + .07, -.7 + abs(x) * .2, x, -.35], INK) for x in (-.22, 0, .22)]
             + [("polygon", [sx * .75, y - .08, sx * .73, y + .08, sx * .42, y], INK) for sx in (-1, 1) for y in (0, .24)]
             + eyes(.27, -.12) + [dot(0, .16, .12, .08, "#e6394a")] + SMILE,
    "TURTLE": [dot(-.45, .5, .16, .25, "#8ccf5f"), dot(.45, .5, .16, .25, "#8ccf5f"),
               ("polygon", [.6, .3, .97, .5, .6, .5], "#8ccf5f"), dot(-.78, .05, .2, .22, "#8ccf5f"),
               ("polygon", [.65 * math.cos(a) + .05 if j == 0 else .4 - .95 * math.sin(a)
                            for a in [math.pi * i / 16 for i in range(17)] for j in (0, 1)], "#2a7d46"),
               dot(.05, -.1, .2, .2, "#5cb85c"), dot(-.35, .12, .13, .13, "#5cb85c"),
               dot(.43, .12, .13, .13, "#5cb85c"), dot(-.84, 0, .05, .06, INK)],
    "MONKEY": ears(.75, -.05, .24, "#8d5a34", "#f0cfa0") + [dot(0, -.05, .68, .75, "#8d5a34"),
               dot(-.2, -.15, .27, .3, "#f0cfa0"), dot(.2, -.15, .27, .3, "#f0cfa0"),
               dot(0, .32, .48, .34, "#f0cfa0")] + eyes(.2, -.12) + eyes(.07, .2, .035)
              + [("line", [-.25, .38, 0, .48, .25, .38], INK)],
    "SPIDER": [("line", [0, -1, 0, -.4], "#8a93a3")]
              + [("line", [sx * .3, .1 + d * .3, sx * .7, -.25 + d, sx * .95, .15 + d], INK)
                 for sx in (-1, 1) for d in (-.2, .08, .36, .64)]
              + [dot(0, .15, .5, .55, "#5b3a8c")] + eyes(.17, .02, .14, WHITE) + eyes(.17, .04, .07)
              + [("line", [-.18, .35, 0, .43, .18, .35], WHITE)],
    "PENGUIN": [dot(-.25, .9, .2, .1, "#ffb800"), dot(.25, .9, .2, .1, "#ffb800"),
                dot(-.6, .2, .14, .42, INK), dot(.6, .2, .14, .42, INK), dot(0, 0, .58, .9, INK),
                dot(0, .25, .4, .6, WHITE), dot(-.17, -.4, .2, .2, WHITE), dot(.17, -.4, .2, .2, WHITE)]
               + eyes(.15, -.4, .07) + [("polygon", [-.12, -.28, .12, -.28, 0, -.08], "#ffb800")],
    "LADYBUG": [("line", [sx * .1, -.6, sx * .35, -.95], INK) for sx in (-1, 1)]
               + [("line", [sx * .5, y, sx * .9, y + .1], INK) for sx in (-1, 1) for y in (-.15, .2, .55)]
               + [dot(0, -.5, .35, .28, INK), dot(0, .2, .68, .65, "#e6394a"),
                  ("line", [0, -.42, 0, .84], INK)]
               + eyes(.32, 0, .13) + eyes(.3, .45, .12) + eyes(.14, -.58, .07, WHITE),
})


def new_player(name, level=0):
    return {"name": name, "letters": level, "words": 0, "stars": 0, "days": {}, "tries": {}}


def clean_player(d):
    """Accept whatever is in the save file, keeping only what makes sense."""
    p = new_player(str(d.get("name", ""))[:12] or "Player")
    p["letters"] = max(0, min(len(LEVELS) - 1, int(d.get("letters", 0))))
    p["words"] = max(0, min(len(WORD_LEVELS) - 1, int(d.get("words", 0))))
    p["stars"] = max(0, int(d.get("stars", 0)))
    p["days"] = {str(k): int(v) for k, v in dict(d.get("days", {})).items()}
    p["tries"] = {str(k): str(v)[-RECENT:] for k, v in dict(d.get("tries", {})).items()}
    return p


class Audio:
    """Best effort: silently does nothing if no player or voice is installed."""

    def __init__(self, on):
        self.procs = []
        self.dir = None
        self.player = self.voice = None
        if not on:
            return
        for p in ("paplay", "pw-play", "aplay"):
            self.player = self.player or shutil.which(p)
        self.voice = shutil.which("espeak-ng") or shutil.which("espeak")
        if self.player:
            self.dir = tempfile.mkdtemp(prefix="typing_fun_")
            self.make("good", [660, 880], .09)
            self.make("oops", [220], .10)
            self.make("cheer", [523, 659, 784, 1047], .13)

    def make(self, name, notes, secs, rate=22050):
        data = bytearray()
        n = int(rate * secs)
        for f in notes:
            for i in range(n):
                fade = min(1, i / 200, (n - i) / 800)
                data += struct.pack("<h", int(8000 * fade * math.sin(2 * math.pi * f * i / rate)))
        with wave.open(os.path.join(self.dir, name + ".wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(bytes(data))

    def run(self, cmd):
        self.procs = [p for p in self.procs if p.poll() is None]
        if len(self.procs) > 3:     # do not pile up when keys are mashed
            return
        try:
            self.procs.append(subprocess.Popen(cmd, stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        except OSError:
            pass

    def play(self, name):
        if self.player:
            self.run([self.player, os.path.join(self.dir, name + ".wav")])

    def say(self, text):
        if self.voice:
            self.run([self.voice, "-s", "130", "--", text.lower()])

    def close(self):
        if self.dir:
            shutil.rmtree(self.dir, ignore_errors=True)


class Game:
    def __init__(self, root, windowed, quiet):
        self.root = root
        self.audio = Audio(not quiet)
        self.players, self.cur = [], 0
        self.load()
        root.title("Typing Fun")
        if windowed:
            root.geometry("1024x700")
        else:
            root.geometry("%dx%d+0+0" % (root.winfo_screenwidth(), root.winfo_screenheight()))
            root.attributes("-fullscreen", True)
        self.c = tk.Canvas(root, bg=BG, highlightthickness=0,
                           cursor="arrow" if windowed else "")
        self.c.pack(fill="both", expand=True)
        self.held, self.releases = set(), {}
        self.timers = []
        self.mode = "menu" if len(self.players) == 1 else "players" if self.players else "setname"
        self.busy = self.hint = self.helped = False
        self.renaming, self.bag = False, []
        self.stars, self.target, self.pos, self.typed = 0, "", 0, ""
        self.free, self.size = ("", INK), None
        root.bind("<KeyPress>", self.key_down)
        root.bind("<KeyRelease>", self.key_up)
        root.bind("<Control-q>", lambda e: self.quit())
        root.bind("<Control-Q>", lambda e: self.quit())     # Caps Lock on
        root.protocol("WM_DELETE_WINDOW", self.quit)
        self.c.bind("<Configure>", self.resized)
        root.focus_force()

    # ---------- saved progress ----------
    @property
    def me(self):
        return self.players[self.cur]

    def load(self):
        try:
            with open(SAVE) as f:
                d = json.load(f)
        except OSError:
            return
        except ValueError:
            d = None
        try:
            if "players" in d:
                self.players = [clean_player(p) for p in d["players"]][:MAX_PLAYERS]
                self.cur = max(0, min(len(self.players) - 1, int(d.get("current", 0))))
                return
            # Version 1 file: one child, name and letter level only.
            self.backup()
            self.players = [clean_player({"name": d.get("name", ""), "letters": d.get("level", 0)})]
            self.save()
        except (ValueError, TypeError, AttributeError):
            self.players, self.cur = [], 0
            self.backup()               # unreadable: keep a copy, start fresh

    @staticmethod
    def backup():
        try:
            shutil.copy(SAVE, SAVE + ".bak")
        except OSError:
            pass

    def save(self):
        try:
            os.makedirs(os.path.dirname(SAVE), exist_ok=True)
            with open(SAVE + ".tmp", "w") as f:
                json.dump({"version": VERSION, "current": self.cur, "players": self.players}, f)
            os.replace(SAVE + ".tmp", SAVE)
        except OSError:
            pass

    def add_star(self):
        today = datetime.date.today().isoformat()
        self.stars += 1
        self.me["stars"] += 1
        self.me["days"][today] = self.me["days"].get(today, 0) + 1
        self.save()

    def record(self, letter, alone):
        """Remember whether this letter was found without help."""
        if letter in KEYCOLOR:
            old = self.me["tries"].get(letter, "")
            self.me["tries"][letter] = (old + ("1" if alone else "0"))[-RECENT:]

    def quit(self):
        self.audio.close()
        self.root.destroy()

    # ---------- drawing (laid out on a 1024x768 page, scaled to fit) ----------
    def resized(self, e):
        if (e.width, e.height) != self.size:
            self.size = (e.width, e.height)
            self.s = min(e.width / 1024, e.height / 768)
            self.ox = (e.width - 1024 * self.s) / 2
            self.oy = (e.height - 768 * self.s) / 2
            self.draw()

    def pt(self, coords):
        return [v * self.s + (self.oy if i % 2 else self.ox) for i, v in enumerate(coords)]

    def text(self, x, y, s, size, color=INK, **kw):
        return self.c.create_text(*self.pt([x, y]), text=s, fill=color,
                                  font=("DejaVu Sans", -max(8, int(size * self.s)), "bold"), **kw)

    def rect(self, a, b, c, d, **kw):
        return self.c.create_rectangle(*self.pt([a, b, c, d]), **kw)

    def star(self, x, y, r, color=GOLD):
        self.c.create_polygon(self.pt(star_points(x, y, r)), fill=color, outline="")

    def picture(self, word, x, y, r):
        for kind, co, color in PICTURES[word]:
            p = self.pt([v * r + (y if i % 2 else x) for i, v in enumerate(co)])
            if kind == "line":
                self.c.create_line(p, fill=color, width=max(2, 5 * self.s), capstyle="round")
            else:
                getattr(self.c, "create_" + kind)(p, fill=color, outline="")

    def draw(self):
        if not self.size:
            return
        self.c.delete("all")
        getattr(self, "draw_" + self.mode)()

    def draw_menu(self):
        self.text(512, 90, "Hi %s!" % self.me["name"], 80, BRIGHT[3])
        items = ["Letters", "Words", "My Name", "Play!"]
        for i, label in enumerate(items):
            y = 185 + i * 122
            tag = "item%d" % i
            self.rect(212, y, 812, y + 104, fill=BRIGHT[i], outline="", tags=tag)
            self.text(280, y + 52, str(i + 1), 64, "white", tags=tag)
            self.text(540, y + 52, label, 54, "white", tags=tag)
            self.c.tag_bind(tag, "<Button-1>", lambda e, n=i: self.start(n))
        self.text(512, 710, "Press a number", 28)
        self.text(512, 748, "P = players    R = progress report    N = fix the name    Ctrl+Q = quit",
                  19, "#8a93a3")

    def draw_players(self):
        self.text(512, 80, "Who is playing?", 70, BRIGHT[3])
        for i, p in enumerate(self.players):
            y = 150 + i * 88
            tag = "player%d" % i
            self.rect(162, y, 862, y + 76, fill=BRIGHT[i % 6], outline="", tags=tag)
            self.text(215, y + 38, str(i + 1), 48, "white", tags=tag)
            self.text(270, y + 38, p["name"], 42, "white", anchor="w", tags=tag)
            self.text(840, y + 38, "%d star%s" % (p["stars"], "" if p["stars"] == 1 else "s"), 26, "white", anchor="e", tags=tag)
            self.c.tag_bind(tag, "<Button-1>", lambda e, n=i: self.pick_player(n))
        self.text(512, 710, "Press your number", 28)
        if len(self.players) < MAX_PLAYERS:
            self.text(512, 748, "N = new player", 19, "#8a93a3")

    def draw_report(self):
        p = self.me
        today = datetime.date.today()
        week = {(today - datetime.timedelta(days=i)).isoformat() for i in range(7)}
        self.text(512, 60, "%s's progress" % p["name"], 56, BRIGHT[3])
        rows = [("Letters", "level %d of %d" % (p["letters"] + 1, len(LEVELS))),
                ("Words", "level %d of %d" % (p["words"] + 1, len(WORD_LEVELS))),
                ("Stars", "%d total,  %d in the last 7 days,  %d today" % (
                    p["stars"], sum(n for d, n in p["days"].items() if d in week),
                    p["days"].get(today.isoformat(), 0))),
                ("Days played", str(len(p["days"])))]
        for i, (a, b) in enumerate(rows):
            self.text(330, 135 + i * 48, a, 28, "#6b7688", anchor="e")
            self.text(360, 135 + i * 48, b, 28, anchor="w")
        colors = {"good": "#7ed492", "practice": "#ffb84d", "new": "#e3e7ee"}
        for i, (kind, label) in enumerate([("good", "Finds it alone"), ("practice", "Needs practice"),
                                           ("new", "Not enough tries yet")]):
            x = 130 + i * 270
            self.rect(x, 340, x + 30, 370, fill=colors[kind], outline=INK)
            self.text(x + 40, 355, label, 20, anchor="w")
        for r, (keys, off) in enumerate(ROWS):
            for i, ch in enumerate(keys):
                x, y = 112 + (i + off) * 78, 400 + r * 86
                self.key(x, y, x + 70, y + 78, ch, colors[self.skill(ch)], False, "")
        self.text(512, 690, "Based on the last %d tries of each letter" % RECENT, 20, "#6b7688")
        self.text(512, 735, "Press Esc to go back", 26)

    def skill(self, ch):
        t = self.me["tries"].get(ch, "")
        if len(t) < 3:
            return "new"
        return "good" if t.count("1") >= .8 * len(t) else "practice"

    def draw_setname(self):
        self.text(512, 180, "Fix the name" if self.renaming else "Grown-up: type the child's name", 40)
        self.rect(162, 270, 862, 400, fill="white", outline=INK, width=4)
        self.text(512, 335, self.typed + "_", 70, BRIGHT[3])
        self.text(512, 480, "Then press Enter", 34)

    def draw_free(self):
        ch, color = self.free
        if ch:
            self.text(512, 230, ch, 330, color)
        else:
            self.text(512, 230, "Press any key!", 80, BRIGHT[4])
        self.keyboard(ch, "#ffffff")

    def draw_letters(self):
        self.text(512, 245, self.target, 300, BRIGHT[ord(self.target[0]) % 6])
        self.text(1000, 36, "Level %d" % (self.me["letters"] + 1), 28, anchor="e")
        self.play_common()

    def draw_words(self):
        self.picture(PICTURE_FOR.get(self.target, self.target), 512, 190, 115)
        self.text(1000, 36, "Level %d" % (self.me["words"] + 1), 28, anchor="e")
        self.spell(385, 110)

    def draw_name(self):
        self.spell(240, 170)

    def spell(self, y, size):
        n = len(self.target)
        gap = min(size * 1.1, 960 / n)
        size = min(size, gap / 0.95)
        for i, ch in enumerate(self.target):
            x = 512 + (i - (n - 1) / 2) * gap
            done = i < self.pos
            now = i == self.pos
            self.text(x, y, ch, size, "#2a9d5c" if done else BRIGHT[0] if now else "#b9c0cc")
            if now:
                self.rect(x - gap * .4, y + size * .56, x + gap * .4, y + size * .56 + 8,
                          fill=BRIGHT[0], outline="")
        self.play_common()

    def play_common(self):
        for i in range(STARS_PER_LEVEL):
            self.star(36 + i * 46, 36, 21, GOLD if i < self.stars else "#e6dfca")
        self.keyboard(self.want() if self.hint else "", GOLD)

    def want(self):
        return self.target[self.pos] if self.pos < len(self.target) else ""

    def keyboard(self, lit, color):
        k = 78
        for r, (keys, off) in enumerate(ROWS):
            for i, ch in enumerate(keys):
                x, y = 112 + (i + off) * k, 470 + r * 74
                self.key(x, y, x + k - 8, y + 66, ch, KEYCOLOR[ch], ch == lit, color)
        self.key(290, 694, 730, 750, " ", "#e3e7ee", lit == " ", color)

    def key(self, a, b, c, d, ch, base, lit, color):
        self.rect(a, b, c, d, fill=color if lit else base,
                  outline=BRIGHT[0] if lit else INK, width=8 if lit else 2)
        self.text((a + c) / 2, (b + d) / 2 - 3, ch, 48 if lit else 34)
        if ch in "FJ":      # the bumps you can feel on the real keys
            self.rect((a + c) / 2 - 11, d - 11, (a + c) / 2 + 11, d - 7, fill=INK, outline="")

    # ---------- keys ----------
    def key_down(self, e):
        code = e.keycode
        if code in self.releases:       # auto-repeat from holding a key down
            self.root.after_cancel(self.releases.pop(code))
        if code in self.held:
            return
        self.held.add(code)
        if e.state & 0x4:               # Ctrl combinations are not typing
            return
        if e.keysym == "Escape":
            if self.players:            # the very first name can't be skipped
                self.to_menu()
            return
        if self.mode == "setname":
            self.name_key(e)
            return
        ch = e.char.upper()
        if len(ch) != 1 or not ch.isprintable():
            return
        if self.mode == "menu":
            if ch in "1234":
                self.start(int(ch) - 1)
            elif ch == "N":
                self.ask_name(True)
            elif ch in "PR":
                self.mode = "players" if ch == "P" else "report"
                self.draw()
        elif self.mode == "players":
            if ch in "123456" and int(ch) <= len(self.players):
                self.pick_player(int(ch) - 1)
            elif ch == "N" and len(self.players) < MAX_PLAYERS:
                self.ask_name(False)
        elif self.mode == "report":
            pass
        elif self.mode == "free":
            old = self.free[1]
            self.free = (ch, random.choice([b for b in BRIGHT if b != old]))
            self.draw()
            if ch.isalnum():
                self.audio.say(ch)
        elif not self.busy:
            self.answer(ch)

    def key_up(self, e):
        code = e.keycode
        if code in self.releases:
            self.root.after_cancel(self.releases[code])
        self.releases[code] = self.root.after(40, self.let_go, code)

    def let_go(self, code):
        self.releases.pop(code, None)
        self.held.discard(code)

    def name_key(self, e):
        if e.keysym in ("Return", "KP_Enter"):
            name = " ".join(self.typed.split())
            if name:
                if self.renaming:
                    self.me["name"] = name
                else:
                    self.players.append(new_player(name))
                    self.cur = len(self.players) - 1
                self.save()
                self.to_menu()
            return
        if e.keysym == "BackSpace":
            self.typed = self.typed[:-1]
        elif len(e.char) == 1 and (e.char.isalpha() or e.char in " -'") and len(self.typed) < 12:
            self.typed += e.char
        self.draw()

    # ---------- game flow ----------
    def later(self, ms, fn):
        self.timers.append(self.root.after(ms, fn))

    def stop_timers(self):
        for t in self.timers:
            self.root.after_cancel(t)
        self.timers = []

    def to_menu(self):
        self.stop_timers()
        self.mode, self.busy = "menu", False
        self.draw()

    def pick_player(self, n):
        self.cur = n
        self.save()
        self.to_menu()

    def ask_name(self, renaming):
        self.mode, self.typed, self.renaming = "setname", "", renaming
        self.draw()

    def start(self, n):
        self.stop_timers()
        self.stars, self.target, self.busy, self.bag = 0, "", False, []
        self.mode = ["letters", "words", "name", "free"][n]
        if self.mode == "free":
            self.free = ("", INK)
            self.draw()
        else:
            self.next_target()

    def next_target(self):
        self.stop_timers()
        self.busy, self.pos = False, 0
        if self.mode == "letters":
            level = self.me["letters"]
            new = LEVELS[level]
            known = "".join(LEVELS[:level + 1])
            pool = [x for x in known + new * 3 if x != self.target]
            self.target = random.choice(pool)
        elif self.mode == "words":
            if not self.bag:            # see every word once before any repeats
                self.bag = WORD_LEVELS[self.me["words"]][:]
                random.shuffle(self.bag)
                if self.bag[-1] == self.target:
                    self.bag.reverse()
            self.target = self.bag.pop()
        else:
            self.target = self.me["name"].upper()
        self.audio.say(self.target)
        self.wait_for_key()

    def wait_for_key(self):
        self.stop_timers()
        self.hint = self.helped = False
        self.draw()
        self.later(HINT_MS, self.show_hint)

    def show_hint(self):
        self.hint = self.helped = True
        self.draw()

    def answer(self, ch):
        if ch != self.want():
            self.audio.play("oops")     # no penalty, just show where it is
            self.stop_timers()
            self.show_hint()
            return
        self.record(ch, not self.helped)
        self.pos += 1
        if self.pos < len(self.target):
            self.audio.play("good")
            self.wait_for_key()
            return
        self.stop_timers()
        self.busy, self.hint = True, False
        self.add_star()
        self.draw()
        if self.stars >= STARS_PER_LEVEL:
            self.party()
        else:
            self.audio.play("good")
            self.star(120, 240, 70)
            self.star(904, 240, 70)
            self.later(700, self.next_target)

    def party(self):
        self.audio.play("cheer")
        self.stars = 0
        top = {"letters": len(LEVELS), "words": len(WORD_LEVELS)}.get(self.mode, 0)
        level_up = top and self.me[self.mode] < top - 1
        if level_up:
            self.me[self.mode] += 1
            self.bag = []
            self.save()
        self.c.delete("all")
        for _ in range(70):
            self.star(random.randint(0, 1024), random.randint(0, 768),
                      random.randint(12, 45), random.choice(BRIGHT + [GOLD] * 4))
        self.rect(130, 270, 894, 500, fill="white", outline=GOLD, width=10)
        self.text(512, 350, "Great job!", 96, BRIGHT[2])
        self.text(512, 450, ("Level %d next, " % (self.me[self.mode] + 1) if level_up else "") + self.me["name"] + "!", 44, BRIGHT[4])
        self.later(3000, self.next_target)


def install():
    folder = os.path.expanduser("~/.local/share/applications")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "typing-fun.desktop")
    with open(path, "w") as f:
        f.write('[Desktop Entry]\nType=Application\nName=Typing Fun\n'
                'Comment=Learn the keyboard\nExec=python3 "%s"\n'
                'Icon=input-keyboard\nCategories=Education;Game;\n'
                % os.path.abspath(__file__))
    print("Added Typing Fun to the applications menu (%s)." % path)


def main():
    args = sys.argv[1:]
    bad = [a for a in args if a not in ("--install", "--window", "--quiet", "--reset")]
    if bad:
        print(__doc__)
        return
    if "--install" in args:
        install()
        return
    if "--reset" in args and os.path.exists(SAVE):
        os.replace(SAVE, SAVE + ".bak")
    root = tk.Tk()
    Game(root, "--window" in args, "--quiet" in args)
    root.mainloop()


if __name__ == "__main__":
    main()
