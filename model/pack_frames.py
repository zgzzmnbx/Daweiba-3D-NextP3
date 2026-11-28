"""Convert the two Blender turntables to local WebP assets. Requires Pillow."""
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / "Codex-Temp" / "turntable"
destination = ROOT / "cockpit" / "assets" / "orbit"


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


if __name__ == "__main__":
    for lights in ("on", "off"):
        folder = destination / lights
        folder.mkdir(parents=True, exist_ok=True)
        for i in range(36):
            name = f"{i:02d}"
            with Image.open(source / lights / (name + ".png")) as frame:
                soften_shadow_edges(frame)
                frame.save(folder / (name + ".webp"), quality=92, method=5)
