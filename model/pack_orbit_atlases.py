"""Pack 36 Blender views of each finish and light state for local touch rotation."""
import argparse
import base64
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

from PIL import Image
from finishes import PAINTS

ROOT = Path(__file__).resolve().parents[1]


def pack(paint, lights, source, output):
    folder = (source if paint == "silver" else source / paint) / lights
    frames = [folder / f"{i:02d}.webp" for i in range(36)]
    pack_views(f"{paint}-{lights}", frames, output, (672, 306))


def pack_elevations(paint, lights, source, output):
    folder = source / f"{paint}-{lights}"
    frames = [folder / f"{ring}-{i:02d}.png" for ring in range(6) for i in range(12)]
    pack_views(f"{paint}-{lights}-elev", frames, output, (560, 255))


def pack_views(prefix, frames, output, detail):
    for name, width, height, quality in (("small", 144, 66, 63), ("detail", *detail, 86)):
        sheet = Image.new("RGBA", (6*width, (len(frames)//6)*height))
        for i, path in enumerate(frames):
            with Image.open(path) as frame:
                tile = frame.convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)
            sheet.paste(tile, ((i % 6)*width, (i // 6)*height))
        buffer = BytesIO()
        sheet.save(buffer, "WEBP", quality=quality, alpha_quality=65 if name=="small" else 82, method=4)
        key = f"{prefix}-{name}"
        encoded = base64.b64encode(buffer.getvalue()).decode("ascii")
        # Classic script transport also provides an origin-clean image for WebGL under file://.
        target = output / (key + ".js")
        temporary = target.with_suffix(".part")
        temporary.write_text(f'P7OrbitAsset("{key}","{encoded}");\n', encoding="ascii", newline="\n")
        temporary.replace(target)
        print(key, len(encoded), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT / "cockpit/assets/orbit")
    parser.add_argument("--elevations", type=Path, help="Pack the six additional latitude rings from render_elevations.py")
    parser.add_argument("--paint", choices=PAINTS, help="Pack a single finish")
    parser.add_argument("--output", type=Path, default=ROOT / "cockpit/assets/turntable")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=3) as pool:
        packer, source = (pack_elevations, args.elevations) if args.elevations else (pack, args.source)
        jobs = [pool.submit(packer, color, light, source, args.output)
                for color in ([args.paint] if args.paint else PAINTS) for light in ("on", "off")]
        for job in jobs:
            job.result()
