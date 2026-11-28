"""Package native Blender images for the interactive viewport, including file:// WebViews."""
import argparse
import base64
import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

from PIL import Image
from finishes import PAINTS

ROOT = Path(__file__).resolve().parents[1]
SIZE = (1120, 510)


def encode(path, row, slot):
    with Image.open(path) as frame:
        if frame.size != SIZE:
            raise ValueError(f"{path} must be rendered at {SIZE}, got {frame.size}")
        rgba = frame.convert("RGBA")
        bbox = rgba.getchannel("A").point(lambda value: 255 if value > 3 else 0).getbbox()
        left=top=0
        if bbox:
            x,y,right,bottom=bbox
            left,top=max(0,x-3),max(0,y-3)
            crop=rgba.crop((left,top,min(SIZE[0],right+3),min(SIZE[1],bottom+3)))
        else:
            crop=Image.new("RGBA",(1,1))
        buffer = BytesIO()
        crop.save(buffer, "WEBP", quality=94, alpha_quality=100, method=4)
    return [row, slot, left, top, base64.b64encode(buffer.getvalue()).decode("ascii")]


def save(key, records, output):
    target = output / (key+".js")
    tmp = target.with_suffix(".part")
    payload = json.dumps(records, separators=(",", ":"))
    tmp.write_text(f'P7OrbitAsset("hd-{key}",{payload});\n', encoding="ascii", newline="\n")
    tmp.replace(target)


def pack(paint, light, source, output, raised):
    key = f"{paint}-{light}"
    if raised:
        folder = source / key
        inputs = [(folder / f"{ring}-{i:02}.png", row, i) for ring, row in enumerate((0,1,2,4,5,6)) for i in range(12)]
    else:
        folder = (source if paint == "silver" else source / paint) / light
        inputs = [(folder / f"{i:02}.webp", 3, i) for i in range(36)]
    base, detail = [], []
    with ThreadPoolExecutor(max_workers=4) as workers:
        for record in workers.map(lambda item: encode(*item), inputs):
            slot = record[1]
            starter = slot % 3 == 0 or (not raised and slot in (4,13))
            (base if starter else detail).append(record)
    prefix = key + ("-elev" if raised else "")
    save(prefix+"-base", base, output)
    save(prefix+"-detail", detail, output)
    print(prefix, len(base), "+", len(detail), "native views", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=ROOT/"cockpit/assets/orbit")
    parser.add_argument("--elevations", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT/"cockpit/assets/orbit-hd")
    parser.add_argument("--paint", choices=PAINTS)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for paint in ([args.paint] if args.paint else PAINTS):
        for light in ("on","off"):
            pack(paint, light, args.elevations or args.source, args.output, bool(args.elevations))
