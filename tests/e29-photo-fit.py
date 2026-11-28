"""Check the projected positions of visible E29 features in the two factory photographs.

blender -b model/P7-E29.blend --python-exit-code 1 -P tests/e29-photo-fit.py
"""
from math import dist

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def glass_corner(name, near_side):
    obj = bpy.data.objects[name]
    mesh = obj.data
    adjacent = [0] * len(mesh.vertices)
    for face in mesh.polygons:
        for index in face.vertices:
            adjacent[index] += 1
    corners = [obj.matrix_world @ v.co for v in mesh.vertices if adjacent[v.index] == 1]
    assert len(corners) == 4, (name, len(corners))
    aft = sorted(corners, key=lambda p: p.x)[-2:]
    return max(aft, key=lambda p: near_side * p.y)


def lamp_tip(name, near_side):
    obj = bpy.data.objects[name]
    coords = [obj.matrix_world @ v.co for v in obj.data.vertices]
    furthest = max(near_side * p.y for p in coords)
    tip = [p for p in coords if near_side * p.y >= furthest - .0006]
    return sum(tip, Vector()) / len(tip)


def check(view, landmarks):
    scene = bpy.context.scene
    camera = bpy.data.objects["Camera | E29 " + view]
    width, height = camera["reference_pixels"]
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    bpy.context.view_layer.update()
    for label, point, target, tolerance in landmarks:
        uv = world_to_camera_view(scene, camera, point)
        screen = (width * uv.x, height * (1 - uv.y))
        error = dist(screen, target)
        print(f"{view:13s} {label:20s} {screen[0]:6.1f}, {screen[1]:6.1f}   error {error:4.1f} px")
        assert error <= tolerance, (view, label, error, tolerance)


# Pixel positions on the original 904 x 508 images. Tolerances allow for
# the finite width of the luminous strip and the hand-picked glass corners.
check("front-quarter", [
    ("DRL end", lamp_tip("Front | light signature", 1), (644, 356), 6),
    ("windshield header", glass_corner("Windshield", 1), (438, 202), 6),
])
check("rear-quarter", [
    ("hatch glass corner", glass_corner("Hatch glass", -1), (665, 284.5), 11),
    ("tail lamp end", lamp_tip("Rear | light signature", -1), (691.5, 304.5), 15),
])
