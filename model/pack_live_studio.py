"""Capture the empty Blender studio, the ground contact shadow and the physical light rig."""
import argparse
import base64
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import bpy
from mathutils import Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from studio import configure, enable_gpu
from wheels import select_style


def web(v):
    return [v.x,v.z,-v.y]


def studio_lights(scene):
    lights=[]
    for obj in scene.objects:
        if obj.type=="LIGHT" and obj.data.type=="AREA":
            rotation=obj.matrix_world.to_quaternion()
            lights.append(dict(position=web(obj.location),forward=web(rotation@Vector((0,0,-1))),
                up=web(rotation@Vector((0,1,0))),color=list(obj.data.color),power=obj.data.energy,
                width=obj.data.size,height=obj.data.size_y))
    return lights


def pack(output):
    scene=bpy.context.scene
    select_style(scene,"stock")
    configure(scene)
    enable_gpu(scene)
    scene.cycles.samples=24
    scene.cycles.denoising_use_gpu=True
    scene.render.use_persistent_data=True
    camera=scene.camera
    vehicle=bpy.data.collections["P7 · E29"]
    ground=bpy.data.objects["Contact shadow catcher"]
    flags=[o for o in scene.objects if o.name.startswith("Side reflection flag")]
    lights=studio_lights(scene)
    scratch=HERE.parent/"Codex-Temp"
    scratch.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="live-studio-",dir=scratch) as folder:
        work=Path(folder)
        vehicle.hide_render=True
        ground.hide_render=True
        for flag in flags: flag.visible_camera=True
        camera.location=(0,0,.75)
        camera.rotation_euler=Vector((1,0,0)).to_track_quat('-Z','Y').to_euler()
        camera.data.type='PANO'
        camera.data.panorama_type='EQUIRECTANGULAR'
        scene.render.film_transparent=False
        scene.render.resolution_x,scene.render.resolution_y=1024,512
        scene.render.image_settings.file_format='HDR'
        output_hdr=work/'studio.hdr'
        scene.render.filepath=str(output_hdr)
        bpy.ops.render.render(write_still=True)
        vehicle.hide_render=False
        ground.hide_render=False
        for obj in list(vehicle.all_objects): obj.visible_camera=False
        for flag in flags: flag.visible_camera=False
        camera.location=(0,0,7)
        camera.rotation_euler=(0,0,0)
        camera.data.type='ORTHO'
        camera.data.ortho_scale=7.2
        scene.render.film_transparent=True
        scene.render.resolution_x,scene.render.resolution_y=640,384
        scene.render.image_settings.file_format='PNG'
        scene.render.image_settings.color_mode='RGBA'
        shadow=work/'shadow.png'
        scene.render.filepath=str(shadow)
        bpy.ops.render.render(write_still=True)
        # The contact pass is tied only to the footprint on the floor. The vehicle itself
        # is always drawn from triangles, including when the camera moves below the floor.
        screen=bpy.data.materials["22 · Centre display"].node_tree.nodes["Cockpit UI"].image.copy()
        screen.scale(400,225)
        picture=work/'screen.jpg'
        screen.file_format='JPEG'
        screen.filepath_raw=str(picture)
        screen.save()
        encoded=lambda path:base64.b64encode(path.read_bytes()).decode('ascii')
        result=dict(environment=encoded(output_hdr),shadow=encoded(shadow),screen=encoded(picture),
                    floorSize=[7.2,7.2*384/640],lights=lights)
    output.mkdir(parents=True,exist_ok=True)
    target=output/'studio.js'
    temp=target.with_suffix('.part')
    temp.write_text('P7OrbitAsset("vehicle-studio",'+json.dumps(result,separators=(',',':'))+');\n',
                    encoding='ascii',newline='\n')
    temp.replace(target)
    print("Studio contains",len(lights),"rectangular lights,",target.stat().st_size,"bytes",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=HERE.parent/"cockpit/assets/vehicle")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    pack(args.output)
