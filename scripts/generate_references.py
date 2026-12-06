#!/usr/bin/env python3
"""Generate crisp, 2024-2026 benchmarked pixel-art reference sheets in assets/references/."""

from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "assets" / "references"

BG_DARK = (18, 20, 30, 255)
BG_PANEL = (28, 31, 45, 255)
BG_HEADER = (36, 40, 58, 255)
BORDER = (72, 82, 112, 255)
TXT_LIGHT = (238, 242, 250, 255)
TXT_MUTED = (162, 174, 202, 255)
TXT_GOOD = (118, 228, 152, 255)
TXT_BAD = (248, 118, 128, 255)
TXT_ACCENT = (112, 206, 255, 255)
TXT_GOLD = (255, 214, 102, 255)
GRID_LINE = (50, 55, 76, 255)


def hex_to_rgba(hx: str, alpha: int = 255) -> tuple[int, int, int, int]:
    hx = hx.lstrip("#")
    return (int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16), alpha)


def load_font(size: int = 12, bold: bool = False) -> ImageFont.ImageFont | ImageFont.FreeTypeFont:
    candidates = (
        ("consolab.ttf", "segoeuib.ttf", "arialbd.ttf", "DejaVuSansMono-Bold.ttf")
        if bold
        else ("consola.ttf", "segoeui.ttf", "arial.ttf", "DejaVuSansMono.ttf")
    )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


FONT_SM = load_font(12)
FONT_MD = load_font(14, bold=True)
FONT_LG = load_font(18, bold=True)


def shift_mask(mask: np.ndarray, dy: int, dx: int) -> np.ndarray:
    h, w = mask.shape
    out = np.zeros_like(mask, dtype=bool)
    ys = slice(max(0, -dy), min(h, h - dy))
    yd = slice(max(0, dy), min(h, h + dy))
    xs = slice(max(0, -dx), min(w, w - dx))
    xd = slice(max(0, dx), min(w, w + dx))
    out[yd, xd] = mask[ys, xs]
    return out


def dilate4(mask: np.ndarray) -> np.ndarray:
    return (
        mask
        | shift_mask(mask, -1, 0)
        | shift_mask(mask, 1, 0)
        | shift_mask(mask, 0, -1)
        | shift_mask(mask, 0, 1)
    )


def upscale_nearest(arr: np.ndarray, scale: int, grid: bool = False, transparent_checker: bool = False) -> Image.Image:
    im = Image.fromarray(arr, mode="RGBA")
    big = im.resize((im.width * scale, im.height * scale), resample=Image.NEAREST)
    if transparent_checker:
        bg = Image.new("RGBA", big.size, (34, 38, 54, 255))
        draw_checker_bg(bg, 0, 0, big.width, big.height, cell=max(4, scale))
        bg.paste(big, (0, 0), big)
        big = bg
    if grid and scale >= 5:
        draw = ImageDraw.Draw(big)
        for x in range(0, big.width, scale):
            draw.line([(x, 0), (x, big.height - 1)], fill=GRID_LINE)
        for y in range(0, big.height, scale):
            draw.line([(0, y), (big.width - 1, y)], fill=GRID_LINE)
        draw.rectangle([0, 0, big.width - 1, big.height - 1], outline=BORDER)
    return big


def draw_checker_bg(canvas: Image.Image, x0: int, y0: int, w: int, h: int, cell: int = 8) -> None:
    draw = ImageDraw.Draw(canvas)
    c1, c2 = (36, 40, 56, 255), (46, 51, 70, 255)
    for y in range(0, h, cell):
        for x in range(0, w, cell):
            col = c1 if ((x // cell + y // cell) % 2 == 0) else c2
            draw.rectangle(
                [x0 + x, y0 + y, min(x0 + x + cell - 1, x0 + w - 1), min(y0 + y + cell - 1, y0 + h - 1)],
                fill=col,
            )


def draw_panel(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, title: str, title_col=TXT_LIGHT) -> None:
    draw.rounded_rectangle([x0, y0, x1, y1], radius=8, fill=BG_PANEL, outline=BORDER, width=1)
    draw.rounded_rectangle([x0, y0, x1, y0 + 28], radius=8, fill=BG_HEADER, outline=BORDER, width=1)
    draw.rectangle([x0 + 1, y0 + 16, x1 - 1, y0 + 28], fill=BG_HEADER)
    draw.line([(x0 + 1, y0 + 28), (x1 - 1, y0 + 28)], fill=BORDER)
    max_w = (x1 - x0) - 20
    txt = title
    while len(txt) > 8 and draw.textbbox((0, 0), txt, font=FONT_MD)[2] > max_w:
        txt = txt[:-4] + "..."
    draw.text((x0 + 12, y0 + 6), txt, fill=title_col, font=FONT_MD)


def to_grayscale(arr: np.ndarray) -> np.ndarray:
    """Convert RGBA pixel array into perceived luminance grayscale for Squint Test."""
    out = arr.copy()
    lum = (0.299 * arr[..., 0] + 0.587 * arr[..., 1] + 0.114 * arr[..., 2]).astype(np.uint8)
    out[..., 0] = lum
    out[..., 1] = lum
    out[..., 2] = lum
    return out


# Shared 2024-2026 Hue-Shifted Ramps
SKIN = [hex_to_rgba(c) for c in ("#5a2e3e", "#8f4852", "#c4746c", "#f0ad8e", "#ffe0bd")]
HAIR = [hex_to_rgba(c) for c in ("#12101f", "#1e1c36", "#2d2e52", "#424875", "#7583b5")]
STEEL = [hex_to_rgba(c) for c in ("#1b1e2e", "#363f59", "#5b6c8f", "#96abc7", "#e8f2ff")]
GOLD = [hex_to_rgba(c) for c in ("#472318", "#7d411c", "#b56c24", "#ebaa34", "#fff294")]
CAPE = [hex_to_rgba(c) for c in ("#300e20", "#59162e", "#8c2238", "#bf3742", "#eb6c5e")]
LEATHER = [hex_to_rgba(c) for c in ("#241417", "#452423", "#6b3a30", "#945842", "#bf7e5c")]
GRASS_BG = [hex_to_rgba(c) for c in ("#273a34", "#354f41", "#486649", "#638252")]


def build_chibi_64_sprite() -> np.ndarray:
    """Build a polished 64x64 front-view chibi knight sprite with connected neck, tapered bangs & shield."""
    h, w = 64, 64
    yy, xx = np.mgrid[0:h, 0:w]

    # Back cloak (tapered behind boots & arms, darker lower value)
    cape_back = (np.abs(xx - 31.5) <= (8.5 + (yy - 34) * 0.22)) & (yy >= 33) & (yy <= 56)
    cape_back[(yy == 56) & (np.abs(xx - 31.5) < 4)] = False

    # Legs & boots
    legs = (((xx >= 25) & (xx <= 29)) | ((xx >= 34) & (xx <= 38))) & (yy >= 48) & (yy <= 54)
    boots = (((xx >= 24) & (xx <= 29)) | ((xx >= 34) & (xx <= 39))) & (yy >= 55) & (yy <= 59)
    boots[59, 24] = False
    boots[59, 39] = False

    # Neck connecting head cleanly into torso/collar (NO floating head gap!)
    neck = (xx >= 29) & (xx <= 34) & (yy >= 29) & (yy <= 34)

    # Armored torso & gold-buckled belt
    torso = (np.abs(xx - 31.5) <= 7.5 - np.maximum(0, yy - 39) * 0.16) & (yy >= 33) & (yy <= 47)
    belt = (np.abs(xx - 31.5) <= 6.8) & (yy >= 44) & (yy <= 45)
    pauldron_l = ((xx - 22.0) ** 2 / 14.5 + (yy - 36.0) ** 2 / 9.5) <= 1.0
    pauldron_r = ((xx - 41.0) ** 2 / 14.5 + (yy - 36.0) ** 2 / 9.5) <= 1.0
    pauldrons = pauldron_l | pauldron_r
    arms = (((xx >= 20) & (xx <= 23)) | ((xx >= 40) & (xx <= 43))) & (yy >= 38) & (yy <= 45)
    hands = (((xx >= 19) & (xx <= 22)) | ((xx >= 41) & (xx <= 44))) & (yy >= 45) & (yy <= 47)

    # Off-hand Heater Shield on left side (viewer left X=15..22, Y=38..50)
    shield = (xx >= 15) & (xx <= 22) & (yy >= 38) & (yy <= 46)
    for sy in range(47, 51):
        inset = sy - 46
        shield |= (xx >= 15 + inset) & (xx <= 22 - inset) & (yy == sy)

    # Broadsword on right hand (X=44..47, Y=22..49)
    blade = (xx >= 44) & (xx <= 46) & (yy >= 23) & (yy <= 42)
    blade[23, 44] = False
    blade[23, 46] = False
    blade |= (xx == 45) & (yy == 22)
    guard = (xx >= 42) & (xx <= 48) & (yy == 43)
    grip = (xx == 45) & (yy >= 44) & (yy <= 46)
    pommel = (xx >= 44) & (xx <= 46) & (yy == 47)

    # Rounded anime head (ends cleanly at chin Y=30 into neck Y=31..33)
    head = ((xx - 31.5) ** 2 / 104.0 + (yy - 20.0) ** 2 / 112.0) <= 1.0
    head[28:32, 21:24] = False
    head[28:32, 40:43] = False
    head[30:32, 24:26] = False
    head[30:32, 38:40] = False

    # Natural curved hair crown + tapered side wisps (avoid rigid helmet slab) + bangs + ahoge
    hair_dome = ((xx - 31.5) ** 2 / 142.0 + (yy - 16.0) ** 2 / 120.0) <= 1.0
    hair_back = hair_dome & (yy <= 26) & ((xx <= 23) | (xx >= 40) | (yy <= 16))
    side_locks = np.zeros((h, w), dtype=bool)
    for y in range(20, 29):
        # Taper side locks smoothly inward/narrower toward chin
        if y <= 24:
            side_locks[y, 21:23] = True
            side_locks[y, 41:43] = True
        elif y <= 26:
            side_locks[y, 22] = True
            side_locks[y, 41] = True
        else:
            side_locks[y, 22] = (y == 27)
            side_locks[y, 41] = (y == 27)
    bangs = np.zeros((h, w), dtype=bool)
    for cx, tip_y, half_w in [(24, 19, 2.2), (28, 17, 2.4), (32, 18, 2.2), (36, 17, 2.4), (39, 19, 2.2)]:
        for y in range(11, tip_y + 1):
            w_at_y = half_w * (1.0 - (y - 11) / max(1.0, (tip_y - 11 + 1)))
            bangs[y, np.abs(xx[y] - cx) <= w_at_y] = True
    ahoge = np.zeros((h, w), dtype=bool)
    ahoge[3, 32:34] = True
    ahoge[4, 31:33] = True
    ahoge[5, 31:33] = True
    hair_all = hair_back | side_locks | bangs | ahoge

    union = (
        cape_back | legs | boots | neck | torso | pauldrons | arms | hands
        | shield | head | hair_all | blade | guard | grip | pommel
    )
    outline = dilate4(union) & ~union

    rgba = np.zeros((h, w, 4), dtype=np.uint8)

    def paint_mask(m: np.ndarray, ramp: list[tuple[int, int, int, int]]) -> None:
        lit = m & (~shift_mask(m, 1, 0) | ~shift_mask(m, 0, 1))
        sh = m & (~shift_mask(m, -1, 0) | ~shift_mask(m, 0, -1))
        rgba[m] = ramp[3]
        rgba[sh] = ramp[2]
        rgba[lit] = ramp[4]

    # Back-to-front painting with Value Partitioning
    paint_mask(cape_back, CAPE)
    rgba[cape_back & (yy >= 40)] = CAPE[1]
    rgba[cape_back & (yy >= 50)] = CAPE[0]
    for fx in (28, 35):
        rgba[cape_back & (xx == fx) & (yy >= 38) & (yy <= 53)] = CAPE[2]

    paint_mask(legs, LEATHER)
    rgba[legs] = LEATHER[1]
    paint_mask(boots, LEATHER)
    rgba[boots & (yy >= 57)] = LEATHER[1]

    paint_mask(torso, STEEL)
    rgba[torso & (xx >= 29) & (xx <= 30)] = STEEL[4]
    rgba[torso & (xx == 32)] = STEEL[2]
    rgba[belt] = LEATHER[2]
    rgba[44:46, 30:33] = GOLD[3]
    rgba[44, 31] = GOLD[4]

    paint_mask(arms, STEEL)
    paint_mask(hands, SKIN)
    paint_mask(pauldrons, STEEL)

    # Neck shadow connecting chin to crimson collar
    rgba[neck] = SKIN[2]
    rgba[neck & (yy >= 31)] = SKIN[1]

    # Cape mantle & gold clasp (upper focal contrast)
    rgba[33:36, 26:38] = CAPE[3]
    rgba[33, 27:37] = CAPE[4]
    rgba[34:36, 30:33] = GOLD[3]
    rgba[34, 31] = GOLD[4]

    # Left off-hand heater shield: crisp steel 1px rim, clean crimson field, gold boss
    rgba[shield] = CAPE[3]
    shield_inner = shield & shift_mask(shield, -1, 0) & shift_mask(shield, 1, 0) & shift_mask(shield, 0, -1) & shift_mask(shield, 0, 1)
    rgba[shield & ~shield_inner] = STEEL[3]
    rgba[shield & ~shield_inner & ((yy == 38) | (xx == 15))] = STEEL[4]
    rgba[shield_inner & (yy >= 45)] = CAPE[2]
    rgba[42:44, 18:20] = GOLD[4]

    # Face + forehead cast shadow
    paint_mask(head, SKIN)
    rgba[head & shift_mask(bangs, 1, 0)] = SKIN[2]
    rgba[25, 24:26] = hex_to_rgba("#f48f8f")
    rgba[25, 38:40] = hex_to_rgba("#f48f8f")
    rgba[25, 31] = SKIN[2]
    rgba[27, 31:33] = SKIN[1]

    # 5x5 anime eyes at Y=19..23
    lash = HAIR[0]
    sclera = hex_to_rgba("#e4ecf5")
    white = (255, 255, 255, 255)
    ir_d, ir_m, ir_b = hex_to_rgba("#124e89"), hex_to_rgba("#0099db"), hex_to_rgba("#2ce8f5")
    eye_l = [
        [None, lash, lash, lash, None],
        [lash, sclera, ir_d, ir_d, lash],
        [sclera, white, ir_d, ir_m, sclera],
        [sclera, ir_b, ir_b, ir_m, SKIN[2]],
        [None, SKIN[2], SKIN[2], SKIN[2], None],
    ]
    eye_r = [
        [None, lash, lash, lash, None],
        [lash, ir_d, ir_d, sclera, lash],
        [sclera, white, ir_d, ir_m, sclera],
        [SKIN[2], ir_m, ir_b, ir_b, sclera],
        [None, SKIN[2], SKIN[2], SKIN[2], None],
    ]
    for r in range(5):
        for c in range(5):
            if eye_l[r][c] is not None:
                rgba[19 + r, 24 + c] = eye_l[r][c]
            if eye_r[r][c] is not None:
                rgba[19 + r, 35 + c] = eye_r[r][c]

    # Hair clusters + zigzag anime highlight halo
    paint_mask(hair_all, HAIR)
    for hx in range(23, 41):
        hy = 10 + (1 if (hx // 3) % 2 == 0 else 0)
        if hair_all[hy, hx]:
            rgba[hy, hx] = HAIR[4]
            if hair_all[hy + 1, hx] and (hx % 4 != 0):
                rgba[hy + 1, hx] = HAIR[4]

    # 3px Beveled Sword
    rgba[blade & (xx == 44)] = STEEL[4]
    rgba[blade & (xx == 45)] = STEEL[3]
    rgba[blade & (xx == 46)] = STEEL[2]
    rgba[22, 45] = white
    rgba[23, 45] = STEEL[4]
    rgba[guard] = GOLD[3]
    rgba[43, 44:47] = GOLD[4]
    rgba[grip] = LEATHER[2]
    rgba[pommel] = GOLD[3]

    # Selective exterior outline
    rgba[outline] = STEEL[0]
    rgba[outline & (yy <= 30)] = HAIR[0]
    rgba[outline & (yy <= 12) & (xx <= 30)] = HAIR[1]
    rgba[outline & (yy >= 34) & (shift_mask(cape_back, 0, 1) | shift_mask(cape_back, 0, -1))] = CAPE[0]
    rgba[outline & (yy >= 55)] = LEATHER[0]
    # Dark chin crease separating jaw from neck cleanly
    rgba[30, 28:36] = SKIN[0]

    # Prune accidental 1x1 orphan pixels
    protected = np.zeros((h, w), dtype=bool)
    protected[21, 25] = True
    protected[21, 36] = True
    protected[25, 31] = True
    protected[22, 45] = True
    protected[3, 32:34] = True

    for _ in range(2):
        opaque_m = rgba[..., 3] == 255
        rgb_i = (
            (rgba[..., 0].astype(np.int32) << 16)
            | (rgba[..., 1].astype(np.int32) << 8)
            | rgba[..., 2].astype(np.int32)
        )
        rgb_i[~opaque_m] = -1
        same = np.zeros((h, w), dtype=np.int32)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dy == 0 and dx == 0:
                    continue
                ys, yd = slice(max(0, -dy), min(h, h - dy)), slice(max(0, dy), min(h, h + dy))
                xs, xd = slice(max(0, -dx), min(w, w - dx)), slice(max(0, dx), min(w, w + dx))
                same[yd, xd] += (rgb_i[yd, xd] == rgb_i[ys, xs]).astype(np.int32)
        orphans = opaque_m & (same == 0) & (~protected)
        oys, oxs = np.where(orphans)
        if len(oys) == 0:
            break
        for oy, ox in zip(oys, oxs):
            nbrs = []
            for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                ny, nx = oy + dy, ox + dx
                if 0 <= ny < h and 0 <= nx < w and opaque_m[ny, nx]:
                    nbrs.append(tuple(int(v) for v in rgba[ny, nx]))
            if nbrs:
                rgba[oy, ox] = max(set(nbrs), key=nbrs.count)

    assert np.all((rgba[..., 3] == 0) | (rgba[..., 3] == 255)), "Stray alpha 1..254 detected!"
    return rgba


def make_ref_chibi_64() -> None:
    sprite = build_chibi_64_sprite()
    Image.fromarray(sprite, "RGBA").save(OUT_DIR / "sample_chibi_knight_64x64.png")

    canvas = Image.new("RGBA", (980, 450), BG_DARK)
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (16, 12),
        "64x64 Chibi Hero Blueprint: Coordinates, Value Partitioning & Squint Readability",
        fill=TXT_LIGHT,
        font=FONT_LG,
    )

    draw_panel(draw, 16, 46, 540, 432, "4x Coordinate Grid (Connected Neck, Asymmetric Silhouette)")
    draw_checker_bg(canvas, 30, 92, 256, 256, cell=16)
    zoom4 = upscale_nearest(sprite, 4)
    canvas.paste(zoom4, (30, 92), zoom4)

    ticks = [
        (4, "Y=4  Ahoge / Crown Rim"),
        (11, "Y=11 Hair Specular Band"),
        (19, "Y=19 5x5 Anime Eyes (6px)"),
        (31, "Y=31 Neck & Gold Clasp"),
        (36, "Y=36 Pauldrons + Shield"),
        (44, "Y=44 Gold Belt Buckle"),
        (55, "Y=55 Boots (end Y=59)"),
    ]
    for y_px, label in ticks:
        yp = 92 + y_px * 4
        draw.line([(30, yp), (286, yp)], fill=(255, 224, 110, 150))
        draw.text((294, yp - 6), label, fill=TXT_LIGHT, font=FONT_SM)

    draw.text((30, 366), "Focal contrast peaks at Face, Clasp, Shield & Sword", fill=TXT_ACCENT, font=FONT_SM)
    draw.text((30, 388), "Lower cape & boots drop 1-2 values for instant visual read", fill=TXT_GOOD, font=FONT_SM)

    # Right panel
    draw_panel(draw, 556, 46, 964, 432, "In-Game Scale, Squint & Silhouette Check")

    grass = np.full((80, 96, 4), GRASS_BG[2], dtype=np.uint8)
    for y in range(0, 80, 8):
        for x in range(0, 96, 12):
            if (x * 7 + y * 13) % 5 == 0:
                grass[y : min(80, y + 2), x : min(96, x + 3)] = GRASS_BG[1]
            elif (x + y) % 11 == 0:
                grass[y, x : min(96, x + 2)] = GRASS_BG[3]
    gy, gx = np.mgrid[0:80, 0:96]
    grass[((gx - 47.5) ** 2 / 140.0 + (gy - 68.0) ** 2 / 16.0) <= 1.0] = GRASS_BG[0]
    im_grass = Image.fromarray(grass, "RGBA")
    im_grass.paste(Image.fromarray(sprite, "RGBA"), (16, 10), Image.fromarray(sprite, "RGBA"))

    draw.text((574, 88), "1x On Muted Grass", fill=TXT_MUTED, font=FONT_SM)
    canvas.paste(im_grass, (574, 108))
    draw.rectangle([574, 108, 669, 187], outline=BORDER)

    draw.text((714, 88), "Grayscale Squint Test", fill=TXT_MUTED, font=FONT_SM)
    gray_grass = Image.fromarray(to_grayscale(np.array(im_grass)), "RGBA")
    canvas.paste(gray_grass, (714, 108))
    draw.rectangle([714, 108, 809, 187], outline=BORDER)

    sil = np.zeros_like(sprite)
    sil[sprite[..., 3] > 0] = (232, 238, 248, 255)
    sil_2x = upscale_nearest(sil, 2)
    draw.text((574, 210), "Pure Silhouette Test (2x)", fill=TXT_MUTED, font=FONT_SM)
    canvas.paste(sil_2x, (574, 232), sil_2x)

    checklist = [
        "- 2.25 heads hero ratio",
        "- Connected jaw & neck",
        "- Shield + Sword silhouette",
        "- Back cape darkened",
        "- 0 stray alpha (1..254)",
        "- Muted grass = clear pop",
    ]
    cy = 240
    for i, line in enumerate(checklist):
        col = TXT_GOOD if i >= 4 else TXT_LIGHT
        draw.text((718, cy), line, fill=col, font=FONT_SM)
        cy += 24

    canvas.save(OUT_DIR / "ref_chibi_64px_proportions.png")


def make_ref_anime_eyes() -> None:
    canvas = Image.new("RGBA", (1020, 415), BG_DARK)
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (16, 12),
        "Pixel Eye & Expression Recipes Across Scales (Core Keeper / Mistria Style)",
        fill=TXT_LIGHT,
        font=FONT_LG,
    )

    skin = SKIN[3]
    skin_mid = SKIN[2]
    skin_dark = SKIN[1]
    lash = HAIR[0]
    sclera = hex_to_rgba("#e2eaf5")
    white = (255, 255, 255, 255)
    iris_p = hex_to_rgba("#124e89")
    iris_d = hex_to_rgba("#1b6587")
    iris_m = hex_to_rgba("#0099db")
    iris_b = hex_to_rgba("#2ce8f5")

    # Panel 1: 2x2 & 3x3 Compact
    draw_panel(draw, 16, 46, 314, 396, "2x2 & 3x3 Compact (24-48px)")
    p2 = np.full((6, 6, 4), skin, dtype=np.uint8)
    p2[2, 2] = lash
    p2[3, 2] = lash
    p2[2, 3] = sclera
    p2[3, 3] = iris_m
    draw.text((30, 86), "2x2 (16-24px Core Keeper):", fill=TXT_MUTED, font=FONT_SM)
    canvas.paste(Image.fromarray(p2, "RGBA"), (234, 86))
    canvas.paste(upscale_nearest(p2, 12, grid=True), (30, 108))

    p3 = np.full((7, 7, 4), skin, dtype=np.uint8)
    g3 = [
        [lash, lash, lash],
        [sclera, iris_p, white],
        [sclera, iris_b, iris_m],
    ]
    for r in range(3):
        for c in range(3):
            p3[2 + r, 2 + c] = g3[r][c]
    draw.text((30, 198), "3x3 (32-48px RPG):", fill=TXT_MUTED, font=FONT_SM)
    canvas.paste(Image.fromarray(p3, "RGBA"), (184, 198))
    canvas.paste(upscale_nearest(p3, 18, grid=True), (30, 220))
    draw.text((172, 232), "R0: Dark Lash", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((172, 254), "R1: Pupil + White", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((172, 276), "R2: Bright Bounce", fill=TXT_GOOD, font=FONT_SM)
    draw.text((30, 364), "Keep >=4px nose gap on 32px+ sprites", fill=TXT_ACCENT, font=FONT_SM)

    # Panel 2: 5x5 Anime Hero Eye (wider right margin -> zero clipping)
    draw_panel(draw, 330, 46, 700, 396, "5x5 Hero Anime Eye (48-64px)")
    p5 = np.full((9, 9, 4), skin, dtype=np.uint8)
    cmap5 = {".": skin, "L": lash, "S": sclera, "D": iris_d, "P": iris_p, "M": iris_m, "W": white, "B": iris_b, "G": skin_mid}
    rows5 = [".LLL.", "LSDPL", "SWPMS", "SBBMG", ".GGG."]
    for r, rs in enumerate(rows5):
        for c, ch in enumerate(rs):
            p5[2 + r, 2 + c] = cmap5[ch]
    draw.text((346, 86), "1x Preview:", fill=TXT_MUTED, font=FONT_SM)
    canvas.paste(Image.fromarray(p5, "RGBA"), (434, 88))
    canvas.paste(upscale_nearest(p5, 22, grid=True), (346, 114))
    draw.text((556, 116), "L = Lash Arch", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((556, 140), "W = Catchlight", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((556, 164), "S = Off-white", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((556, 188), "P/D = Upper Iris", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((556, 212), "B = Lower Bounce", fill=TXT_GOOD, font=FONT_SM)
    draw.text((556, 236), "G = Skin Lid", fill=TXT_GOOD, font=FONT_SM)
    draw.text((556, 260), "(NO black base!)", fill=TXT_BAD, font=FONT_SM)
    draw.text((346, 340), "Preserve 5-6px gap between Left & Right eyes", fill=TXT_MUTED, font=FONT_SM)
    draw.text((346, 364), "Use off-white sclera #E2EAF5 for softer blend", fill=TXT_ACCENT, font=FONT_SM)

    # Panel 3: Blink / Hurt / 3/4 Glance
    draw_panel(draw, 716, 46, 1004, 396, "Expressions & Blink States")
    states = [
        ("Blink (50-80ms)", [
            ".....",
            ".....",
            "GGGG.",
            "LLLLL",
            ".....",
        ]),
        ("Hurt / Hit Wince (> <)", [
            "L....",
            ".LL..",
            "...L.",
            ".LL..",
            "L....",
        ]),
        ("3/4 Side Glance", [
            ".LL..",
            "LSDPL",
            "SWPMS",
            ".BBMG",
            ".GGG.",
        ]),
    ]
    sy = 90
    for name, grid_rows in states:
        pa = np.full((7, 7, 4), skin, dtype=np.uint8)
        for r, rs in enumerate(grid_rows):
            for c, ch in enumerate(rs):
                pa[1 + r, 1 + c] = cmap5[ch]
        if "Hurt" in name:
            for r in range(5):
                for c in range(5):
                    if grid_rows[r][c] == "L":
                        pa[1 + r, 1 + c] = skin_dark if r in (0, 4) else lash
        draw.text((732, sy), name, fill=TXT_LIGHT, font=FONT_SM)
        canvas.paste(Image.fromarray(pa, "RGBA"), (916, sy + 2))
        canvas.paste(upscale_nearest(pa, 9, grid=True), (732, sy + 18))
        draw.text((810, sy + 34), "1x -> 50-80ms" if sy == 90 else "4-6f anim", fill=TXT_MUTED, font=FONT_SM)
        sy += 98

    canvas.save(OUT_DIR / "ref_anime_eyes_3x3_and_5x5.png")


def make_ref_hair_and_equipment() -> None:
    canvas = Image.new("RGBA", (960, 405), BG_DARK)
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (16, 12),
        "Hair Clusters, Armor Layering, Beveled Sword & 50ms Smear Arc (Mina / Sea of Stars)",
        fill=TXT_LIGHT,
        font=FONT_LG,
    )

    # Panel 1: Hair spike cluster + forehead shadow
    p1 = np.full((18, 20, 4), SKIN[3], dtype=np.uint8)
    m_hair = np.zeros((18, 20), dtype=bool)
    m_hair[1:7, 2:18] = True
    for cx, tip in [(4, 12), (9, 14), (15, 11)]:
        for y in range(6, tip + 1):
            hw = 2.8 * (1.0 - (y - 6) / (tip - 5))
            for x in range(20):
                if abs(x - cx) <= hw:
                    m_hair[y, x] = True
    p1[shift_mask(m_hair, 1, 0) & ~m_hair] = SKIN[2]
    p1[dilate4(m_hair) & ~m_hair] = HAIR[0]
    p1[m_hair] = HAIR[3]
    p1[m_hair & (~shift_mask(m_hair, -1, -1))] = HAIR[2]
    p1[3, 4:16] = HAIR[4]
    p1[4, 7:13] = HAIR[4]
    draw_panel(draw, 16, 46, 240, 386, "1. Hair Clusters")
    canvas.paste(upscale_nearest(p1, 9, grid=True), (38, 102))
    draw.text((30, 304), "Wide base -> 1px sharp tip", fill=TXT_MUTED, font=FONT_SM)
    draw.text((30, 326), "+ 1px cast forehead shadow", fill=TXT_GOOD, font=FONT_SM)
    draw.text((30, 348), "+ Broken zigzag rim shine", fill=TXT_ACCENT, font=FONT_SM)

    # Panel 2: Curved Pauldron + Darkened Cape (dark checker background)
    p2 = np.zeros((20, 20, 4), dtype=np.uint8)
    yy2, xx2 = np.mgrid[0:20, 0:20]
    m_cape = np.zeros((20, 20), dtype=bool)
    for y in range(4, 18):
        hw = 4.2 + (y - 4) * 0.24
        m_cape[y, np.abs(xx2[y] - 9.5) <= hw] = True
    m_pauld = (((xx2 - 4.5) ** 2 / 11.0 + (yy2 - 4.5) ** 2 / 6.5) <= 1.0) | (
        ((xx2 - 14.5) ** 2 / 11.0 + (yy2 - 4.5) ** 2 / 6.5) <= 1.0
    )
    u2 = m_cape | m_pauld
    p2[dilate4(u2) & ~u2] = CAPE[0]
    p2[m_cape] = CAPE[3]
    p2[m_cape & (yy2 >= 9)] = CAPE[1]
    p2[9:18, 7] = CAPE[2]
    p2[9:18, 12] = CAPE[2]
    p2[dilate4(m_pauld) & ~m_pauld] = STEEL[0]
    p2[m_pauld] = STEEL[3]
    p2[m_pauld & ~shift_mask(m_pauld, 1, 0)] = STEEL[4]
    p2[4:6, 8:12] = GOLD[3]
    p2[4, 9:11] = GOLD[4]
    draw_panel(draw, 254, 46, 478, 386, "2. Pauldron & Cape")
    canvas.paste(upscale_nearest(p2, 9, grid=True, transparent_checker=True), (276, 102))
    draw.text((268, 304), "Sharp metallic top rim", fill=TXT_MUTED, font=FONT_SM)
    draw.text((268, 326), "Back cape shaded darker", fill=TXT_GOOD, font=FONT_SM)
    draw.text((268, 348), "Y-folds suggest depth", fill=TXT_ACCENT, font=FONT_SM)

    # Panel 3: 3px Diamond-Bevel Sword
    p3 = np.zeros((20, 13, 4), dtype=np.uint8)
    m_sw = np.zeros((20, 13), dtype=bool)
    m_sw[2:14, 5:8] = True
    m_sw[1, 6] = True
    m_sw[14, 2:11] = True
    m_sw[15:18, 6] = True
    m_sw[18, 5:8] = True
    p3[dilate4(m_sw) & ~m_sw] = STEEL[0]
    p3[2:14, 5] = STEEL[4]
    p3[2:14, 6] = STEEL[3]
    p3[2:14, 7] = STEEL[2]
    p3[1, 6] = (255, 255, 255, 255)
    p3[14, 2:11] = GOLD[3]
    p3[14, 5:8] = GOLD[4]
    p3[15:18, 6] = LEATHER[2]
    p3[18, 5:8] = GOLD[3]
    draw_panel(draw, 492, 46, 696, 386, "3. 3px Bevel Blade")
    canvas.paste(upscale_nearest(p3, 9, grid=True, transparent_checker=True), (535, 102))
    draw.text((506, 304), "Lit | Ridge | Cool Shade", fill=TXT_MUTED, font=FONT_SM)
    draw.text((506, 326), "7-9px gold crossguard", fill=TXT_GOOD, font=FONT_SM)
    draw.text((506, 348), "1px white tip glint", fill=TXT_ACCENT, font=FONT_SM)

    # Panel 4: 50ms Pixel Smear Arc on dark checker (separate 1x preview bar above grid!)
    sm = np.zeros((22, 22, 4), dtype=np.uint8)
    yy4, xx4 = np.mgrid[0:22, 0:22]
    dist_outer = np.hypot(xx4 - 4.0, yy4 - 16.0)
    dist_inner = np.hypot(xx4 - 1.5, yy4 - 18.0)
    arc = (dist_outer <= 15.8) & (dist_inner >= 10.6) & (xx4 >= 3) & (yy4 <= 18) & ((xx4 - 4) * 1.1 >= (16 - yy4) * 0.25)
    leading = arc & (dist_outer >= 14.3)
    core = arc & (dist_outer >= 12.2) & (~leading)
    trail = arc & (~leading) & (~core)
    sm[trail] = hex_to_rgba("#1b4f8c")
    sm[core] = hex_to_rgba("#4ad7ff")
    sm[leading] = (255, 255, 255, 255)
    sm[16:19, 17:20] = GOLD[3]
    draw_panel(draw, 710, 46, 944, 386, "4. 50ms Smear Arc")
    draw.text((738, 86), "1x:", fill=TXT_MUTED, font=FONT_SM)
    draw_checker_bg(canvas, 766, 82, 26, 26, cell=6)
    canvas.paste(Image.fromarray(sm, "RGBA"), (768, 84), Image.fromarray(sm, "RGBA"))
    canvas.paste(upscale_nearest(sm, 8, grid=True, transparent_checker=True), (738, 114))
    draw.text((724, 304), "1-2 frames ONLY (<=50ms)", fill=TXT_GOOD, font=FONT_SM)
    draw.text((724, 326), "Hard #FFF leading edge", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((724, 348), "3 stepped taper tones", fill=TXT_ACCENT, font=FONT_SM)

    canvas.save(OUT_DIR / "ref_hair_clusters_and_equipment.png")


def make_ref_hex_palettes() -> None:
    actor_ramps = [
        ("Skin (Mistria Warm)", ["#5a2e3e", "#8f4852", "#c4746c", "#f0ad8e", "#ffe0bd"]),
        ("Hair (Indigo Night)", ["#12101f", "#1e1c36", "#2d2e52", "#424875", "#7583b5"]),
        ("Polished Steel", ["#1b1e2e", "#363f59", "#5b6c8f", "#96abc7", "#e8f2ff"]),
        ("Gold / Brass Trim", ["#472318", "#7d411c", "#b56c24", "#ebaa34", "#fff294"]),
        ("Royal Crimson Cloak", ["#300e20", "#59162e", "#8c2238", "#bf3742", "#eb6c5e"]),
    ]
    env_ramps = [
        ("Muted Grass (BG 18-35% Sat)", ["#273a34", "#354f41", "#486649", "#638252"]),
        ("Cavern Stone (Core Keeper)", ["#181a24", "#262938", "#383e52", "#4e566e"]),
        ("Sea of Stars Dusk Magic", ["#1d183d", "#3b2b6e", "#6e479c", "#bf6bb5", "#ffd4a3"]),
        ("Drova Muted Peat / Iron", ["#211b19", "#382f29", "#52493b", "#756a54"]),
        ("HDR Emissive (Bloom >=1.1)", ["#00e5ff", "#39ff9c", "#ffbe2e", "#ff3b6b"]),
    ]

    canvas = Image.new("RGBA", (980, 580), BG_DARK)
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (16, 12),
        "Modern Hue-Shifted Palettes & Figure-Ground Hierarchy (2024-2026 Game Benchmarks)",
        fill=TXT_LIGHT,
        font=FONT_LG,
    )
    draw.text(
        (16, 36),
        "Warm Highlights -> Cool Shadows | Keep Environment Sat <35% so Actors & Emissive FX pop instantly.",
        fill=TXT_MUTED,
        font=FONT_SM,
    )

    draw_panel(draw, 16, 58, 964, 294, "A. Core Hero / Material Ramps (High Contrast & Sel-Out Borders)")
    y = 96
    for name, cols in actor_ramps:
        draw.text((30, y + 6), name, fill=TXT_LIGHT, font=FONT_MD)
        x = 240
        for hx in cols:
            draw.rounded_rectangle([x, y, x + 132, y + 22], radius=4, fill=hex_to_rgba(hx), outline=BORDER)
            draw.text((x + 36, y + 24), hx, fill=TXT_MUTED, font=FONT_SM)
            x += 144
        y += 39

    draw_panel(draw, 16, 306, 964, 564, "B. 2024-2026 World Moods (Mistria / Core Keeper / Sea of Stars / Drova) & HDR Emissive")
    y = 344
    for idx, (name, cols) in enumerate(env_ramps):
        tag_col = TXT_GOLD if idx == 4 else TXT_LIGHT
        draw.text((30, y + 6), name, fill=tag_col, font=FONT_MD)
        x = 290
        for hx in cols:
            draw.rounded_rectangle([x, y, x + 122, y + 22], radius=4, fill=hex_to_rgba(hx), outline=BORDER)
            draw.text((x + 32, y + 24), hx, fill=TXT_MUTED, font=FONT_SM)
            x += 134
        y += 42

    canvas.save(OUT_DIR / "ref_hex_palettes_swatches.png")


def make_ref_mask_shading() -> None:
    canvas = Image.new("RGBA", (980, 410), BG_DARK)
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (16, 12),
        "Modern Pixel Shading, Sel-Out & URP 2D Normal/Emissive Hybrid (Sea of Stars / Animal Well)",
        fill=TXT_LIGHT,
        font=FONT_LG,
    )

    yy, xx = np.mgrid[0:22, 0:22]
    r2 = (xx - 10.5) ** 2 + (yy - 10.5) ** 2
    sphere = r2 <= 54.0

    # Panel 1: BAD Pillow Shading + #000 + Doubles
    bad = np.zeros((22, 22, 4), dtype=np.uint8)
    dist = np.sqrt(np.maximum(0.0, 54.0 - r2))
    bad_out = (dilate4(sphere) | shift_mask(sphere, 1, 1) | shift_mask(sphere, -1, -1)) & ~sphere
    bad[bad_out] = (0, 0, 0, 255)
    bad[sphere] = STEEL[1]
    bad[sphere & (dist > 2.0)] = STEEL[2]
    bad[sphere & (dist > 4.0)] = STEEL[3]
    bad[sphere & (dist > 5.7)] = STEEL[4]
    bad[10, 10] = STEEL[1]

    draw_panel(draw, 16, 46, 326, 392, "BAD: Pillow + #000 + Doubles", title_col=TXT_BAD)
    canvas.paste(upscale_nearest(bad, 10, grid=True, transparent_checker=True), (60, 96))
    draw.text((30, 334), "Concentric center-bright rings", fill=TXT_MUTED, font=FONT_SM)
    draw.text((30, 356), "Harsh 8-conn black border = flat", fill=TXT_BAD, font=FONT_SM)

    # Panel 2: GOOD 11h Cluster + Sel-Out
    good = np.zeros((22, 22, 4), dtype=np.uint8)
    good_out = dilate4(sphere) & ~sphere
    lit = sphere & (~shift_mask(sphere, 1, 0) | ~shift_mask(sphere, 0, 1))
    spec = sphere & ~shift_mask(sphere, 1, 1) & (xx < 9) & (yy < 9)
    sh = sphere & (~shift_mask(sphere, -1, 0) | ~shift_mask(sphere, 0, -1))
    dsh = sphere & ~shift_mask(sphere, -1, -1) & ~shift_mask(sphere, -2, -2)
    good[good_out] = STEEL[0]
    good[good_out & shift_mask(lit, -1, -1)] = STEEL[1]
    good[sphere] = STEEL[2]
    good[lit] = STEEL[3]
    good[spec] = STEEL[4]
    good[sh] = STEEL[1]
    good[dsh] = STEEL[0]
    good[sphere & (yy >= 16) & (xx >= 8) & (xx <= 14)] = STEEL[2]

    draw_panel(draw, 342, 46, 652, 392, "GOOD: 11h Cluster + Sel-Out", title_col=TXT_GOOD)
    canvas.paste(upscale_nearest(good, 10, grid=True, transparent_checker=True), (386, 96))
    draw.text((356, 334), "Directional clusters + bounce rim", fill=TXT_MUTED, font=FONT_SM)
    draw.text((356, 356), "Sel-out softens lit top-left edge", fill=TXT_GOOD, font=FONT_SM)

    # Panel 3: 2024-26 URP 2D Hybrid (Normal Map + Emissive + Dark-Stage Torch Lit Preview)
    draw_panel(draw, 668, 46, 964, 392, "2024-26 URP: Normal + Emissive", title_col=TXT_ACCENT)
    nmap = np.full((22, 22, 4), (128, 128, 255, 255), dtype=np.uint8)
    rad = np.sqrt(54.0)
    nx = np.clip((xx - 10.5) / rad, -1.0, 1.0)
    ny = np.clip((10.5 - yy) / rad, -1.0, 1.0)
    nz = np.sqrt(np.maximum(0.0, 1.0 - nx * nx - ny * ny))
    nmap[sphere, 0] = np.clip(128 + 127 * nx[sphere], 0, 255).astype(np.uint8)
    nmap[sphere, 1] = np.clip(128 + 127 * ny[sphere], 0, 255).astype(np.uint8)
    nmap[sphere, 2] = np.clip(128 + 127 * nz[sphere], 0, 255).astype(np.uint8)

    emiss = np.full((22, 22, 4), (12, 14, 22, 255), dtype=np.uint8)
    rune = (np.abs(xx - 10.5) + np.abs(yy - 10.5)) <= 3.2
    emiss[rune] = hex_to_rgba("#00e5ff")
    emiss[(np.abs(xx - 10.5) + np.abs(yy - 10.5)) <= 1.2] = (255, 255, 255, 255)

    # Render lit preview onto a deep cavern night stage (instead of white box!)
    lit_out = np.full((22, 22, 4), (20, 22, 34, 255), dtype=np.uint8)
    lx, ly, lz = 0.65, 0.55, 0.52
    ndotl = np.clip(nx * lx + ny * ly + nz * lz, 0.0, 1.0)
    band = np.floor(ndotl * 4.0) / 4.0
    lit_out[good_out] = STEEL[0]
    base_rgb = good[sphere, :3].astype(np.float32)
    torch_rgb = np.array([255.0, 178.0, 96.0], dtype=np.float32)
    shaded = np.clip(base_rgb * (0.30 + 0.55 * band[sphere, None]) + torch_rgb * (0.48 * band[sphere, None] ** 2), 0, 255)
    lit_out[sphere, :3] = shaded.astype(np.uint8)
    lit_out[sphere, 3] = 255
    lit_out[rune] = hex_to_rgba("#00e5ff")
    lit_out[(np.abs(xx - 10.5) + np.abs(yy - 10.5)) <= 1.2] = (255, 255, 255, 255)

    canvas.paste(upscale_nearest(nmap, 5, grid=True), (690, 94))
    draw.text((696, 208), "Normal Map", fill=TXT_MUTED, font=FONT_SM)
    canvas.paste(upscale_nearest(emiss, 5, grid=True), (830, 94))
    draw.text((834, 208), "Emissive Mask", fill=TXT_ACCENT, font=FONT_SM)

    canvas.paste(upscale_nearest(lit_out, 5, grid=True), (760, 232))
    draw.text((684, 348), "Sprites-Lit-Default + Bloom >=1.1", fill=TXT_GOOD, font=FONT_SM)
    draw.text((684, 366), "Dynamic torch without pixel blur", fill=TXT_MUTED, font=FONT_SM)

    canvas.save(OUT_DIR / "ref_mask_shading_vs_pillow.png")


def make_ref_topdown_and_autotile() -> None:
    canvas = Image.new("RGBA", (990, 445), BG_DARK)
    draw = ImageDraw.Draw(canvas)
    draw.text(
        (16, 12),
        "3/4 Top-Down Oblique Proportions, Y-Sort Baseline & Dual-Grid Autotile",
        fill=TXT_LIGHT,
        font=FONT_LG,
    )

    draw_panel(draw, 16, 46, 488, 426, "3/4 Top-Down Ratio (35% Top / 65% Front) & Y-Sort")
    sc = np.full((42, 46, 4), GRASS_BG[2], dtype=np.uint8)
    yy, xx = np.mgrid[0:42, 0:46]
    for gy, gx in [(4, 4), (7, 36), (16, 40), (30, 5), (35, 38), (24, 22), (37, 17)]:
        sc[gy, gx : gx + 2] = GRASS_BG[1]
        sc[gy - 1, gx] = GRASS_BG[3]

    # Left: 3/4 Oblique Stone Pillar
    p_top = (xx >= 6) & (xx <= 14) & (yy >= 11) & (yy <= 15)
    p_front = (xx >= 6) & (xx <= 14) & (yy >= 16) & (yy <= 25)
    pillar_u = p_top | p_front
    sc[((xx - 10.0) ** 2 / 24.0 + (yy - 25.5) ** 2 / 3.0) <= 1.0] = GRASS_BG[0]
    sc[dilate4(pillar_u) & ~pillar_u] = STEEL[0]
    sc[p_top] = STEEL[3]
    sc[p_top & (yy == 11)] = STEEL[4]
    sc[p_front] = STEEL[1]
    sc[p_front & (yy == 16)] = STEEL[2]
    sc[p_front & ((xx == 8) | (xx == 12)) & (yy >= 18) & (yy <= 23)] = STEEL[0]

    # Right: Curved 20x28 3/4 Top-Down Hero at X=20..39, Y=8..35 (Pivot Y=34)
    sc[((xx - 29.5) ** 2 / 38.0 + (yy - 33.8) ** 2 / 4.2) <= 1.0] = GRASS_BG[0]
    h_head = ((xx - 29.5) ** 2 / 34.0 + (yy - 16.0) ** 2 / 36.0) <= 1.0
    h_crown = h_head & (yy <= 15)
    h_face = ((xx - 29.5) ** 2 / 24.0 + (yy - 18.0) ** 2 / 14.0) <= 1.0
    h_tunic = (np.abs(xx - 29.5) <= 5.2 - np.maximum(0, yy - 25) * 0.2) & (yy >= 22) & (yy <= 29)
    h_cape = (np.abs(xx - 29.5) <= 6.2) & (yy >= 22) & (yy <= 27)
    h_legs = (((xx >= 25) & (xx <= 28)) | ((xx >= 31) & (xx <= 34))) & (yy >= 30) & (yy <= 33)
    h_arms = (((xx >= 22) & (xx <= 23)) | ((xx >= 36) & (xx <= 37))) & (yy >= 23) & (yy <= 28)
    char_u = h_head | h_tunic | h_cape | h_legs | h_arms
    sc[dilate4(char_u) & ~char_u] = HAIR[0]
    sc[h_cape] = CAPE[2]
    sc[h_tunic] = CAPE[3]
    sc[h_tunic & (yy == 22)] = CAPE[4]
    sc[25:27, 25:35] = LEATHER[2]
    sc[25, 29:31] = GOLD[4]
    sc[h_legs] = LEATHER[1]
    sc[h_legs & (yy == 33)] = LEATHER[0]
    sc[h_arms] = SKIN[3]
    sc[h_head] = HAIR[3]
    sc[h_crown & (yy <= 12)] = HAIR[4]
    sc[h_face] = SKIN[3]
    # Tapered hair bang shadow & notches on forehead
    sc[15, 25:34] = HAIR[3]
    sc[15, 28] = SKIN[2]
    sc[15, 31] = SKIN[2]
    sc[16, 26:33] = SKIN[2]
    sc[17:20, 26] = HAIR[0]
    sc[17:20, 33] = HAIR[0]
    sc[17, 26] = (255, 255, 255, 255)
    sc[17, 33] = (255, 255, 255, 255)

    zoom_sc = upscale_nearest(sc, 6)
    canvas.paste(zoom_sc, (30, 88))
    py_pillar = 88 + 25 * 6
    py_hero = 88 + 34 * 6
    px_hero = 30 + int(29.5 * 6)
    draw.line([(30, py_pillar), (306, py_pillar)], fill=(112, 206, 255, 200), width=1)
    draw.line([(30, py_hero), (306, py_hero)], fill=(255, 214, 102, 220), width=1)
    draw.ellipse([px_hero - 6, py_hero - 6, px_hero + 6, py_hero + 6], outline=TXT_GOLD, width=2)

    draw.text((314, 98), "Hero 1x:", fill=TXT_MUTED, font=FONT_SM)
    canvas.paste(Image.fromarray(sc[7:36, 20:40], "RGBA"), (380, 96))
    draw.text((314, 146), "3/4 Oblique Wall:", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((314, 166), "  Top  = 35-40%", fill=TXT_ACCENT, font=FONT_SM)
    draw.text((314, 186), "  Front= 60-65%", fill=TXT_ACCENT, font=FONT_SM)
    draw.text((314, py_pillar - 8), "<- Pillar Base Y=25", fill=TXT_ACCENT, font=FONT_SM)
    draw.text((314, py_hero - 8), "<- Hero Pivot (0.5,0)", fill=TXT_GOLD, font=FONT_SM)
    draw.text((30, 360), "Hero Pivot Y > Pillar Y -> renders IN FRONT cleanly", fill=TXT_GOOD, font=FONT_SM)
    draw.text((30, 384), "URP Renderer2DData: Transparency Sort = Custom (0,1,0)", fill=TXT_MUTED, font=FONT_SM)

    # Panel 2: Dual-Grid Autotile (natural organic grass dots + comfortable text margin)
    draw_panel(draw, 504, 46, 974, 426, "Dual-Grid Autotile: 15 Visual Tiles Replace 47")
    logical = np.array(
        [
            [0, 0, 0, 0],
            [0, 1, 1, 0],
            [0, 1, 1, 0],
            [0, 0, 0, 0],
        ],
        dtype=int,
    )
    ts = 14
    vis = np.full((3 * ts, 3 * ts, 4), hex_to_rgba("#523b32"), dtype=np.uint8)
    for dy in range(3 * ts):
        for dx in range(3 * ts):
            if ((dx * 17 + dy * 31) ^ (dx * dy)) % 19 == 0:
                vis[dy, dx] = hex_to_rgba("#443028")
    for vr in range(3):
        for vc in range(3):
            tl = logical[vr, vc]
            tr = logical[vr, vc + 1]
            bl = logical[vr + 1, vc]
            br = logical[vr + 1, vc + 1]
            for py in range(ts):
                for px in range(ts):
                    u = (px + 0.5) / ts
                    v = (py + 0.5) / ts
                    w_val = (1 - u) * (1 - v) * tl + u * (1 - v) * tr + (1 - u) * v * bl + u * v * br
                    gy, gx = vr * ts + py, vc * ts + px
                    if w_val >= 0.42:
                        vis[gy, gx] = GRASS_BG[2]
                        if ((gx * 29 + gy * 13) % 23 == 0) and w_val >= 0.62:
                            vis[gy, gx] = GRASS_BG[3]
                        elif ((gx * 11 + gy * 19) % 29 == 0) and w_val >= 0.62:
                            vis[gy, gx] = GRASS_BG[1]
                    elif w_val >= 0.28:
                        vis[gy, gx] = GRASS_BG[0]

    zoom_dg = upscale_nearest(vis, 5)
    gx0, gy0 = 550, 108
    canvas.paste(zoom_dg, (gx0, gy0))
    cell_px = ts * 5
    for r in range(4):
        for c in range(4):
            cx = gx0 + (c - 0.5) * cell_px + cell_px // 2
            cy = gy0 + (r - 0.5) * cell_px + cell_px // 2
            col_dot = TXT_GOOD if logical[r, c] == 1 else (140, 120, 110, 255)
            draw.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=col_dot, outline=BG_DARK)
    for r in range(3):
        for c in range(3):
            vx, vy = gx0 + c * cell_px, gy0 + r * cell_px
            draw.rectangle([vx, vy, vx + cell_px, vy + cell_px], outline=(255, 224, 102, 180), width=1)

    draw.text((790, 110), "Green Dot =", fill=TXT_GOOD, font=FONT_SM)
    draw.text((790, 130), "  Logical Grass (1)", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((790, 158), "Brown Dot =", fill=TXT_MUTED, font=FONT_SM)
    draw.text((790, 178), "  Logical Dirt (0)", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((790, 206), "Yellow Box =", fill=TXT_GOLD, font=FONT_SM)
    draw.text((790, 226), "  Visual Tile (-0.5)", fill=TXT_LIGHT, font=FONT_SM)
    draw.text((522, 360), "2^4 = 16 corner states (15 tiles) -> organic curves!", fill=TXT_GOOD, font=FONT_SM)
    draw.text((522, 384), "Pack tileset with 1px extrude + MSAA Off in URP", fill=TXT_ACCENT, font=FONT_SM)

    canvas.save(OUT_DIR / "ref_topdown_3_4_and_autotile.png")


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    make_ref_anime_eyes()
    make_ref_chibi_64()
    make_ref_hair_and_equipment()
    make_ref_hex_palettes()
    make_ref_mask_shading()
    make_ref_topdown_and_autotile()
    files = sorted(OUT_DIR.glob("*.png"))
    print(f"Generated {len(files)} reference sheets in {OUT_DIR}:")
    for f in files:
        im = Image.open(f)
        print(f"  - {f.name} ({im.width}x{im.height}, {f.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
