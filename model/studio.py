"""Render a consistent, transparent turntable from the saved editable scene."""
import argparse
from math import cos, radians, sin
from pathlib import Path
import sys
import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'model'))
from finishes import DEFAULT, MATERIAL, PAINTS, apply_paint, enable_variants
FRAME_COUNT=36
ORBIT_TARGET=(-.07,0,.69)
ORBIT_RADIUS=15.35
ORBIT_RISE=.35
ORBIT_LENS=95
ORBIT_START=-40


def configure(scene):
    scene.render.engine='CYCLES'
    scene.cycles.samples=24
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=6
    scene.cycles.transparent_max_bounces=4
    scene.render.film_transparent=True
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG'
    scene.render.image_settings.color_mode='RGBA'
    scene.render.image_settings.color_depth='8'
    scene.view_settings.view_transform='AgX'
    scene.view_settings.exposure=0


def enable_gpu(scene):
    prefs=bpy.context.preferences.addons['cycles'].preferences
    for backend in ('OPTIX','CUDA','HIP','METAL','ONEAPI'):
        try:
            prefs.compute_device_type=backend
            prefs.refresh_devices()
            available=[d for d in prefs.devices if d.type==backend]
            if available:
                for device in prefs.devices:
                    device.use=(device.type==backend)
                scene.cycles.device='GPU'
                print("Render device:",backend,available[0].name,flush=True)
                return
        except (RuntimeError,TypeError):
            continue
    scene.cycles.device='CPU'


def pose(scene,frame):
    angle=radians(ORBIT_START+frame*360/FRAME_COUNT)
    target=Vector(ORBIT_TARGET)
    camera=scene.camera
    camera.location=target+Vector((ORBIT_RADIUS*sin(angle),-ORBIT_RADIUS*cos(angle),ORBIT_RISE))
    camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.type='PERSP'
    camera.data.lens=ORBIT_LENS
    camera.data.clip_start=.05


def lighting(on):
    for name,strength,bright,dark in (("17 · DRL | daylight",4.0,(.77,.88,1.0),(.13,.16,.18)),
                                      ("18 · Matrix elements",1.5,(.49,.64,.79),(.09,.10,.11)),
                                      ("19 · Tail light | ruby",1.85,(.86,.006,.009),(.16,.007,.012))):
        shader=bpy.data.materials[name].node_tree.nodes['Principled BSDF']
        shader.inputs["Base Color"].default_value=(*(bright if on else dark),1)
        shader.inputs["Emission Strength"].default_value=strength if on else 0


def main(args):
    opts=argparse.ArgumentParser()
    opts.add_argument('--orbit',action='store_true')
    opts.add_argument('--angles',default='0,4,9')
    opts.add_argument('--off',action='store_true')
    opts.add_argument('--paint',choices=PAINTS,default=DEFAULT)
    opts.add_argument('--all-paints',action='store_true',help="Render every paint in both lighting states")
    opts.add_argument('--quick',action='store_true')
    opts.add_argument('--output',type=Path,help="Directory for this geometry revision's source PNGs")
    opts.add_argument('--export',action='store_true')
    opts.add_argument('--pack-display',action='store_true')
    opts.add_argument('--wheels',choices=('stock','cross'),default='stock')
    ns=opts.parse_args(args)
    scene=bpy.context.scene
    if '轮毂样式' in scene:
        from wheels import select_style
        select_style(scene,ns.wheels)
    if ns.pack_display:
        enable_variants()
        sys.path.insert(0,str(ROOT/'model'))
        from build import add_reference,apply_screen
        add_reference()
        apply_screen(ROOT/'cockpit'/'preview.png')
        bpy.context.preferences.filepaths.save_version=0
        bpy.ops.wm.save_as_mainfile(filepath=bpy.data.filepath,compress=True)
        return
    if ns.export:
        enable_variants()
        glazing={'02 · Solar glazing | smoke':.52,'03 · Side glazing | smoked graphite':.64,
                 '04 · Panoramic roof | dark blue':.85,'26 · Hatch privacy glazing':.80}
        for key,alpha in glazing.items():
            tree=bpy.data.materials[key].node_tree
            bs=tree.nodes['Principled BSDF']
            bs.inputs['Alpha'].default_value=alpha
            tree.links.new(bs.outputs[0],tree.nodes['Material Output'].inputs[0])
        bpy.ops.object.select_all(action='DESELECT')
        graph=bpy.context.evaluated_depsgraph_get()
        for obj in bpy.data.collections['P7 · E29'].all_objects:
            if not obj.evaluated_get(graph).hide_render: obj.select_set(True)
        output='P7-E29.glb' if ns.wheels=='stock' else 'P7-E29-白色十字.glb'
        bpy.ops.export_scene.gltf(filepath=str(ROOT/'model'/output),
            use_selection=True,export_format='GLB',export_apply=True,
            export_yup=True,export_cameras=False,export_lights=False)
        return
    configure(scene)
    enable_gpu(scene)
    scene.render.resolution_x=1120
    scene.render.resolution_y=510
    if ns.quick:
        scene.render.resolution_percentage=65
        scene.cycles.samples=9
    else:
        scene.cycles.samples=22
    scene.render.use_persistent_data=True
    base=ns.output.resolve() if ns.output else ROOT/'Codex-Temp'/('paint-proof' if ns.quick else 'paint-turntable')
    frames=range(FRAME_COUNT) if ns.orbit else [int(n) for n in ns.angles.split(',')]
    for paint_key in (PAINTS if ns.all_paints else [ns.paint]):
        apply_paint(bpy.data.materials[MATERIAL],paint_key)
        for lights in ((True,False) if ns.all_paints else [not ns.off]):
            lighting(lights)
            folder=base/paint_key/('on' if lights else 'off')
            folder.mkdir(parents=True,exist_ok=True)
            for i in frames:
                pose(scene,i)
                scene.render.filepath=str(folder/f'{i:02d}.png')
                bpy.ops.render.render(write_still=True)
                print("Rendered",paint_key,folder.name,i,flush=True)


if __name__=='__main__':
    main(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
