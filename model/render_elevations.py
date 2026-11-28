"""Render the additional camera elevations used by the interactive E29 viewer."""
import argparse
import struct
import sys
from itertools import product
from math import cos, hypot, radians, sin
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from finishes import MATERIAL, PAINTS, apply_paint
from studio import ORBIT_LENS, ORBIT_RADIUS, ORBIT_RISE, ORBIT_START, ORBIT_TARGET, configure, enable_gpu, lighting

ELEVATIONS = (-88, -52, -22, 25, 55, 88)
BEARINGS = 12


def aim(scene, yaw, elevation):
    angle = radians(ORBIT_START + yaw)
    pitch = radians(elevation)
    sp, cp = sin(pitch), cos(pitch)
    sa, ca = sin(angle), cos(angle)
    camera = scene.camera
    lens = 2 * ORBIT_LENS / camera.data.sensor_width
    distance = hypot(ORBIT_RADIUS, ORBIT_RISE)
    # Move back only when the long car would exceed the wide display vertically.
    for x, y, z in product((-.5 * 5.017, .5 * 5.017), (-1.13, 1.13), (0, 1.427)):
        radial = (x - ORBIT_TARGET[0]) * sa - (y - ORBIT_TARGET[1]) * ca
        dz = z - ORBIT_TARGET[2]
        height = dz * cp - radial * sp
        distance = max(distance, radial * cp + dz * sp + abs(height) * lens * (1120 / 510) / .91)
    direction = Vector((sa * cp, -ca * cp, sp))
    camera.location = Vector(ORBIT_TARGET) + direction * distance
    camera.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
    camera.data.lens = ORBIT_LENS
    bpy.data.objects["Contact shadow catcher"].hide_render = camera.location.z < 0


def render(paint, output):
    scene = bpy.context.scene
    configure(scene)
    enable_gpu(scene)
    scene.render.resolution_x, scene.render.resolution_y = 1120, 510
    scene.cycles.samples = 12
    scene.render.use_persistent_data = True
    apply_paint(bpy.data.materials[MATERIAL], paint)
    for state in ("on", "off"):
        lighting(state == "on")
        folder = output / (paint + "-" + state)
        folder.mkdir(parents=True, exist_ok=True)
        for ring, elevation in enumerate(ELEVATIONS):
            for i in range(BEARINGS):
                target = folder / f"{ring}-{i:02}.png"
                if target.is_file():
                    with target.open("rb") as existing:
                        header = existing.read(24)
                    if (len(header) == 24 and header[:8] == b"\x89PNG\r\n\x1a\n"
                            and struct.unpack(">II", header[16:24]) == (1120, 510)):
                        continue
                aim(scene, i * 360 / BEARINGS, elevation)
                temporary = target.with_suffix(".part.png")
                scene.render.filepath = str(temporary)
                bpy.ops.render.render(write_still=True)
                temporary.replace(target)
            print(paint, state, elevation, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--paint", choices=PAINTS, help="Render one finish; default to all seven")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    for paint in ([args.paint] if args.paint else PAINTS):
        render(paint, args.output.resolve())
