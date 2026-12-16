"""Export the open .blend file as FBX using the project pipeline settings.

Usage (headless):
    blender.exe -b SourceArt/Environment/SM_TattooChair.blend --python Tools/Blender/export_fbx.py -- <output.fbx>

Settings follow CLAUDE.md: metric, unit scale 1.0, forward -Y, up Z,
apply transforms and modifiers. UCX_<MeshName> collision meshes are exported too.
"""
import sys

import bpy


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        raise SystemExit("Missing output path: ... --python export_fbx.py -- <output.fbx>")
    out_path = argv[0]

    scene = bpy.context.scene
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0

    bpy.ops.export_scene.fbx(
        filepath=out_path,
        use_selection=False,
        object_types={"MESH", "ARMATURE", "EMPTY"},
        apply_unit_scale=True,
        apply_scale_options="FBX_SCALE_UNITS",
        axis_forward="-Y",
        axis_up="Z",
        bake_space_transform=True,
        use_mesh_modifiers=True,
        mesh_smooth_type="FACE",
        add_leaf_bones=False,
        bake_anim=False,
    )
    print(f"TSS_EXPORT ok: {out_path}")


if __name__ == "__main__":
    main()
