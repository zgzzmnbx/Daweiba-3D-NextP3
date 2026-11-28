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
        'rubber':('07 · Carbon black rubber',(.009,.010,.012),.01,.55),
        'tirelip':('08 · Raised tire lettering compound',(.015,.017,.018),.02,.46),
        'mirror':('09 · Silvered mirror',(.68,.73,.76),.98,.08),
        'alloy':('10 · Diamond cut alloy',(.73,.78,.81),.76,.21),
        'rimdark':('11 · Forged wheel | anthracite',(.011,.013,.015),.75,.235,.25),
        'rotor':('12 · Grey cast iron',(.050,.052,.055),.69,.44),
        'brushed':('13 · Brushed steel',(.20,.214,.23),.78,.40),
        'caliper':('14 · Performance orange',(.63,.081,.012),.47,.28,.30),
        'blackchrome':('15 · Black chrome',(.020,.025,.033),.49,.27,.15),
        'lampglass':('16 · Optical smoked lens',(.005,.009,.015),.12,.24,.10),
        'drl':('17 · DRL | daylight',(.77,.88,1.0),.13,.16,.2,4.0),
        'lowbeam':('18 · Matrix elements',(.49,.64,.79),.21,.17,.1,1.5),
        'tail':('19 · Tail light | ruby',(.86,.006,.009),.14,.20,.23,1.85),
        'badge':('20 · Brushed bright emblem',(.89,.90,.92),.79,.19,.2,.18),
        'leather':('21 · Cabin | mineral grey',(.11,.128,.15),.04,.43),
        'screen':('22 · Centre display',(.018,.021,.034),.0,.36),
        'frit':('23 · Glazing | enamel frit',(.0028,.0036,.0045),.03,.26),
        'wheelwhite':('Wheel | pearl white machined face',(.82,.84,.86),.27,.25,.30),
        'wheelroot':('Wheel | silver root facets',(.48,.50,.53),.42,.31),
        'ruby':('24 · Taillamp | passive ruby lens',(.143,.0035,.006),.38,.19,.45),
        'gunmetal':('25 · Tailgate | dark titanium',(.058,.065,.072),.82,.24,.18),
        'hatchglass':('26 · Hatch privacy glazing',(.007,.013,.020),.02,.19),
    }.items()}
    apply_paint(mats['paint'],DEFAULT)
    mats['rubber'].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.24
    mats['frit'].node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=.065
    for key,transparency in (('glass',.44),('sideglass',.31),('roofglass',.13),('hatchglass',.16)):
        tree=mats[key].node_tree
        bs=tree.nodes['Principled BSDF']
        raked=key in ('glass','hatchglass')
        bs.inputs['Base Color'].default_value=(.012,.021,.031,1) if raked else (.006,.010,.014,1)
        bs.inputs['Metallic'].default_value=0
        bs.inputs['Roughness'].default_value=.085 if raked else .19
        bs.inputs['Specular IOR Level'].default_value=.5 if raked else .32
        bs.inputs['IOR'].default_value=1.49
        bs.inputs['Coat Weight'].default_value=0
        # A one-sided laminate passes a tinted view of the cabin. The dielectric
        # lobe still reflects the environment strongly at grazing angles.
        clear=tree.nodes.new('ShaderNodeBsdfTransparent')
        clear.inputs[0].default_value=(.57,.65,.72,1)
        facing=tree.nodes.new('ShaderNodeLayerWeight')
        tint=tree.nodes.new('ShaderNodeValToRGB')
        tint.color_ramp.elements[0].color=(.003,.007,.012,1)
        tint.color_ramp.elements[1].color=(.014,.027,.044,1)
        tree.links.new(facing.outputs['Facing'],tint.inputs[0])
        laminate=tree.nodes.new('ShaderNodeEmission')
        tree.links.new(tint.outputs['Color'],laminate.inputs[0])
        reflection=tree.nodes.new('ShaderNodeMixShader')
        reflection.inputs[0].default_value=.66 if raked else .15
        tree.links.new(laminate.outputs[0],reflection.inputs[1])
        tree.links.new(bs.outputs[0],reflection.inputs[2])
        mix=tree.nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value=transparency
        tree.links.new(reflection.outputs[0],mix.inputs[1])
        tree.links.new(clear.outputs[0],mix.inputs[2])
        tree.links.new(mix.outputs[0],tree.nodes['Material Output'].inputs['Surface'])
    return mats


def plates(m,g):
    for side,name in ((-1,"Front"),(1,"Rear")):
        face=body.end_point(body.FRONT if side<0 else body.REAR,0,.72)
        x=face[0]-.025 if side<0 else body.rear_at(0,.370,.021)[0]
        z=face[2] if side<0 else .370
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


def add_photo_cameras():
    name="Reference | E29 photo cameras"
    if name in bpy.data.collections:
        return
    group=collection(name,bpy.context.scene.collection)
    # Fitted to the two visible rim ellipses in each 904 x 508 factory image.
    views=(
        ('front-quarter',(-3.895429,5.179799,3.212417),(1.200961,-.009640,-2.493049),
         28.972322,(-.016216,-.010036)),
        ('rear-quarter',(7.219997,-11.180093,4.866985),(1.267339,-.012521,.577331),
         55.548054,(-.040807,-.001197)),
    )
    for view,position,angles,lens,shift in views:
        data=bpy.data.cameras.new("Factory photo | "+view)
        data.sensor_fit='HORIZONTAL'
        data.lens=lens
        data.shift_x,data.shift_y=shift
        data.display_size=.12
        photo=bpy.data.images.load(str(HERE.parent/'reference'/(view+'.png')),check_existing=True)
        photo.pack()
        background=data.background_images.new()
        background.image=photo
        background.alpha=.45
        background.display_depth='FRONT'
        data.show_background_images=True
        camera=bpy.data.objects.new("Camera | E29 "+view, data)
        group.objects.link(camera)
        camera.location=position
        camera.rotation_euler=angles
        camera["reference_pixels"]=[904,508]


def add_reference():
    add_photo_cameras()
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
    rotation.inputs['Rotation'].default_value.z=radians(40)
    world.node_tree.links.new(coords.outputs['Generated'],rotation.inputs['Vector'])
    world.node_tree.links.new(rotation.outputs['Vector'],tex.inputs['Vector'])
    # A gradient cyclorama produces a broad horizon reflection across the door
    # skins. A small amount of the captured studio supplies local variation.
    tree=world.node_tree
    axes=tree.nodes.new('ShaderNodeSeparateXYZ')
    tree.links.new(coords.outputs['Generated'],axes.inputs[0])
    remap=tree.nodes.new('ShaderNodeMath');remap.operation='MULTIPLY_ADD'
    remap.inputs[1].default_value=.5;remap.inputs[2].default_value=.5
    tree.links.new(axes.outputs['Z'],remap.inputs[0])
    sky=tree.nodes.new('ShaderNodeValToRGB')
    sky.color_ramp.interpolation='EASE'
    levels=[(0,(.008,.010,.014)),(.39,(.022,.027,.034)),(.48,(.070,.082,.095)),
            (.565,(.85,.91,.98)),(.68,(.23,.28,.35)),(.85,(.42,.49,.59)),(1,(.68,.75,.82))]
    for i,(where,rgb) in enumerate(levels):
        stop=sky.color_ramp.elements[0] if i==0 else sky.color_ramp.elements[-1] if i==len(levels)-1 else sky.color_ramp.elements.new(where)
        stop.position=where;stop.color=(*rgb,1)
    tree.links.new(remap.outputs[0],sky.inputs[0])
    room=tree.nodes.new('ShaderNodeMixRGB')
    room.inputs[0].default_value=.15
    tree.links.new(sky.outputs['Color'],room.inputs[1])
    tree.links.new(tex.outputs['Color'],room.inputs[2])
    tree.links.new(room.outputs[0],surface.inputs[0])
    surface.inputs[1].default_value=.85
    scene.world=world
    ground=mesh("Contact shadow catcher",[(-100,-100,-.001),(100,-100,-.001),(100,100,-.001),(-100,100,-.001)],
                [(0,1,2,3)],material("Studio grey",(.20,.20,.20),0,.50),group,False)
    ground.is_shadow_catcher=True
    ground.visible_glossy=False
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
    softbox("01 | key sweep",(-1.6,-3.8,4.9),(0,0,.7),260,7.5,2.1,(.93,.96,1))
    softbox("02 | overhead ribbon",(.1,1.1,5.4),(0,0,.2),245,6.4,2.6,(1,.98,.95))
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
    sc['version']="0.4.0"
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
