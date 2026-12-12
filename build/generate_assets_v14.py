#!/usr/bin/env python3
"""Generate the v14 compact-pixel-art character set and battlefield backgrounds.

Art is authored on a 37x37 pixel canvas and enlarged with nearest-neighbour
sampling. Every frame is a separately posed sprite; no runtime transform or
sub-pixel movement is used for characters.
"""
from __future__ import annotations

import math
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

CAT_IDLE_FRAMES = 16
CAT_ATTACK_FRAMES = 12
CAT_FRAMES = CAT_IDLE_FRAMES + CAT_ATTACK_FRAMES
DOG_FRAMES = 24
CANVAS = 37
SCALE = 4

OUT = "#252B35"
INK = "#34323A"
CREAM = "#F4E6C7"
WHITE = "#FFF6DF"
PINK = "#E69AA0"
GOLD = "#E9B85F"

CAT_PALETTES = {
    "archer": {"fur": "#D79A68", "light": "#F2C18A", "dark": "#9A634B", "gear": "#436C9C", "gear2": "#6F9FC4", "metal": "#D5D5C9", "accent": "#E7B85E"},
    "cannon": {"fur": "#9BA6A4", "light": "#D6DECF", "dark": "#5D6A70", "gear": "#647F79", "gear2": "#91AA98", "metal": "#C2C9C0", "accent": "#D6A85D"},
    "mage":   {"fur": "#C88E78", "light": "#F0C4A0", "dark": "#835A62", "gear": "#65518C", "gear2": "#9A83C6", "metal": "#D7C9F0", "accent": "#E9D078"},
    "guard":  {"fur": "#D9A36E", "light": "#F3D0A1", "dark": "#8E624D", "gear": "#8E7B54", "gear2": "#C6B477", "metal": "#C9D0C8", "accent": "#E8BD62"},
    "bomber": {"fur": "#D89C69", "light": "#F2C58E", "dark": "#95634A", "gear": "#9C5C48", "gear2": "#D38A56", "metal": "#65666A", "accent": "#E8BC5B"},
    "medic":  {"fur": "#E2B07F", "light": "#F9D9B4", "dark": "#9E715A", "gear": "#E8E2D3", "gear2": "#B7C7C4", "metal": "#E7E1D2", "accent": "#C94F5D"},
}

DOG_PALETTES = {
    "puppy":   {"body": "#B98255", "light": "#E5B77E", "dark": "#754C3F", "muzzle": "#F2D9B8", "gear": "#6F8F9E"},
    "runner":  {"body": "#9A6B4E", "light": "#D7A77B", "dark": "#4E4244", "muzzle": "#EED7BA", "gear": "#8A4F47"},
    "bulldog": {"body": "#A66D52", "light": "#D7A47A", "dark": "#543F3C", "muzzle": "#E9D0B5", "gear": "#6F7377"},
    "doberman": {"body": "#3F414B", "light": "#79747A", "dark": "#242832", "muzzle": "#C58F68", "gear": "#A34D49"},
    "boss":    {"body": "#604B55", "light": "#A47C73", "dark": "#302D39", "muzzle": "#E0B68F", "gear": "#B78B48"},
}


def rect(d, box, fill, outline=OUT):
    d.rectangle(box, fill=fill, outline=outline)


def cat_sprite(kind: str, frame: int) -> Image.Image:
    p = CAT_PALETTES[kind]
    im = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    attacking = frame >= CAT_IDLE_FRAMES
    n = frame if not attacking else frame - CAT_IDLE_FRAMES
    phase = (n / (CAT_IDLE_FRAMES if not attacking else CAT_ATTACK_FRAMES)) * math.tau
    # Several joints follow slightly offset phases. With only one rounded sine
    # value, whole stretches of a pixel cycle collapse into identical frames.
    bob = int(round(math.sin(phase * (1 if not attacking else 2) + 0.25) * (0.9 if not attacking else 1.2)))
    head_bob = int(round(math.cos(phase + 0.35) * 0.8))
    lean = int(round(math.sin(phase - 0.55) * (2 if attacking else 0)))

    # Ground contact shadow and a tail with a three-joint pixel bend.
    d.ellipse((6, 32, 31, 36), fill="#263C39")
    tail_y = 27 + int(round(math.sin(phase) * 2 + math.sin(phase * 2 + 0.4) * 0.7))
    d.line([(13, 27 + bob), (9, tail_y), (5, tail_y - 2), (3, tail_y - 6)], fill=OUT, width=5, joint="curve")
    d.line([(13, 26 + bob), (9, tail_y - 1), (5, tail_y - 3), (3, tail_y - 7)], fill=p["fur"], width=3, joint="curve")
    d.rectangle((2, tail_y - 9, 5, tail_y - 6), fill=p["dark"])

    # Feet alternate in a short, readable 2-pose gait. Idle movement stays subtle.
    gait = 1.8 if not attacking else 3.0
    front_stride = int(round(math.sin(phase) * gait))
    back_stride = int(round(math.sin(phase + 1.17) * gait))
    leg_y = 28 + bob
    d.rectangle((14 + front_stride, leg_y, 18 + front_stride, 34), fill=OUT)
    d.rectangle((13 + front_stride, 33, 19 + front_stride, 35), fill=p["dark"], outline=OUT)
    d.rectangle((24 - back_stride, leg_y, 28 - back_stride, 34), fill=OUT)
    d.rectangle((23 - back_stride, 33, 29 - back_stride, 35), fill=p["dark"], outline=OUT)
    d.rectangle((15 + front_stride, 30, 17 + front_stride, 33), fill=p["light"])
    d.rectangle((25 - back_stride, 30, 27 - back_stride, 33), fill=p["light"])

    # Body and chest: deliberately broad, compact silhouette.
    by = 17 + bob
    d.rounded_rectangle((12 - lean, by, 29 - lean, 31 + bob), radius=5, fill=OUT)
    d.rounded_rectangle((14 - lean, by + 2, 27 - lean, 29 + bob), radius=4, fill=p["gear"])
    d.rectangle((18 - lean, by + 4, 24 - lean, 28 + bob), fill=p["light"])
    d.rectangle((19 - lean, by + 5, 22 - lean, 26 + bob), fill=CREAM)

    # Back/side arm, then a short forward arm that changes pose during attacks.
    arm_y = 22 + bob - (2 if attacking and n in (3, 4, 5, 6) else 0)
    d.rectangle((25 - lean, arm_y, 31 - lean, arm_y + 4), fill=OUT)
    d.rectangle((27 - lean, arm_y + 1, 31 - lean, arm_y + 2), fill=p["fur"])
    front_x = 26 + (3 if attacking and n in (4, 5, 6, 7) else 0)
    d.rectangle((front_x - lean, arm_y - 1, front_x + 3 - lean, arm_y + 4), fill=OUT)
    d.rectangle((front_x, arm_y, front_x + 2, arm_y + 2), fill=p["light"])

    # Head, ears and cheeks.
    hx = 12 - lean
    hy = 5 + bob + head_bob
    # Ears are individually outlined so the silhouette reads at card size.
    d.polygon([(hx + 1, hy + 8), (hx + 2, hy), (hx + 9, hy + 5), (hx + 12, hy + 8)], fill=OUT)
    d.polygon([(hx + 2, hy + 6), (hx + 3, hy + 2), (hx + 8, hy + 6)], fill=p["fur"])
    d.polygon([(hx + 12, hy + 8), (hx + 17, hy + 2), (hx + 20, hy + 9)], fill=OUT)
    d.polygon([(hx + 14, hy + 7), (hx + 17, hy + 4), (hx + 18, hy + 8)], fill=p["light"])
    d.rounded_rectangle((hx, hy + 6, hx + 19, hy + 21), radius=5, fill=OUT)
    d.rounded_rectangle((hx + 2, hy + 7, hx + 18, hy + 19), radius=4, fill=p["fur"])
    d.rectangle((hx + 3, hy + 8, hx + 8, hy + 10), fill=p["light"])
    d.rectangle((hx + 4, hy + 16, hx + 10, hy + 19), fill=p["light"])
    d.rectangle((hx + 13, hy + 14, hx + 18, hy + 18), fill=p["light"])
    # Eye, muzzle and nose point to the RIGHT.
    d.rectangle((hx + 13, hy + 11, hx + 15, hy + 13), fill=WHITE)
    d.rectangle((hx + 15, hy + 12, hx + 16, hy + 14), fill=INK)
    d.rectangle((hx + 15, hy + 16, hx + 18, hy + 18), fill=WHITE)
    d.point((hx + 19, hy + 15), fill=PINK)
    d.line([(hx + 16, hy + 18), (hx + 21, hy + 18)], fill=WHITE, width=1)

    # Class-specific hats, armour and held equipment. All gear is built from
    # rectangular pixel clusters (no vector curves or antialiased gradients).
    if kind == "archer":
        d.polygon([(hx - 1, hy + 8), (hx + 1, hy + 1), (hx + 9, hy - 2), (hx + 17, hy + 2), (hx + 20, hy + 7), (hx + 12, hy + 5), (hx + 5, hy + 7)], fill=p["gear"], outline=OUT)
        d.rectangle((hx + 3, hy + 2, hx + 11, hy + 4), fill=p["gear2"])
        # small recurve bow forward of the face
        d.line([(33, 16 + bob), (35, 21 + bob), (33, 27 + bob)], fill=OUT, width=3)
        d.line([(33, 16 + bob), (35, 21 + bob), (33, 27 + bob)], fill=GOLD, width=1)
        d.line([(33, 16 + bob), (31, 21 + bob), (33, 27 + bob)], fill=CREAM, width=1)
        if attacking:
            d.line([(27, 21 + bob), (34, 21 + bob)], fill=WHITE, width=1)
    elif kind == "cannon":
        d.rectangle((24, 21 + bob, 34, 25 + bob), fill=OUT)
        d.rectangle((26, 22 + bob, 34, 24 + bob), fill=p["metal"])
        d.rectangle((30, 21 + bob, 33, 21 + bob), fill=WHITE)
        d.rectangle((14, 4 + bob, 28, 8 + bob), fill=p["gear"], outline=OUT)
        d.rectangle((17, 5 + bob, 25, 6 + bob), fill=p["gear2"])
        d.rectangle((12, 19 + bob, 17, 25 + bob), fill=p["metal"], outline=OUT)
    elif kind == "mage":
        d.polygon([(hx + 1, hy + 8), (hx + 5, hy - 4), (hx + 10, hy + 1), (hx + 18, hy + 5), (hx + 19, hy + 9)], fill=p["gear"], outline=OUT)
        d.rectangle((hx + 5, hy + 1, hx + 10, hy + 3), fill=p["gear2"])
        d.rectangle((34, 14 + bob, 36, 34 + bob), fill=OUT)
        d.rectangle((35, 15 + bob, 35, 32 + bob), fill=p["metal"])
        d.rectangle((33, 12 + bob, 36, 15 + bob), fill=GOLD)
        d.point((35, 11 + bob), fill=WHITE)
    elif kind == "guard":
        d.rectangle((hx + 2, hy + 1, hx + 17, hy + 6), fill=p["gear2"], outline=OUT)
        d.rectangle((hx + 5, hy - 1, hx + 14, hy + 1), fill=GOLD)
        d.polygon([(31, 20 + bob), (36, 22 + bob), (36, 30 + bob), (31, 33 + bob), (28, 29 + bob), (28, 23 + bob)], fill=OUT)
        d.polygon([(32, 22 + bob), (35, 23 + bob), (35, 29 + bob), (32, 31 + bob), (30, 28 + bob), (30, 24 + bob)], fill=p["metal"])
        d.line([(32, 23 + bob), (32, 29 + bob)], fill=GOLD, width=1)
    elif kind == "bomber":
        d.rectangle((hx + 1, hy + 2, hx + 17, hy + 6), fill=p["gear"], outline=OUT)
        d.rectangle((hx + 4, hy, hx + 12, hy + 2), fill=p["gear2"])
        bx = 31 + (2 if attacking and n in (5, 6) else 0)
        d.ellipse((bx - 2, 21 + bob, bx + 4, 27 + bob), fill=OUT)
        d.ellipse((bx - 1, 22 + bob, bx + 3, 26 + bob), fill=p["metal"])
        d.line([(bx + 1, 21 + bob), (bx + 3, 18 + bob)], fill=GOLD, width=1)
        d.point((bx + 3, 17 + bob), fill=PINK)
    elif kind == "medic":
        d.rectangle((hx + 2, hy + 2, hx + 17, hy + 6), fill=WHITE, outline=OUT)
        d.rectangle((hx + 8, hy + 1, hx + 12, hy + 5), fill=p["accent"])
        d.rectangle((hx + 9, hy + 2, hx + 11, hy + 4), fill=WHITE)
        d.rectangle((29, 22 + bob, 35, 29 + bob), fill=OUT)
        d.rectangle((30, 23 + bob, 34, 28 + bob), fill=WHITE)
        d.rectangle((32, 24 + bob, 33, 27 + bob), fill=p["accent"])
        d.rectangle((31, 25 + bob, 34, 26 + bob), fill=p["accent"])

    # A one-pixel highlight travels around the shoulder badge during idle and
    # follows the weapon arc during attacks. It prevents quantised poses from
    # freezing on repeated frames while remaining a deliberate pixel-art detail.
    idle_glint = (
        (18, 21), (19, 21), (20, 21), (21, 21),
        (21, 22), (21, 23), (21, 24), (21, 25),
        (20, 25), (19, 25), (18, 25), (17, 25),
        (17, 24), (17, 23), (17, 22), (18, 22),
    )
    attack_glint = (
        (20, 21), (21, 20), (22, 20), (23, 19),
        (24, 18), (25, 17), (26, 16), (27, 16),
        (28, 15), (29, 15), (30, 14), (31, 14),
    )
    glint_x, glint_y = attack_glint[n] if attacking else idle_glint[n]
    d.point((glint_x, glint_y + (bob if not attacking else 0)), fill=p["accent"])
    return im


def dog_sprite(kind: str, frame: int) -> Image.Image:
    p = DOG_PALETTES[kind]
    im = Image.new("RGBA", (CANVAS, CANVAS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    phase = frame / DOG_FRAMES * math.tau
    stride = int(round(math.sin(phase) * 4))
    bounce = int(round(math.sin(phase * 2 + 0.35) * 1.2))
    head_nod = int(round(math.sin(phase + 0.62) * 1.5))
    lean = 1 if kind == "runner" else 0
    scale = {"puppy": 0, "runner": 0, "bulldog": 2, "doberman": 0, "boss": 3}[kind]
    # A low shadow anchors the four-paw gait.
    d.ellipse((5, 32, 32 + scale, 36), fill="#33423D")
    yoff = bounce
    # Tail extends behind the dog, to the RIGHT; wagging remains within its silhouette.
    wag = int(round(math.sin(phase + 0.8) * 2))
    tail_x = 29 + scale
    d.line([(tail_x, 22 + yoff), (33 + scale, 18 + wag), (35 + scale, 20 + wag)], fill=OUT, width=4, joint="curve")
    d.line([(tail_x, 22 + yoff), (33 + scale, 18 + wag), (35 + scale, 20 + wag)], fill=p["body"], width=2, joint="curve")

    # Legs are separate pixel groups. Four distinct offsets keep contact with the ground.
    body_left = 12 - lean
    body_right = 31 + scale
    leg_base = 27 + yoff
    leg_offsets = (0, math.pi / 2, math.pi, 3 * math.pi / 2)
    leg_bases = (body_left + 2, body_left + 8, body_right - 8, body_right - 2)
    for xbase, phase_offset in zip(leg_bases, leg_offsets):
        step = int(round(math.sin(phase + phase_offset) * 3.5))
        d.rectangle((xbase + step, leg_base, xbase + 3 + step, 34), fill=OUT)
        d.rectangle((xbase + step - 1, 33, xbase + 4 + step, 35), fill=p["dark"], outline=OUT)
        d.rectangle((xbase + step, 29, xbase + 1 + step, 32), fill=p["light"])

    # Back and torso. Shape depends on breed while the palette stays unified.
    if kind == "bulldog":
        d.rounded_rectangle((10, 15 + yoff, 33, 30 + yoff), radius=5, fill=OUT)
        d.rectangle((12, 17 + yoff, 31, 28 + yoff), fill=p["body"])
        d.rectangle((19, 19 + yoff, 28, 27 + yoff), fill=p["light"])
    elif kind == "doberman":
        d.polygon([(11, 17 + yoff), (15, 13 + yoff), (30, 16 + yoff), (32, 29 + yoff), (14, 29 + yoff)], fill=OUT)
        d.polygon([(13, 18 + yoff), (16, 15 + yoff), (28, 17 + yoff), (30, 27 + yoff), (15, 27 + yoff)], fill=p["body"])
        d.rectangle((19, 18 + yoff, 25, 27 + yoff), fill=p["light"])
    else:
        d.rounded_rectangle((10, 16 + yoff, 32 + scale, 30 + yoff), radius=4, fill=OUT)
        d.rectangle((12, 18 + yoff, 30 + scale, 28 + yoff), fill=p["body"])
        d.rectangle((19, 20 + yoff, 28 + scale, 27 + yoff), fill=p["light"])

    # Head is on the LEFT, with a large readable muzzle and nose.
    hx = 3
    hy = 8 + yoff + head_nod
    if kind in ("doberman", "runner"):
        d.polygon([(hx + 1, hy + 7), (hx + 4, hy - 2), (hx + 7, hy + 2), (hx + 12, hy + 4), (hx + 12, hy + 13)], fill=OUT)
        d.polygon([(hx + 3, hy + 6), (hx + 5, hy), (hx + 7, hy + 3), (hx + 11, hy + 5), (hx + 10, hy + 12)], fill=p["body"])
    else:
        d.polygon([(hx + 1, hy + 7), (hx + 2, hy - 1), (hx + 7, hy + 3), (hx + 12, hy + 3), (hx + 14, hy + 11)], fill=OUT)
        d.polygon([(hx + 3, hy + 7), (hx + 4, hy + 2), (hx + 8, hy + 4), (hx + 11, hy + 5), (hx + 12, hy + 10)], fill=p["body"])
    # Ears and brow vary by type.
    if kind == "puppy":
        d.polygon([(hx + 3, hy + 4), (hx + 1, hy - 3), (hx + 7, hy + 1)], fill=OUT)
        d.polygon([(hx + 4, hy + 3), (hx + 3, hy - 1), (hx + 6, hy + 1)], fill=p["dark"])
    elif kind == "doberman":
        d.polygon([(hx + 4, hy + 4), (hx + 2, hy - 6), (hx + 8, hy + 1)], fill=OUT)
        d.polygon([(hx + 8, hy + 3), (hx + 11, hy - 6), (hx + 12, hy + 5)], fill=OUT)
    elif kind == "boss":
        d.polygon([(hx + 2, hy + 5), (hx + 1, hy - 4), (hx + 8, hy + 2)], fill=OUT)
        d.polygon([(hx + 9, hy + 4), (hx + 14, hy - 4), (hx + 15, hy + 7)], fill=OUT)
        d.point((hx + 4, hy - 1), fill=p["gear"])
        d.point((hx + 12, hy - 1), fill=p["gear"])
    else:
        d.polygon([(hx + 5, hy + 3), (hx + 7, hy - 3), (hx + 10, hy + 4)], fill=OUT)
    d.rectangle((hx + 3, hy + 8, hx + 10, hy + 12), fill=p["muzzle"], outline=OUT)
    d.rectangle((hx, hy + 9, hx + 4, hy + 12), fill=p["muzzle"])
    d.point((hx + 1, hy + 8), fill=OUT)
    d.rectangle((hx + 6, hy + 5, hx + 8, hy + 7), fill=WHITE)
    d.point((hx + 8, hy + 6), fill=INK)
    d.line([(hx + 4, hy + 12), (hx + 8, hy + 13)], fill=OUT, width=1)

    if kind == "bulldog":
        d.rectangle((14, 14 + yoff, 20, 17 + yoff), fill=p["gear"], outline=OUT)
        d.rectangle((16, 13 + yoff, 18, 14 + yoff), fill=p["light"])
    elif kind == "doberman":
        d.rectangle((16, 12 + yoff, 18, 18 + yoff), fill=p["light"])
        d.rectangle((16, 20 + yoff, 20, 24 + yoff), fill=p["dark"])
    elif kind == "boss":
        d.rectangle((15, 14 + yoff, 29, 19 + yoff), fill=p["gear"], outline=OUT)
        d.rectangle((19, 15 + yoff, 26, 17 + yoff), fill=GOLD)
        d.rectangle((28, 21 + yoff, 34, 27 + yoff), fill=OUT)
        d.rectangle((29, 22 + yoff, 33, 26 + yoff), fill=p["gear"])
    elif kind == "runner":
        d.rectangle((17, 15 + yoff, 25, 18 + yoff), fill=p["gear"], outline=OUT)
    return im


def save_scaled(im: Image.Image, name: str, size: tuple[int, int]) -> None:
    enlarged = im.resize(size, Image.Resampling.NEAREST)
    enlarged.save(ASSETS / name, optimize=True)


def draw_tree(d: ImageDraw.ImageDraw, x: int, y: int, variant: int, colors: dict[str, str]) -> None:
    trunk = colors["trunk"]
    leaf = colors["leaf"]
    dark = colors["leaf_dark"]
    d.rectangle((x - 2, y - 2, x + 2, y + 10), fill=trunk)
    d.rectangle((x - 8, y - 9, x + 8, y + 2), fill=dark)
    d.rectangle((x - 6, y - 14, x + 6, y - 3), fill=leaf)
    d.rectangle((x - 2 + variant % 3, y - 17, x + 4, y - 10), fill=colors["leaf_light"])


def make_battle_map(theme: str, menu: bool = False) -> Image.Image:
    palettes = {
        "green": {"sky": "#9ACB9D", "hill": "#6C9F73", "grass": "#7FAD68", "grass2": "#739E60", "path": "#B69A72", "path_dark": "#78624F", "path_light": "#D5BC8B", "trunk": "#694F43", "leaf": "#3F7650", "leaf_dark": "#315E46", "leaf_light": "#8BC17B", "castle": "#9D876F", "castle_dark": "#5C514E", "roof": "#754D50", "gate": "#604A4A"},
        "moon": {"sky": "#5B6689", "hill": "#465775", "grass": "#526E74", "grass2": "#415C67", "path": "#8E8590", "path_dark": "#4C4F60", "path_light": "#C7B4A3", "trunk": "#4A454C", "leaf": "#405D62", "leaf_dark": "#334B57", "leaf_light": "#78928A", "castle": "#73748D", "castle_dark": "#343B54", "roof": "#4E4C73", "gate": "#35374D"},
        "ice": {"sky": "#A9D1DB", "hill": "#7AA7B7", "grass": "#91B9B0", "grass2": "#739F9B", "path": "#C7D3D0", "path_dark": "#738D99", "path_light": "#EAF1E7", "trunk": "#526B78", "leaf": "#5A8790", "leaf_dark": "#426E7C", "leaf_light": "#B6D7CF", "castle": "#8DA9B3", "castle_dark": "#4E6878", "roof": "#597A91", "gate": "#415B6B"},
    }
    c = palettes[theme]
    im = Image.new("RGB", (400, 225), c["grass"])
    d = ImageDraw.Draw(im)
    # Broad terrain bands and distant low-poly pixel hills.
    d.rectangle((0, 0, 399, 45), fill=c["sky"])
    d.polygon([(0, 57), (34, 31), (74, 54), (119, 26), (169, 54), (215, 30), (267, 55), (320, 29), (399, 55), (399, 86), (0, 86)], fill=c["hill"])
    d.rectangle((0, 48, 399, 224), fill=c["grass"])
    for i in range(160):
        x = (i * 73 + 19) % 400
        y = 51 + (i * 41 + 7) % 170
        if 62 < x < 355 and any(abs(y - (67 + lane * 28)) < 12 for lane in range(5)):
            continue
        shade = c["grass2"] if i % 3 else c["leaf_light"]
        d.rectangle((x, y, x + (1 if i % 4 else 2), y + (1 if i % 5 else 2)), fill=shade)

    # Five clear horizontal fighting lanes. The paths stay quiet behind sprites.
    for lane in range(5):
        cy = 67 + lane * 28
        d.rectangle((54, cy - 10, 370, cy + 10), fill=c["path_dark"])
        d.rectangle((57, cy - 8, 367, cy + 8), fill=c["path"])
        d.line((60, cy - 7, 365, cy - 7), fill=c["path_light"], width=1)
        d.line((60, cy + 7, 365, cy + 7), fill=c["path_dark"], width=1)
        # Quiet broken paver seams; each row is visually independent.
        for k in range(15):
            x = 68 + k * 20 + (lane % 2) * 8
            if x < 360:
                d.line((x, cy - 6, x, cy - 1), fill=c["path_dark"], width=1)
                d.line((x - 7, cy + 2, x + 4, cy + 2), fill=c["path_light"], width=1)

    if not menu:
        # Soft pixel foliage at the board edges.
        for i, (x, y) in enumerate([(62, 49), (83, 199), (125, 45), (337, 48), (330, 198), (281, 202), (98, 212)]):
            draw_tree(d, x, y, i, c)

    # Cat fortress on the LEFT: a compact stone keep with a warm roof and gate.
    d.rectangle((3, 38, 49, 210), fill=c["castle_dark"], outline=OUT)
    d.rectangle((7, 33, 45, 205), fill=c["castle"], outline=OUT)
    d.rectangle((7, 33, 45, 42), fill=c["path_light"])
    d.polygon([(2, 37), (25, 15), (50, 37)], fill=c["roof"], outline=OUT)
    d.rectangle((13, 9, 18, 26), fill=c["castle_dark"])
    d.rectangle((22, 5, 28, 24), fill=c["castle_dark"])
    d.rectangle((32, 11, 37, 27), fill=c["castle_dark"])
    d.rectangle((14, 10, 17, 23), fill=c["roof"])
    d.rectangle((23, 6, 27, 21), fill=c["roof"])
    d.rectangle((33, 12, 36, 24), fill=c["roof"])
    # Cat-emblem above the arch.
    d.rectangle((19, 46, 33, 57), fill="#E7BE67", outline=OUT)
    d.polygon([(20, 49), (21, 44), (25, 48), (28, 48), (31, 44), (32, 50)], fill="#E7BE67", outline=OUT)
    d.rectangle((23, 51, 24, 52), fill=OUT)
    d.rectangle((28, 51, 29, 52), fill=OUT)
    # Entrance tunnel at left edge of the road.
    d.rectangle((9, 90, 45, 199), fill=c["castle_dark"], outline=OUT)
    d.rectangle((15, 98, 40, 198), fill=c["gate"], outline=OUT)
    d.rectangle((19, 100, 36, 198), fill="#292F3A")
    for lane in range(5):
        cy = 67 + lane * 28
        d.rectangle((39, cy - 7, 62, cy + 7), fill=c["castle"], outline=OUT)
        d.line((42, cy - 5, 59, cy - 5), fill=c["path_light"], width=1)

    # Enemy entry gate on the RIGHT. The dark opening faces the incoming pack.
    d.rectangle((371, 42, 398, 210), fill=c["castle_dark"], outline=OUT)
    d.polygon([(366, 45), (384, 23), (399, 45)], fill=c["roof"], outline=OUT)
    d.rectangle((373, 51, 396, 205), fill=c["castle"], outline=OUT)
    d.rectangle((378, 85, 394, 205), fill=c["gate"], outline=OUT)
    d.rectangle((381, 89, 391, 205), fill="#292F3A")
    for lane in range(5):
        cy = 67 + lane * 28
        d.rectangle((360, cy - 7, 380, cy + 7), fill=c["castle"], outline=OUT)
        d.line((362, cy - 5, 377, cy - 5), fill=c["path_light"], width=1)

    # Small repeating stone blocks keep the field readable and grounded.
    for x in range(60, 367, 40):
        d.rectangle((x, 54, x + 12, 57), fill=c["path_light"])
        d.rectangle((x + 17, 198, x + 28, 201), fill=c["path_dark"])
    if menu:
        # A cleaner landscape version for the menu, preserving the same palette.
        d.rectangle((0, 0, 399, 224), fill=c["grass"])
        d.rectangle((0, 0, 399, 44), fill=c["sky"])
        d.polygon([(0, 82), (50, 35), (114, 75), (171, 27), (244, 77), (305, 32), (399, 83), (399, 224), (0, 224)], fill=c["hill"])
        for i, x in enumerate([75, 110, 302, 342]):
            draw_tree(d, x, 178 + (i % 2) * 10, i, c)
        d.rectangle((122, 78, 279, 196), fill=c["castle_dark"], outline=OUT)
        d.rectangle((130, 71, 272, 190), fill=c["castle"], outline=OUT)
        d.polygon([(118, 78), (200, 21), (284, 78)], fill=c["roof"], outline=OUT)
        d.rectangle((184, 129, 219, 190), fill=c["gate"], outline=OUT)
        d.rectangle((188, 135, 215, 190), fill="#292F3A")
    return im.resize((1600, 900), Image.Resampling.NEAREST)


def generate() -> None:
    # Remove obsolete 154px cat variants so the embedded manifest remains exact.
    for old in ASSETS.glob("cat_*_154x154.png"):
        old.unlink()

    for kind in CAT_PALETTES:
        for frame in range(CAT_FRAMES):
            sprite = cat_sprite(kind, frame)
            save_scaled(sprite, f"cat_{kind}_{frame}_148x148.png", (148, 148))
        idle = cat_sprite(kind, 0)
        for w, h in ((78, 75), (96, 96), (145, 145)):
            save_scaled(idle, f"cat_{kind}_0_{w}x{h}.png", (w, h))

    for frame in range(4):
        save_scaled(cat_sprite("archer", frame * 3), f"cat_archer_{frame}_350x350.png", (350, 350))
        save_scaled(cat_sprite("mage", frame * 3), f"cat_mage_{frame}_260x260.png", (260, 260))
    save_scaled(cat_sprite("mage", 0), "cat_mage_0_70x70.png", (70, 70))

    dog_sizes = {"puppy": 152, "runner": 143, "bulldog": 193, "doberman": 165, "boss": 238}
    for kind, size in dog_sizes.items():
        for frame in range(DOG_FRAMES):
            save_scaled(dog_sprite(kind, frame), f"dog_{kind}_{frame}_{size}x{size}.png", (size, size))

    for theme, filename in (("green", "map_greendale.png"), ("moon", "map_moonvale.png"), ("ice", "map_frosthollow.png")):
        make_battle_map(theme).save(ASSETS / filename, optimize=True)
    make_battle_map("green", menu=True).save(ASSETS / "menu_background.png", optimize=True)
    print(f"v14 pixel art generated: {CAT_FRAMES} cat frames/class, {DOG_FRAMES} dog frames/type, 4 battle/menu backgrounds")


if __name__ == "__main__":
    generate()