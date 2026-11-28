"""Small geometry primitives used by the E29 study. All coordinates are metres."""
from math import cos, pi, sin
import bpy
from mathutils import Vector


def collection(name, parent):
    group = bpy.data.collections.new(name)
    parent.children.link(group)
    return group


def material(name, rgb, metallic=0, roughness=.32, coat=0, glow=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb, 1)
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get("Principled BSDF")
    for key, value in {"Base Color": (*rgb, 1), "Metallic": metallic,
                       "Roughness": roughness, "Coat Weight": coat,
                       "Coat Roughness": .16, "Emission Color": (*rgb, 1),
                       "Emission Strength": glow}.items():
        bs.inputs[key].default_value = value
    return mat


def mesh(name, verts, faces, mat, group, smooth=True):
    data = bpy.data.meshes.new(name)
    data.from_pydata(verts, [], faces)
    data.materials.append(mat)
    data.update()
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    if smooth:
        for face in data.polygons:
            face.use_smooth = True
    return obj


def patch(name, fn, nx, ny, mat, group, flip=False, smooth=True):
    verts = [fn(i / nx, j / ny) for i in range(nx + 1) for j in range(ny + 1)]
    faces = []
    for i in range(nx):
        for j in range(ny):
            a = i * (ny + 1) + j
            quad = (a, a + ny + 1, a + ny + 2, a + 1)
            faces.append(quad[::-1] if flip else quad)
    return mesh(name, verts, faces, mat, group, smooth)


def line(name, pts, radius, mat, group, cyclic=False, resolution=3):
    data = bpy.data.curves.new(name, 'CURVE')
    data.dimensions = '3D'
    data.resolution_u = 1
    data.bevel_depth = radius
    data.bevel_resolution = resolution
    data.resolution_u = 1
    data.use_fill_caps = True
    spline = data.splines.new('POLY')
    spline.points.add(len(pts) - 1)
    for p, xyz in zip(spline.points, pts):
        p.co = (*xyz, 1)
    spline.use_cyclic_u = cyclic
    obj = bpy.data.objects.new(name, data)
    group.objects.link(obj)
    data.materials.append(mat)
    return obj


def points(fn, count=72):
    return [fn(i / count) for i in range(count + 1)]


def bevel(obj, width, segments=3):
    mod = obj.modifiers.new("Radiused edges", 'BEVEL')
    mod.width = width
    mod.segments = segments
    mod = obj.modifiers.new("Face normals", 'WEIGHTED_NORMAL')
    mod.keep_sharp = True
    return obj


def box(name, center, size, mat, group, radius=0):
    a, b, c = (v / 2 for v in size)
    verts = [(-a,-b,-c),(a,-b,-c),(a,b,-c),(-a,b,-c),
             (-a,-b,c),(a,-b,c),(a,b,c),(-a,b,c)]
    obj = mesh(name, verts, [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),
                             (2,3,7,6),(3,0,4,7)], mat, group, False)
    obj.location = center
    if radius:
        bevel(obj, radius, 4)
    return obj


def lerp(a, b, t):
    return a + (b - a) * t


def spline(knots, x):
    """Monotone cubic Hermite interpolation, with flat tangent at an extremum."""
    if x <= knots[0][0]:
        return knots[0][1]
    if x >= knots[-1][0]:
        return knots[-1][1]
    i = next(j for j in range(len(knots)-1) if knots[j+1][0] >= x)
    def slope(j):
        k = max(0, j-1)
        h = min(len(knots)-1, j+1)
        a = (knots[j][1]-knots[k][1])/(knots[j][0]-knots[k][0]) if k != j else None
        b = (knots[h][1]-knots[j][1])/(knots[h][0]-knots[j][0]) if h != j else None
        if a is None: return b
        if b is None: return a
        if a*b <= 0: return 0
        return 2*a*b/(a+b)
    x0,y0 = knots[i]
    x1,y1 = knots[i+1]
    h = x1-x0
    t = (x-x0)/h
    return lerp(y0,y1,t*t*(3-2*t)) + h*(slope(i)*t*(1-t)**2 - slope(i+1)*t*t*(1-t))


def wheel_lathe(name, center, side, profile, mat, group, n=86, closed=True):
    """Revolve (radius, outward depth) sections about the transverse axle."""
    cx, cy, cz = center
    verts = [(cx+rad*cos(2*pi*i/n), cy+side*depth, cz+rad*sin(2*pi*i/n))
             for rad,depth in profile for i in range(n)]
    faces = []
    for k in range(len(profile) if closed else len(profile)-1):
        for i in range(n):
            a=k*n+i
            b=k*n+(i+1)%n
            c=((k+1)%len(profile))*n+(i+1)%n
            d=((k+1)%len(profile))*n+i
            faces.append((a,b,c,d) if side<0 else (d,c,b,a))
    obj=mesh(name, verts, faces, mat, group)
    for k in range(len(profile) if closed else len(profile)-1):
        if abs(profile[k][1]-profile[(k+1)%len(profile)][1])<.00001:
            for j in range(n):
                obj.data.polygons[k*n+j].use_smooth=False
    return obj


def aim(obj, target):
    obj.rotation_euler = (Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
