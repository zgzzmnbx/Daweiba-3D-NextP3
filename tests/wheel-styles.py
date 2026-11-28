"""Verify both evaluated wheel sets in the editable Blender scene."""
import bpy
from mathutils import Vector
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'model'))
import wheels
scene=bpy.context.scene
vehicle=bpy.data.collections['P7 · E29']
assert '轮毂样式' in scene, 'The editable model has no wheel selector'
for style in ('stock','cross','stock'):
    wheels.select_style(scene,style)
    graph=bpy.context.evaluated_depsgraph_get()
    visible=[o for o in vehicle.all_objects if not o.evaluated_get(graph).hide_render]
    faces=[o for o in visible if 'porcelain cross face' in o.name]
    forks=[o for o in visible if 'milled fork edge' in o.name]
    assert len(faces)==(16 if style=='cross' else 0),len(faces)
    assert len(forks)==(0 if style=='cross' else 32),len(forks)
    assert len([o for o in visible if 'ochre caliper' in o.name])==4
    if faces:
        for corner in ('Front left','Front right','Rear left','Rear right'):
            group=[o for o in faces if o.name.startswith(corner)]
            assert len(group)==4
            centres=[sum((v.co for v in o.data.vertices),Vector())/len(o.data.vertices) for o in group]
            cx=sum(v.x for v in centres)/4;cz=sum(v.z for v in centres)/4
            assert {(v.x>cx,v.z>cz) for v in centres}=={(0,0),(1,0),(0,1),(1,1)}
            assert all(min(o.data.materials[0].diffuse_color[:3])>.60 for o in group)
print('All four corners have independent stock forks and four diagonal white blades; brakes remain visible.')
