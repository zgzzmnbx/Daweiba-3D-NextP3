"""Body-paint presets. RGB values are scene-linear artist matches under the studio HDRI."""
DEFAULT = "green"
MATERIAL = "01 · E29 | multicoat body paint"

# Display name, scene-linear base, metalness, base roughness, clearcoat, coat roughness.
PAINTS = {
    "green": ("星瀚绿", (.034, .122, .136), .81, .265, .46, .135),
    "silver": ("新月银", (.390, .420, .475), .88, .275, .24, .160),
    "graphite": ("微星灰", (.128, .163, .218), .84, .290, .36, .145),
    "purple": ("星暮紫", (.239, .155, .244), .80, .275, .42, .140),
    "blue": ("星芒蓝", (.044, .155, .345), .82, .270, .42, .140),
    "yellow": ("律动黄", (.660, .720, .035), .64, .265, .46, .145),
    "matte": ("哑光新月银", (.346, .370, .415), .78, .445, .14, .360),
}


def apply_paint(mat, key):
    label, rgb, metal, rough, coat, coat_rough = PAINTS[key]
    mat.diffuse_color = (*rgb, 1)
    mat.metallic, mat.roughness = metal, rough
    shader = mat.node_tree.nodes["Principled BSDF"]
    for name, value in (("Base Color", (*rgb, 1)), ("Metallic", metal), ("Roughness", rough),
                        ("Coat Weight", coat), ("Coat Roughness", coat_rough)):
        shader.inputs[name].default_value = value
    mat["外观色"] = label


def enable_variants():
    import bpy
    prefs = bpy.context.preferences.addons['io_scene_gltf2'].preferences
    if not prefs.KHR_materials_variants_ui:
        prefs.KHR_materials_variants_ui = True


def add_variants(vehicle, paint):
    import bpy
    enable_variants()
    # The glTF tools attach variant data to meshes. Bake only the four painted arch hems.
    curves = [obj for obj in vehicle.all_objects if obj.type == 'CURVE' and paint in obj.data.materials[:]]
    if curves:
        bpy.ops.object.select_all(action='DESELECT')
        for obj in curves:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = curves[0]
        bpy.ops.object.convert(target='MESH')
        bpy.ops.object.select_all(action='DESELECT')
    scene = bpy.context.scene
    choices = []
    for idx,key in enumerate(PAINTS):
        mat = paint if key == DEFAULT else paint.copy()
        if key != DEFAULT:
            mat.name = "01 · E29 | " + PAINTS[key][0]
            apply_paint(mat,key)
        variant = scene.gltf2_KHR_materials_variants_variants.add()
        variant.variant_idx, variant.name = idx, PAINTS[key][0]
        choices.append(mat)
    for obj in vehicle.all_objects:
        if obj.type != 'MESH':
            continue
        for slot,mat in enumerate(obj.data.materials):
            if mat != paint:
                continue
            default = obj.data.gltf2_variant_default_materials.add()
            default.material_slot_index, default.default_material = slot, paint
            for idx,finish in enumerate(choices):
                mapping = obj.data.gltf2_variant_mesh_data.add()
                mapping.material_slot_index, mapping.material = slot, finish
                mapping.variants.add().variant.variant_idx = idx
    scene.gltf2_active_variant = list(PAINTS).index(DEFAULT)
