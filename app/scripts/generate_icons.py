#!/usr/bin/env python3
"""Draw every app icon: the H mark (two pills and their link) on a rounded blue tile.

Usage (from repo root):
    node scripts/generate-icons.mjs           # write
    node scripts/generate-icons.mjs --check   # verify the files exist at their sizes

The geometry below is the one source of truth. `apps/desktop/src/components/brand-glyph.tsx` and
`apps/desktop/src/lib/boot-failure.ts` draw the same mark on its 24-unit grid. Generated files are
committed: builds and installs consume them and never render. Needs Pillow only.

macOS icons sit on Apple's 824-on-1024 grid. macOS 26 also gets `icon.icon`, an Icon Composer package
of canvas-filling layers that the system masks itself.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import sys
from pathlib import Path

from PIL import IcnsImagePlugin, IcoImagePlugin, Image, ImageDraw

SUPER = 4096
CORNER = 0.225
# The mark on its 24-unit grid: (x, y, width, height, corner radius).
BARS = ((6.3, 5.5, 3.4, 13, 1.7), (14.3, 5.5, 3.4, 13, 1.7), (9, 10.4, 6, 3.2, 0))
WHITE = (255, 255, 255)
BLUE = ((59, 160, 255), (0, 104, 224))
GRAPHITE = ((58, 58, 60), (28, 28, 30))
SKY = (100, 178, 255)

DESKTOP = "apps/desktop/assets"
APPX = f"{DESKTOP}/appx"
# Windows resolves the base names through resource qualifiers: an exact bitmap per slot.
APPX_SCALES = (100, 125, 150, 200, 400)
APPX_TARGET_SIZES = (16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 256)
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)
ICNS_SIZES = (16, 32, 64, 128, 256, 512, 1024)


def gradient(top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    strip = Image.new("RGB", (1, 256))
    for y in range(256):
        strip.putpixel((0, y), tuple(round(a + (b - a) * y / 255) for a, b in zip(top, bottom)))
    return strip.resize((SUPER, SUPER), Image.Resampling.BICUBIC)


def glyph_mask() -> Image.Image:
    mask = Image.new("L", (SUPER, SUPER), 0)
    draw = ImageDraw.Draw(mask)
    unit = SUPER / 24
    for x, y, w, h, r in BARS:
        draw.rounded_rectangle([x * unit, y * unit, (x + w) * unit, (y + h) * unit], r * unit, fill=255)
    return mask


def tile(colors: tuple[tuple[int, int, int], tuple[int, int, int]], ink: tuple[int, int, int]) -> Image.Image:
    image = gradient(*colors).convert("RGBA")
    image.paste(Image.new("RGBA", image.size, (*ink, 255)), mask=glyph_mask())
    corners = Image.new("L", image.size, 0)
    ImageDraw.Draw(corners).rounded_rectangle([0, 0, SUPER - 1, SUPER - 1], SUPER * CORNER, fill=255)
    image.putalpha(corners)
    return image


def on_mac_grid(art: Image.Image) -> Image.Image:
    canvas = Image.new("RGBA", (SUPER, SUPER), (0, 0, 0, 0))
    edge = round(SUPER * 824 / 1024)
    canvas.paste(art.resize((edge, edge), Image.Resampling.LANCZOS), ((SUPER - edge) // 2,) * 2)
    return canvas


def sized(art: Image.Image, edge: int) -> Image.Image:
    return art.resize((edge, edge), Image.Resampling.LANCZOS)


def png(art: Image.Image) -> bytes:
    out = io.BytesIO()
    art.save(out, "PNG", optimize=True)
    return out.getvalue()


def ico(art: Image.Image, sizes: tuple[int, ...]) -> bytes:
    out = io.BytesIO()
    frames = [sized(art, edge) for edge in sizes]
    frames[-1].save(out, IcoImagePlugin.IcoImageFile.format, sizes=[(e, e) for e in sizes], append_images=frames[:-1])
    return out.getvalue()


def icns(art: Image.Image) -> bytes:
    out = io.BytesIO()
    frames = [sized(art, edge) for edge in ICNS_SIZES]
    frames[-1].save(out, IcnsImagePlugin.IcnsImageFile.format, append_images=frames[:-1])
    return out.getvalue()


def wide(art: Image.Image, width: int, height: int, edge: int) -> bytes:
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    canvas.paste(sized(art, edge), ((width - edge) // 2, (height - edge) // 2))
    return png(canvas)


def layer(ink: tuple[int, int, int]) -> bytes:
    art = Image.new("RGBA", (SUPER, SUPER), (*ink, 0))
    art.putalpha(glyph_mask())
    return png(sized(art, 1024))


def srgb(color: tuple[int, int, int]) -> str:
    return "srgb:" + ",".join(f"{v / 255:.5f}" for v in color) + ",1.00000"


def icon_manifest() -> bytes:
    def shown(tinted: bool) -> list[dict]:
        return [{"value": tinted}, {"appearance": "tinted", "value": not tinted}]

    return (json.dumps({
        "fill-specializations": [
            {"value": {"linear-gradient": [srgb(BLUE[0]), srgb(BLUE[1])]}},
            {"appearance": "dark", "value": {"linear-gradient": [srgb(GRAPHITE[0]), srgb(GRAPHITE[1])]}},
        ],
        "groups": [{
            "lighting": "individual",
            "specular": False,
            "translucency": {"enabled": False, "value": 0},
            "shadow": {"kind": "none", "opacity": 0},
            "blur-material": None,
            "layers": [
                {"name": "art", "glass": False, "hidden-specializations": shown(False),
                 "image-name-specializations": [
                     {"value": "art-light.png"}, {"appearance": "dark", "value": "art-dark.png"}]},
                {"name": "mono", "image-name": "mono.png", "glass": True, "hidden-specializations": shown(True)},
            ],
        }],
        "supported-platforms": {"squares": "shared"},
    }, indent=2) + "\n").encode()


def scaled(base: int, scale: int) -> int:
    # Microsoft's tables round up (150 @ 125% = 188, 50 @ 125% = 63).
    return math.ceil(base * scale / 100 - 1e-9)


def appx(light: Image.Image) -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for scale in APPX_SCALES:
        qualifier = "" if scale == 100 else f".scale-{scale}"
        for name, base in (("Square44x44Logo", 44), ("Square150x150Logo", 150), ("StoreLogo", 50)):
            files[f"{APPX}/{name}{qualifier}.png"] = png(sized(light, scaled(base, scale)))
        files[f"{APPX}/Wide310x150Logo{qualifier}.png"] = wide(
            light, scaled(310, scale), scaled(150, scale), scaled(100, scale))
    # The taskbar's theme forms. The blue tile reads on a light and a dark taskbar, so all three match.
    for edge in APPX_TARGET_SIZES:
        for suffix in ("", "_altform-unplated", "_altform-lightunplated"):
            files[f"{APPX}/Square44x44Logo.targetsize-{edge}{suffix}.png"] = png(sized(light, edge))
    return files


def render() -> dict[str, bytes]:
    light, dark = tile(BLUE, WHITE), tile(GRAPHITE, SKY)
    mac, mac_dark = on_mac_grid(light), on_mac_grid(dark)
    return {
        f"{DESKTOP}/icon.png": png(sized(light, 1024)),
        f"{DESKTOP}/icon.ico": ico(light, ICO_SIZES),
        f"{DESKTOP}/icon.icns": icns(mac),
        f"{DESKTOP}/icon-dark.png": png(sized(dark, 1024)),
        f"{DESKTOP}/icon-dark.ico": ico(dark, ICO_SIZES),
        f"{DESKTOP}/icon-dark.icns": icns(mac_dark),
        f"{DESKTOP}/icon-mac.png": png(sized(mac, 1024)),
        f"{DESKTOP}/icon.icon/icon.json": icon_manifest(),
        f"{DESKTOP}/icon.icon/Assets/art-light.png": layer(WHITE),
        f"{DESKTOP}/icon.icon/Assets/art-dark.png": layer(SKY),
        f"{DESKTOP}/icon.icon/Assets/mono.png": layer(WHITE),
        **appx(light),
        "apps/desktop/packaging/dmg-volume.icns": icns(mac),
        "apps/desktop/public/apple-touch-icon.png": png(sized(light, 1024)),
        "web/public/favicon.ico": ico(light, (16, 32, 48)),
    }


def check(out: Path, files: dict[str, bytes]) -> int:
    problems = []
    for rel, data in files.items():
        path = out / rel
        if not path.exists():
            problems.append(f"{rel}: missing")
        elif not rel.endswith(".json"):
            with Image.open(path) as have, Image.open(io.BytesIO(data)) as want:
                if (have.format, have.size) != (want.format, want.size):
                    problems.append(f"{rel}: {have.format} {have.size}, expected {want.format} {want.size}")
    print("\n".join(f"  - {line}" for line in problems) or f"[ok] {len(files)} icons at their sizes")
    return 1 if problems else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--out", type=Path, help="Output root (defaults to source for developer builds)")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    out = (args.out or args.source).resolve()
    files = render()
    if args.check:
        return check(out, files)
    for rel, data in files.items():
        path = out / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(f"[ok] wrote {len(files)} icons")
    return 0


if __name__ == "__main__":
    sys.exit(main())
