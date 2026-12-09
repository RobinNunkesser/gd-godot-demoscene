"""
Headless Blender Python script for gd-godot-demoscene.
Run via: blender --background --python tools/blender_gen_assets.py

Generates detailed, UV-unwrapped, beveled 3D meshes in assets/models/:
  - viper_ship.glb (multi-part starfighter with fuselage, swept wings, twin engines, cockpit)
  - boing_icosahedron.glb (beveled & UV-mapped centerpiece)
"""

import math
from pathlib import Path
import bpy
import bmesh

MODELS_DIR = Path(__file__).resolve().parent.parent / "assets" / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def smart_uv(obj) -> None:
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")


def add_bevel(obj, width: float = 0.03, segments: int = 2) -> None:
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"


def create_material(name: str, color: tuple, metallic: float = 0.7, roughness: float = 0.25, emission: tuple = None):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if emission is not None:
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = emission
                bsdf.inputs["Emission Strength"].default_value = 2.5
            elif "Emission" in bsdf.inputs:
                bsdf.inputs["Emission"].default_value = emission
    return mat


def build_viper_ship() -> None:
    clear_scene()

    mat_hull = create_material("Hull", (0.18, 0.78, 0.95, 1.0), metallic=0.8, roughness=0.22)
    mat_canopy = create_material("Canopy", (0.05, 0.12, 0.25, 1.0), metallic=0.95, roughness=0.08)
    mat_thruster = create_material("Thruster", (1.0, 0.25, 0.6, 1.0), metallic=0.2, roughness=0.3, emission=(1.0, 0.25, 0.6, 1.0))

    parts = []

    # 1. Fuselage (tapered nose cone + body)
    bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=0.42, radius2=0.08, depth=2.6, location=(0, 0, 0), rotation=(math.radians(90), 0, 0))
    fuselage = bpy.context.active_object
    fuselage.name = "Fuselage"
    fuselage.scale = (1.0, 1.0, 0.55)
    bpy.ops.object.transform_apply(scale=True)
    fuselage.data.materials.append(mat_hull)
    add_bevel(fuselage, 0.025, 2)
    parts.append(fuselage)

    # 2. Swept Delta Wings
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0.45, -0.05))
    wings = bpy.context.active_object
    wings.name = "Wings"
    bm = bmesh.new()
    bm.from_mesh(wings.data)
    for v in bm.verts:
        if v.co.x > 0:
            v.co.x = 1.45
            if v.co.y < 0:
                v.co.y += 0.55
        else:
            v.co.x = -1.45
            if v.co.y < 0:
                v.co.y += 0.55
        v.co.z *= 0.12
    bm.to_mesh(wings.data)
    bm.free()
    wings.data.materials.append(mat_hull)
    add_bevel(wings, 0.02, 1)
    parts.append(wings)

    # 3. Cockpit Canopy
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=0.26, location=(0, -0.1, 0.18))
    canopy = bpy.context.active_object
    canopy.name = "Canopy"
    canopy.scale = (0.75, 1.8, 0.65)
    bpy.ops.object.transform_apply(scale=True)
    canopy.data.materials.append(mat_canopy)
    parts.append(canopy)

    # 4. Twin Engine Pods + Glowing Thrusters
    for side_x in (-0.38, 0.38):
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.14, depth=0.75, location=(side_x, 0.78, 0.02), rotation=(math.radians(90), 0, 0))
        pod = bpy.context.active_object
        pod.data.materials.append(mat_hull)
        add_bevel(pod, 0.015, 1)
        parts.append(pod)

        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.10, depth=0.12, location=(side_x, 1.16, 0.02), rotation=(math.radians(90), 0, 0))
        glow = bpy.context.active_object
        glow.data.materials.append(mat_thruster)
        parts.append(glow)

    for obj in parts:
        smart_uv(obj)

    bpy.ops.export_scene.gltf(
        filepath=str(MODELS_DIR / "viper_ship.glb"),
        export_format="GLB",
        export_apply=True,
    )


def build_boing_icosahedron() -> None:
    clear_scene()
    mat = create_material("BoingMat", (1.0, 0.25, 0.45, 1.0), metallic=0.65, roughness=0.22)

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(0, 0, 0))
    ico = bpy.context.active_object
    ico.name = "BoingIcosahedron"
    ico.data.materials.append(mat)
    add_bevel(ico, 0.02, 1)
    smart_uv(ico)

    bpy.ops.export_scene.gltf(
        filepath=str(MODELS_DIR / "boing_icosahedron.glb"),
        export_format="GLB",
        export_apply=True,
    )


if __name__ == "__main__":
    build_viper_ship()
    build_boing_icosahedron()
    print("Blender headless .glb export complete!")
