"""Pack the full, evaluated Blender vehicle for the real-time cockpit, including both wheels."""
import argparse
import base64
from collections import defaultdict
import json
from math import cos, pi, sin, sqrt
from pathlib import Path
import sys
import zlib

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from finishes import MATERIAL, PAINTS
from pack_live_studio import studio_lights
from studio import ORBIT_LENS, ORBIT_RADIUS, ORBIT_RISE, ORBIT_START, ORBIT_TARGET, lighting
from wheels import select_style

TO_WEB = np.array(((1, 0, 0), (0, 0, 1), (0, -1, 0)))
# The Blender laminate mixes a tinted transparent layer with a dielectric reflection.
GLASS = {"02 · Solar glazing | smoke": .44, "03 · Side glazing | smoked graphite": .31,
         "04 · Panoramic roof | dark blue": .13, "26 · Hatch privacy glazing": .16}
SCREEN = "22 · Centre display"
LAMPS = ("17 · DRL | daylight", "18 · Matrix elements", "19 · Tail light | ruby")


def values(collection, prop, components, dtype):
    data = np.empty(len(collection) * components, dtype=dtype)
    collection.foreach_get(prop, data)
    return data.reshape(-1, components)


def material_record(material):
    bs = material.node_tree.nodes.get("Principled BSDF")
    def factor(name):
        return float(bs.inputs[name].default_value)
    def rgb(name):
        return list(bs.inputs[name].default_value)[:3]
    return dict(color=rgb("Base Color"), metal=factor("Metallic"), rough=factor("Roughness"),
                coat=factor("Coat Weight"), coatRough=factor("Coat Roughness"), ior=factor("IOR"),
                specular=factor("Specular IOR Level"), emission=rgb("Emission Color"),
                strength=factor("Emission Strength"), opacity=1-.65*GLASS.get(material.name, 0))


def collect(style, materials):
    scene = bpy.context.scene
    select_style(scene, style)
    graph = bpy.context.evaluated_depsgraph_get()
    batches = defaultdict(list)
    hull_points, hull_faces = [], []
    glass_points, glass_faces, transmission = [], [], []
    glass_offset=0
    offset = objects = triangles = 0
    for obj in bpy.data.collections["P7 · E29"].all_objects:
        evaluated = obj.evaluated_get(graph)
        if evaluated.hide_render:
            continue
        mesh = evaluated.to_mesh()
        try:
            mesh.calc_loop_triangles()
            if not mesh.loop_triangles:
                continue
            objects += 1
            triangles += len(mesh.loop_triangles)
            world = np.array(evaluated.matrix_world)
            matrix = TO_WEB @ world[:3, :3]
            points = values(mesh.vertices, "co", 3, np.float32) @ matrix.T + TO_WEB @ world[:3, 3]
            loop_vertices = values(mesh.loops, "vertex_index", 1, np.int32).ravel()
            loops = values(mesh.loop_triangles, "loops", 3, np.int32)
            if np.linalg.det(matrix) < 0:
                loops = loops[:, [0, 2, 1]]
            material_ids = values(mesh.loop_triangles, "material_index", 1, np.int32).ravel()
            is_opaque = np.array([m.name not in GLASS for m in mesh.materials])
            solid = loop_vertices[loops[is_opaque[material_ids]]]
            glazing=~is_opaque[material_ids]
            if glazing.any():
                glass_points.append(points)
                glass_faces.append(loop_vertices[loops[glazing]]+glass_offset)
                glass_offset+=len(points)
                transmission.extend(GLASS[mesh.materials[i].name]*.65 for i in material_ids[glazing])
            if len(solid):
                hull_points.append(points)
                hull_faces.append(solid + offset)
                offset += len(points)
            group = obj.get("wheel_style", "both")
            if style == "cross" and group == "both":
                continue
            normals = values(mesh.corner_normals, "vector", 3, np.float32) @ np.linalg.inv(matrix)
            normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-10)
            positions = np.rint(points[loop_vertices] * 10000)
            if np.max(np.abs(positions)) > 32767:
                raise ValueError("Position range exceeded in "+obj.name)
            base = np.concatenate((positions, np.rint(normals*32767)), axis=1).astype("<i2")
            for mat_index in np.unique(material_ids):
                mat = mesh.materials[mat_index]
                materials.setdefault(mat.name, material_record(mat))
                corners = loops[material_ids == mat_index].ravel()
                attrs = base[corners]
                if mat.name == SCREEN:
                    uv = values(mesh.uv_layers.active.uv, "vector", 2, np.float32)[corners]
                    attrs = np.column_stack((attrs, np.rint(32767 * uv).astype("<i2")))
                # Keep glass panes separate so the renderer can depth-sort individual panes.
                pane = obj.name if mat.name in GLASS else ""
                batches[(group, mat.name, pane)].append(attrs)
        finally:
            evaluated.to_mesh_clear()
    hull = BVHTree.FromPolygons(np.concatenate(hull_points).tolist(), np.concatenate(hull_faces).tolist(),
                                all_triangles=True)
    windows=BVHTree.FromPolygons(np.concatenate(glass_points).tolist(),np.concatenate(glass_faces).tolist(),
                                 all_triangles=True)
    return batches, hull, windows, transmission, dict(objects=objects, triangles=triangles)


def local_occlusion(attributes,hull,windows,transmission,cabin):
    # Wheels use short cavity rays. A seat also needs the attenuation of the glazing
    # and the roof above it so the empty studio's environment cannot light it from inside.
    directions = []
    for i in range(14):
        r = sqrt((i+.5)/14)
        phi = i*pi*(3-sqrt(5))
        directions.append((r*cos(phi), r*sin(phi), sqrt(1-r*r)))
    packed = np.empty(len(attributes), dtype=np.uint8)
    for i, attr in enumerate(attributes):
        normal = Vector(tuple(attr[3:6] / 32767))
        origin = Vector(tuple(attr[:3] / 10000)) + normal*.002
        tangent = normal.cross(Vector((0, 1, 0) if abs(normal.y) < .9 else (1, 0, 0))).normalized()
        bitangent = normal.cross(tangent)
        visibility = 0.
        for x, y, z in directions:
            ray=tangent*x+bitangent*y+normal*z
            radius=3.2 if cabin else .26
            distance=hull.ray_cast(origin,ray,radius)[3]
            if cabin:
                face=windows.ray_cast(origin,ray,radius)[2]
                visibility+=(1 if face is None else transmission[face]) if distance is None else .015
            else:
                visibility+=1. if distance is None else min(1.,distance/radius)
        packed[i] = round(255*visibility/len(directions))
    return packed


def light_samples(scene):
    result=[]
    for light in studio_lights(scene):
        centre,up,forward=map(Vector,(light["position"],light["up"],light["forward"]))
        side=forward.cross(up).normalized()*light["width"]
        up=up.normalized()*light["height"]
        result.append([centre+side*x+up*y for x,y in ((0,0),(-.34,-.3),(.34,-.3),(-.34,.3),(.34,.3))])
    assert len(result)==5
    return result


def light_visibility(attributes,hull,windows,transmission,sources):
    # The static rig shares soft visibility weights, independent of paint, specular response and camera.
    packed=np.empty((len(attributes),len(sources)),dtype=np.uint8)
    for i,attr in enumerate(attributes):
        normal=Vector(tuple(attr[3:6]/32767))
        origin=Vector(tuple(attr[:3]/10000))+normal*.002
        for j,samples in enumerate(sources):
            visible=0.
            for point in samples:
                ray=point-origin
                distance=ray.length
                if hull.ray_cast(origin,ray,distance)[0] is None:
                    face=windows.ray_cast(origin,ray,distance)[2]
                    visible+=1 if face is None else transmission[face]
            packed[i,j]=round(255*visible/len(samples))
    return packed


def pack(output):
    scene = bpy.context.scene
    sources=light_samples(scene)
    lighting(True)
    materials, statistics, batches = {}, {}, []
    binary = bytearray()
    def append(array):
        binary.extend(bytes((-len(binary)) % 4))
        offset = len(binary)
        binary.extend(array.tobytes())
        return offset

    for style in ("stock", "cross"):
        groups,hull,windows,transmission,statistics[style]=collect(style,materials)
        for (wheel, name, pane), arrays in groups.items():
            unique, remap = np.unique(np.concatenate(arrays), axis=0, return_inverse=True)
            indices = remap.reshape(-1).astype("<u4" if len(unique)>65535 else "<u2")
            # Component-wise deltas reduce payload size and preserve split normals at sharp edges.
            delta = unique.T.copy()
            delta[:, 1:] = np.diff(unique.astype(np.int32),axis=0).T
            data = dict(wheel=wheel, material=name, count=len(unique), indices=len(indices),
                        vertex=append(delta), index=append(indices), uv=unique.shape[1]==8)
            if pane:
                data["pane"] = pane
            ao = (np.full(len(unique),255,dtype=np.uint8) if name in GLASS or name == SCREEN
                  else local_occlusion(unique,hull,windows,transmission,name.startswith("21 ·")))
            data["occlusion"] = append(ao)
            visibility=(np.full((len(unique),5),255,dtype=np.uint8) if name in GLASS else
                        light_visibility(unique,hull,windows,transmission,sources))
            data["keyLights"]=append(np.ascontiguousarray(visibility[:,:4]))
            data["fillLight"]=append(np.ascontiguousarray(visibility[:,4]))
            batches.append(data)
        print(style, statistics[style], flush=True)
    for style in statistics:
        assert sum(b["indices"]//3 for b in batches if b["wheel"] in ("both",style)) == statistics[style]["triangles"]
    lamps = {}
    for active, key in ((True,"on"),(False,"off")):
        lighting(active)
        lamps[key] = {}
        for name in LAMPS:
            p = material_record(bpy.data.materials[name])
            lamps[key][name] = {k:p[k] for k in ("color","emission","strength")}
    camera = dict(target=ORBIT_TARGET, radius=ORBIT_RADIUS, rise=ORBIT_RISE, start=ORBIT_START,
                  focalScale=2*ORBIT_LENS/scene.camera.data.sensor_width)
    result = dict(format=2, camera=camera, materials=materials, batches=batches, lamps=lamps,
                  paintMaterial=MATERIAL, paints={k:v[1:] for k,v in PAINTS.items()}, statistics=statistics,
                  buffer=base64.b64encode(zlib.compress(binary,7)).decode("ascii"))
    output.mkdir(parents=True,exist_ok=True)
    target = output/"model.js"
    temp = target.with_suffix(".part")
    temp.write_text('P7OrbitAsset("vehicle-model",'+json.dumps(result,separators=(',',':'))+');\n',
                    encoding="ascii",newline="\n")
    temp.replace(target)
    print("Full geometry", len(batches), "batches", target.stat().st_size, "bytes", flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,default=HERE.parent/"cockpit/assets/vehicle")
    args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    pack(args.output)
