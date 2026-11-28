"""Build the editable P7 and its studio using Blender's bundled Python.

blender -b -P model/build.py
blender -b model/P7-E29.blend -P model/studio.py -- --orbit
"""
import sys
from math import cos, pi, radians, sin
from pathlib import Path
import bpy
from mathutils import Matrix, Vector

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
import body
import wheels
from finishes import DEFAULT, MATERIAL, PAINTS, add_variants, apply_paint
from geometry import aim, box, collection, line, material, mesh, patch, points


def materials():
    mats = {key:material(*values) for key,values in {
        'paint':(MATERIAL,PAINTS[DEFAULT][1]),
        'glass':('02 · Solar glazing | smoke',(.017,.030,.048),.34,.210,.11),
        'sideglass':('03 · Side glazing | smoked graphite',(.014,.024,.037),.30,.185,.11),
        'roofglass':('04 · Panoramic roof | dark blue',(.012,.023,.039),.30,.210,.10),
        'trim':('05 · Satin graphite',(.014,.018,.024),.58,.270,.22),
        'gap':('06 · Panel lines and seals',(.005,.007,.010),.18,.38),
        'rubber':('07 · Carbon black rubber',(.018,.021,.025),.04,.53),
        'tirelip':('08 · Raised tire lettering compound',(.027,.032,.039),.09,.41),
        'mirror':('09 · Silvered mirror',(.68,.73,.76),.98,.08),
        'alloy':('10 · Diamond cut alloy',(.63,.69,.73),.91,.22),
        'rimdark':('11 · Forged wheel | anthracite',(.058,.068,.085),.83,.23,.25),
        'rotor':('12 · Grey cast iron',(.083,.09,.10),.68,.47),
        'brushed':('13 · Brushed steel',(.20,.214,.23),.78,.40),
        'caliper':('14 · Ceramic ochre',(.55,.122,.027),.42,.31,.30),
        'blackchrome':('15 · Black chrome',(.020,.025,.033),.49,.27,.15),
        'lampglass':('16 · Optical smoked lens',(.005,.009,.015),.12,.24,.10),
        'drl':('17 · DRL | daylight',(.77,.88,1.0),.13,.16,.2,4.0),
        'lowbeam':('18 · Matrix elements',(.49,.64,.79),.21,.17,.1,1.5),
        'tail':('19 · Tail light | ruby',(.86,.006,.009),.14,.20,.23,1.85),
        'badge':('20 · Brushed bright emblem',(.89,.90,.92),.79,.19,.2,.18),
        'leather':('21 · Cabin | mineral grey',(.11,.128,.15),.04,.43),
        'screen':('22 · Centre display',(.018,.021,.034),.0,.36),
        'frit':('23 · Glazing | enamel frit',(.010,.015,.021),0,.64),
        'ruby':('24 · Taillamp | passive ruby lens',(.143,.0035,.006),.38,.19,.45),
        'gunmetal':('25 · Tailgate | dark titanium',(.058,.065,.072),.82,.24,.18),
    }.items()}
    apply_paint(mats['paint'],DEFAULT)
    frit=mats['frit'].node_tree
    enamel=frit.nodes.new('ShaderNodeEmission')
    enamel.inputs[0].default_value=(.010,.015,.021,1)
    frit.links.new(enamel.outputs[0],frit.nodes['Material Output'].inputs[0])
    for key in ('glass','sideglass','roofglass'):
        bs=mats[key].node_tree.nodes['Principled BSDF']
        bs.inputs['Metallic'].default_value=.04
        bs.inputs['Roughness'].default_value=.23
        bs.inputs['Specular IOR Level'].default_value=.14
        bs.inputs['IOR'].default_value=1.13
        bs.inputs['Coat Weight'].default_value=0
        bs.inputs['Transmission Weight'].default_value=0
        bs.inputs['Alpha'].default_value=.90 if key=='roofglass' else .78
        bs.inputs['Specular Tint'].default_value=(.12,.16,.21,1)
        # Balance the reflection of the overhead strip with the laminated glass tint.
        tree=mats[key].node_tree
        smoke=tree.nodes.new('ShaderNodeEmission')
        smoke.inputs['Color'].default_value=(.007,.013,.022,1)
        transparent=tree.nodes.new('ShaderNodeBsdfTransparent')
        layer=tree.nodes.new('ShaderNodeMixShader')
        layer.inputs[0].default_value=.19 if key!='roofglass' else .07
        tree.links.new(smoke.outputs[0],layer.inputs[1])
        tree.links.new(transparent.outputs[0],layer.inputs[2])
        finish=tree.nodes.new('ShaderNodeMixShader')
        finish.inputs[0].default_value=.19
        tree.links.new(layer.outputs[0],finish.inputs[1])
        tree.links.new(bs.outputs[0],finish.inputs[2])
        tree.links.new(finish.outputs[0],tree.nodes.get('Material Output').inputs[0])
    return mats


def plates(m,g):
    for side,name in ((-1,"Front"),(1,"Rear")):
        face=body.end_point(body.FRONT if side<0 else body.REAR,0,.72)
        x=face[0]-.045 if side<0 else body.rear_at(0,.346,.021)[0]
        z=face[2] if side<0 else .346
        if side<0:
            for y in (-.125,.125):
                box("Front | floating plate support",(x+.027,y,z),(.067,.018,.027),m['trim'],g,.005)
        w,h=(.414,.105) if side<0 else (.483,.142)
        box(name+" | plate mount",(x,0,z),(.036,w,h),m['gap'],g,.012)
        box(name+" | plate",(x+side*.021,0,z),(.010,w-.018,h-.012),m['trim'],g,.004)
        data=bpy.data.curves.new(name+" P7",'FONT')
        data.body="THE NEXT  P7"
        data.align_x='CENTER'
        data.align_y='CENTER'
        data.size=.051
        data.shear=.22
        data.extrude=.0002
        text=bpy.data.objects.new(name+" | P7 plate lettering",data)
        g.objects.link(text)
        text.location=(x+side*.027,0,z+.001)
        text.rotation_euler=Matrix(((0,0,side),(side,0,0),(0,1,0))).to_euler()
        data.materials.append(m['badge'])


def cockpit(m,g):
    box("Cabin floor",(0,0,.319),(3.04,1.55,.08),m['rubber'],g,.035)
    for s in (-1,1):
        cy=s*.39
        box("Front seat | base",(.08,cy,.441),(.49,.43,.14),m['leather'],g,.065)
        back=box("Front seat | backrest",(.285,cy,.72),(.15,.425,.53),m['leather'],g,.067)
        back.rotation_euler.y=.14
        box("Front seat | headrest",(.328,cy,1.039),(.13,.237,.18),m['leather'],g,.058)
    box("Rear bench",(.97,0,.53),(.48,1.35,.15),m['leather'],g,.069)
    box("Rear seat back",(1.23,0,.72),(.15,1.34,.48),m['leather'],g,.07)
    box("Instrument panel",(-.63,0,.788),(.31,1.58,.16),m['trim'],g,.059)
    box("Floating console",(-.12,0,.531),(.84,.24,.13),m['leather'],g,.053)
    def wheel(t):
        a=2*pi*t
        return (-.385-.041*cos(a),-.395+.173*sin(a),.875+.153*cos(a))
    line("Steering wheel",points(wheel,120)[:-1],.018,m['rubber'],g,True)
    box("Steering hub",(-.379,-.395,.868),(.064,.133,.084),m['leather'],g,.027)
    for a in (pi/2,pi,3*pi/2):
        line("Steering spoke",[(-.38,-.395,.871),wheel(a/(2*pi))],.012,m['trim'],g)
    # 15.6-inch diagonal at 16:9. A separate UV-mapped object takes the real UI capture.
    w,h=.34535,.19426
    center=Vector((-.493,.035,.938))
    across,up=Vector((0,1,0)),Vector((-.12,0,.99277)).normalized()
    normal=across.cross(up)
    mounting=box("15.6 in | centre display housing",center-normal*.006,(.018,w+.012,h+.012),m['trim'],g,.008)
    mounting.rotation_euler.y=-.1203
    verts=[center+normal*.004+across*u*w/2+up*v*h/2 for u,v in ((-1,-1),(1,-1),(1,1),(-1,1))]
    screen=mesh("15.6 in | centre display pixels",verts,[(0,1,2,3)],m['screen'],g,False)
    uv=screen.data.uv_layers.new(name='Screen UV')
    for loop,coord in zip(screen.data.polygons[0].loop_indices,((0,0),(1,0),(1,1),(0,1))):
        uv.data[loop].uv=coord
    screen["diagonal_inches"]=15.6
    preview=HERE.parent/'cockpit'/'preview.png'
    if preview.is_file():
        apply_screen(preview)


def apply_screen(path):
    mat=bpy.data.materials["22 · Centre display"]
    nt=mat.node_tree
    old=nt.nodes.get("Cockpit UI")
    if old:
        previous=old.image
        nt.nodes.remove(old)
        if previous and previous.users==0:
            bpy.data.images.remove(previous)
    tex=nt.nodes.new('ShaderNodeTexImage')
    tex.name="Cockpit UI"
    tex.image=bpy.data.images.load(str(path),check_existing=False)
    tex.image.pack()
    bs=nt.nodes.get("Principled BSDF")
    nt.links.new(tex.outputs['Color'],bs.inputs['Base Color'])
    nt.links.new(tex.outputs['Color'],bs.inputs['Emission Color'])
    bs.inputs['Emission Strength'].default_value=.8


def add_reference():
    name="Reference | E29 right side"
    if bpy.data.collections.get(name):
        return
    group=collection(name,bpy.context.scene.collection)
    photo=bpy.data.images.load(str(HERE.parent/'reference'/'side-aligned.jpg'))
    photo.pack()
    guide=bpy.data.objects.new("Factory side photo | aligned at both axle centres",None)
    group.objects.link(guide)
    guide.empty_display_type='IMAGE'
    guide.data=photo
    metres_per_pixel=(body.AXLES[1]-body.AXLES[0])/(1064-265)
    guide.empty_display_size=1350*metres_per_pixel
    guide.rotation_euler=(pi/2,0,pi)
    guide.location=(body.AXLES[0]+(1064-675)*metres_per_pixel,-1.30,
                    body.WHEEL_Z+(327-219)*metres_per_pixel)
    guide.color=(1,1,1,.55)
    guide.use_empty_image_alpha=True
    guide.empty_image_depth='BACK'
    guide.show_empty_image_perspective=False
    group.hide_viewport=True
    group.hide_render=True


def studio(group):
    from studio import configure, pose
    scene=bpy.context.scene
    world=bpy.data.worlds.new("Neutral cyclorama")
    world.use_nodes=True
    surface=world.node_tree.nodes['Background']
    tex=world.node_tree.nodes.new('ShaderNodeTexEnvironment')
    tex.image=bpy.data.images.load(str(HERE/'studio-small-09.hdr'))
    tex.image.pack()
    coords=world.node_tree.nodes.new('ShaderNodeTexCoord')
    rotation=world.node_tree.nodes.new('ShaderNodeMapping')
    rotation.inputs['Rotation'].default_value.z=radians(63)
    world.node_tree.links.new(coords.outputs['Generated'],rotation.inputs['Vector'])
    world.node_tree.links.new(rotation.outputs['Vector'],tex.inputs['Vector'])
    world.node_tree.links.new(tex.outputs['Color'],surface.inputs[0])
    surface.inputs[1].default_value=.56
    scene.world=world
    ground=mesh("Contact shadow catcher",[(-100,-100,-.001),(100,-100,-.001),(100,100,-.001),(-100,100,-.001)],
                [(0,1,2,3)],material("Studio grey",(.20,.20,.20),0,.50),group,False)
    ground.is_shadow_catcher=True
    flag=material("Studio | negative fill",(.005,.006,.008),0,.95)
    for sign in (-1,1):
        y=sign*4.10
        card=mesh("Side reflection flag", [(-5,y,-.35),(5,y,-.35),(5,y,1.27),(-5,y,1.62)],
                  [(0,1,2,3)],flag,group,False)
        card.visible_camera=False
        card.visible_shadow=False
        card.visible_diffuse=False
        card.visible_transmission=False
    def softbox(name,position,target,energy,length,width,color):
        lamp=bpy.data.lights.new(name,'AREA')
        lamp.shape='RECTANGLE'
        lamp.size=length
        lamp.size_y=width
        lamp.energy=energy
        lamp.color=color
        obj=bpy.data.objects.new(name,lamp)
        group.objects.link(obj)
        obj.location=position
        aim(obj,target)
    softbox("01 | key sweep",(-1.6,-3.8,4.9),(0,0,.7),300,7.5,2.4,(.86,.91,1))
    softbox("02 | overhead ribbon",(.1,1.1,5.4),(0,0,.2),290,6.4,2.5,(1,.96,.92))
    softbox("03 | rear edge",(2.2,3.2,3.4),(.5,0,.7),510,5.1,.88,(.71,.78,1))
    softbox("04 | nose card",(-5,1.0,2.3),(-1.5,0,.5),190,3.0,1.5,(1,.92,.84))
    softbox("05 | low side strip",(1,-4.9,.98),(.5,0,.62),48,4.8,.28,(.82,.86,1))
    cam_data=bpy.data.cameras.new("Exterior lens")
    cam=bpy.data.objects.new("Camera | studio exterior",cam_data)
    group.objects.link(cam)
    scene.camera=cam
    pose(scene,0)
    cp=bpy.data.cameras.new("Centre screen lens")
    cp.lens=39
    cp.clip_start=.015
    cabin_cam=bpy.data.objects.new("Camera | centre display",cp)
    group.objects.link(cabin_cam)
    cabin_cam.location=(.105,-.24,1.175)
    aim(cabin_cam,(-.51,-.003,.934))
    configure(scene)
    scene.render.resolution_x=1280
    scene.render.resolution_y=600
    # Keep studio objects out of the modeling viewport while preserving renders.
    for obj in group.objects:
        if obj.type!='CAMERA':
            obj.hide_set(True)
        else:
            obj.data.display_size=.12
    return cam


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.unit_settings.system='METRIC'
    sc.unit_settings.length_unit='METERS'
    sc['vehicle']="XPENG P7 / E29 · 820 · independent exterior study"
    sc['reference_mm']="5017 × 1970 × 1427, wheelbase 3008; width excludes mirrors"
    sc['version']="0.2.0"
    sc['exterior_paint']=PAINTS[DEFAULT][0]
    vehicle=collection("P7 · E29",sc.collection)
    names={'body':'01 | Exterior panels','glass':'02 | Glass and pillars',
           'trim':'03 | Exterior details','lights':'04 | Lighting','wheels':'05 | Wheels',
           'cabin':'06 | Cabin and display'}
    groups={k:collection(v,vehicle) for k,v in names.items()}
    m=materials()
    body.build(groups,m)
    wheels.build(groups['wheels'],m)
    plates(m,groups['trim'])
    cockpit(m,groups['cabin'])
    add_variants(vehicle,m['paint'])
    add_reference()
    cam=studio(collection("Studio",sc.collection))
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active
            space.region_3d.view_distance=6.9
            space.region_3d.view_location=(0,0,.70)
            space.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
            space.overlay.show_overlays=False
            space.shading.type='MATERIAL'
            space.shading.studio_light='studio.exr'
            space.shading.studiolight_rotate_z=radians(35)
            space.shading.color_type='MATERIAL'
            space.shading.light='STUDIO'
            space.shading.show_cavity=True
            space.shading.cavity_type='WORLD'
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(HERE/'P7-E29.blend'),compress=True)
    print("Built",len(vehicle.all_objects),"vehicle objects")


if __name__=="__main__":
    main()
