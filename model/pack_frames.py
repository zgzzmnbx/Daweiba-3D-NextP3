"""Encode Blender paint and lighting turntables. Requires Pillow."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from finishes import PAINTS

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / "Codex-Temp" / "paint-turntable"


def soften_shadow_edges(frame):
    """Feather only the black shadow-catcher pixels at the studio crop boundary."""
    w,h=frame.size
    def ramp(value):
        t=min(1,max(0,value))
        return round(255*t*t*(3-2*t))
    x=Image.new('L',(w,1))
    x.putdata([ramp(min(i,w-1-i)/(w*.17)) for i in range(w)])
    y=Image.new('L',(1,h))
    y.putdata([ramp((h-1-i)/(h*.27)) for i in range(h)])
    edge=ImageChops.multiply(x.resize((w,h)),y.resize((w,h)))
    rgb=frame.convert('RGB')
    shadows=rgb.convert('L').point(lambda v: 255 if v<3 else 0)
    alpha=frame.getchannel('A')
    vehicle=ImageChops.multiply(rgb.convert('L').point(lambda v: 255 if v>12 else 0),
                                alpha.point(lambda v: 255 if v>150 else 0))
    x0,y0,x1,y1=vehicle.getbbox()
    dx,dy=x1-x0,y1-y0
    footprint=Image.new('L',(w,h))
    ImageDraw.Draw(footprint).ellipse((x0-.035*dx,y1-.38*dy,x1+.035*dx,y1+.09*dy),fill=255)
    edge=ImageChops.multiply(edge,footprint.filter(ImageFilter.GaussianBlur(dx*.043)))
    frame.putalpha(Image.composite(ImageChops.multiply(alpha,edge),alpha,shadows))


def encode(job):
    original, target = job
    with Image.open(original) as frame:
        soften_shadow_edges(frame)
        frame.save(target.with_suffix('.tmp'), 'WEBP', quality=92, method=5)
    target.with_suffix('.tmp').replace(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--paint", choices=PAINTS)
    parser.add_argument("--source", type=Path, default=source)
    parser.add_argument("--output", type=Path, default=ROOT / "cockpit/assets/orbit")
    args = parser.parse_args()
    for paint in ([args.paint] if args.paint else PAINTS):
        jobs=[]
        for lights in ("on", "off"):
            # Preserve the published silver frame paths used by the first cockpit release.
            folder = (args.output if paint=="silver" else args.output/paint) / lights
            folder.mkdir(parents=True, exist_ok=True)
            for i in range(36):
                name = f"{i:02d}"
                jobs.append((args.source/paint/lights/(name+".png"), folder/(name+".webp")))
        with ThreadPoolExecutor(max_workers=4) as workers:
            list(workers.map(encode,jobs))
        print("Packed",paint,len(jobs),flush=True)
