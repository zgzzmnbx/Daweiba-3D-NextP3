"""Build a compact, position-only display mesh for reprojecting the Cycles turntable."""
import argparse
import base64
import json
import struct
import sys
import zlib
from pathlib import Path

import bpy
import bmesh
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'model'))
from studio import ORBIT_LENS, ORBIT_RADIUS, ORBIT_RISE, ORBIT_START, ORBIT_TARGET
from render_elevations import BEARINGS, ELEVATIONS


def build(output,style='stock'):
    if '轮毂样式' in bpy.context.scene:
        from wheels import select_style
        select_style(bpy.context.scene,style)
    graph = bpy.context.evaluated_depsgraph_get()
    points, faces, offset = [], [], 0
    for obj in bpy.data.collections["P7 · E29"].all_objects:
        evaluated = obj.evaluated_get(graph)
        if evaluated.hide_render: continue
        mesh = evaluated.to_mesh()
        if not mesh:
            continue
        try:
            mesh.calc_loop_triangles()
            if not mesh.loop_triangles:
                continue
            xyz = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
            tri = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
            mesh.vertices.foreach_get("co", xyz)
            mesh.loop_triangles.foreach_get("vertices", tri)
            transform = np.asarray(evaluated.matrix_world)
            points.append(xyz.reshape(-1, 3) @ transform[:3, :3].T + transform[:3, 3])
            faces.append(tri.reshape(-1, 3) + offset)
            offset += len(mesh.vertices)
        finally:
            evaluated.to_mesh_clear()
    merged = bpy.data.meshes.new("Orbit display geometry")
    merged.from_pydata(np.concatenate(points).tolist(), [], np.concatenate(faces).tolist())
    work = bmesh.new()
    work.from_mesh(merged)
    bmesh.ops.remove_doubles(work, verts=list(work.verts), dist=.00035)
    work.to_mesh(merged)
    work.free()
    obj = bpy.data.objects.new("Orbit display mesh", merged)
    bpy.context.scene.collection.objects.link(obj)
    simplify = obj.modifiers.new("Retain the silhouette", 'DECIMATE')
    simplify.ratio = .055
    bpy.context.view_layer.update()
    evaluated = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    mesh.calc_loop_triangles()
    xyz = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
    indices = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
    mesh.vertices.foreach_get("co", xyz)
    mesh.loop_triangles.foreach_get("vertices", indices)
    assert len(mesh.vertices) < 65536 and max(abs(xyz)) < 3, (len(mesh.vertices), max(abs(xyz)))
    # Adjacent coordinates and triangle indices compress well when grouped by axis.
    vertices, remap = np.unique(np.rint(xyz.reshape(-1,3) * 8192).astype("<i2"), axis=0, return_inverse=True)
    # This position-only proxy is drawn two-sided, so winding can be sorted for packing.
    triangles = np.sort(remap.reshape(-1)[indices].reshape(-1,3), axis=1)
    triangles = triangles[np.lexsort((triangles[:,2], triangles[:,1], triangles[:,0]))].copy()
    triangles[:,2] -= triangles[:,1]
    triangles[:,1] -= triangles[:,0]
    triangles[1:,0] = np.diff(triangles[:,0])
    deltas = vertices.copy()
    deltas[1:] = np.diff(vertices.astype(np.int32), axis=0)
    raw = (struct.pack("<II", len(vertices), len(triangles))
           + deltas.T.astype("<i2").tobytes()
           + triangles.T.astype("<u2").tobytes())
    # A grayscale PNG transports bytes losslessly through the native decoder, including
    # older car WebViews without DecompressionStream and pages opened from local files.
    width = 512
    height = (len(raw) + width - 1) // width
    padded = raw.ljust(width * height, b"\0")
    scanlines = b"".join(b"\0" + padded[i:i+width] for i in range(0, len(padded), width))
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind+data))
    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(scanlines, 9)) + chunk(b"IEND", b"")
    encoded = base64.b64encode(png).decode("ascii")
    output.mkdir(parents=True, exist_ok=True)
    camera=dict(radius=ORBIT_RADIUS,rise=ORBIT_RISE,target=ORBIT_TARGET,
                focalScale=2*ORBIT_LENS/bpy.context.scene.camera.data.sensor_width,start=ORBIT_START,
                elevations=ELEVATIONS,elevatedBearings=BEARINGS)
    rig=json.dumps(camera,separators=(',',':'))
    name="mesh" if style=="stock" else "mesh-cross"
    (output / (name+".js")).write_text(f'P7OrbitAsset("{name}","{encoded}",{rig});\n',encoding="ascii",newline="\n")
    print("Packed", len(vertices), "vertices,", len(triangles), "triangles,", len(encoded), "bytes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "cockpit/assets/turntable")
    parser.add_argument("--wheels", choices=("stock","cross"), default="stock")
    args = parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
    build(args.output,args.wheels)
