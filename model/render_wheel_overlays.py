"""Render the white-cross wheel assembly with the real body masking the wheel arches."""
import argparse
from pathlib import Path
import sys
import bpy

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from render_elevations import aim, ELEVATIONS
from studio import configure, enable_gpu, pose, lighting
from wheels import select_style


def render(output,part):
    scene=bpy.context.scene
    select_style(scene,'cross')
    configure(scene)
    enable_gpu(scene)
    lighting(True)
    scene.render.resolution_x,scene.render.resolution_y=1120,510
    scene.render.use_persistent_data=True
    scene.cycles.samples=20
    if hasattr(scene.cycles,'denoising_use_gpu'): scene.cycles.denoising_use_gpu=True
    wheels=set(bpy.data.collections['05 | Wheels'].all_objects)
    masks=[obj for obj in bpy.data.collections['P7 · E29'].all_objects
          if obj not in wheels and obj.type in {'MESH','CURVE','FONT','SURFACE'}]
    for obj in masks: obj.is_holdout=True
    catcher=bpy.data.objects['Contact shadow catcher']
    if part=='elevations':
        poses=[(r,i) for r in range(6) for i in range(12)]
    else:
        slots=list(range(0,180,5))+[i for i in range(180) if i%5]
        poses=[(None,i) for i in slots]
    folder=output/part
    folder.mkdir(parents=True,exist_ok=True)
    for ring,slot in poses:
        target=folder/(f'{slot:03}.png' if ring is None else f'{ring}-{slot:02}.png')
        if target.is_file(): continue
        if ring is None: pose(scene,slot/5)
        else: aim(scene,slot*30,ELEVATIONS[ring])
        catcher.hide_render=True
        partial=target.with_suffix('.part.png')
        scene.render.filepath=str(partial)
        bpy.ops.render.render(write_still=True)
        partial.replace(target)


if __name__=='__main__':
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--output',type=Path,required=True)
    args.add_argument('--part',choices=['level','elevations'])
    opt=args.parse_args(sys.argv[sys.argv.index('--')+1:])
    for part in ([opt.part] if opt.part else ['level','elevations']):render(opt.output.resolve(),part)
