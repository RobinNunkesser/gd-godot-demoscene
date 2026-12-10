"""
Headless Blender Python script for gd-godot-demoscene.
Run via: blender --background --python tools/blender_gen_assets.py

Generates detailed, UV-unwrapped, beveled 3D meshes in assets/models/:
  - viper_ship.glb (multi-part starfighter with fuselage, swept wings, twin engines, cockpit)
  - boing_icosahedron.glb (beveled & UV-mapped centerpiece)
"""

import math
import sys
from pathlib import Path
import bpy
import bmesh

ROOT = Path(__file__).resolve().parent.parent
_PKG_ROOT = ROOT.parents[4] / "packages" / "python" / "pypi-agentic-asset-pipeline"
if _PKG_ROOT.is_dir() and str(_PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(_PKG_ROOT))

from agentic_asset_pipeline.blender import add_bevel, clear_scene, create_material, export_glb, smart_uv  # noqa: E402

MODELS_DIR = ROOT / "assets" / "models"
MODELS_DIR.mkdir(parents=True, exist_ok=True)


def build_viper_ship() -> None:
    clear_scene()

    mat_hull = create_material("Hull", (0.18, 0.78, 0.95, 1.0), metallic=0.8, roughness=0.22)
    mat_canopy = create_material("Canopy", (0.05, 0.12, 0.25, 1.0), metallic=0.95, roughness=0.08)
    mat_thruster = create_material("Thruster", (1.0, 0.25, 0.6, 1.0), metallic=0.2, roughness=0.3, emission=(1.0, 0.25, 0.6, 1.0), emission_strength=2.5)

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

    export_glb(MODELS_DIR / "viper_ship.glb")


def build_boing_icosahedron() -> None:
    clear_scene()
    mat = create_material("BoingMat", (1.0, 0.25, 0.45, 1.0), metallic=0.65, roughness=0.22)

    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.0, location=(0, 0, 0))
    ico = bpy.context.active_object
    ico.name = "BoingIcosahedron"
    ico.data.materials.append(mat)
    add_bevel(ico, 0.02, 1)
    smart_uv(ico)

    export_glb(MODELS_DIR / "boing_icosahedron.glb")


if __name__ == "__main__":
    build_viper_ship()
    build_boing_icosahedron()
    print("Blender headless .glb export complete!")
