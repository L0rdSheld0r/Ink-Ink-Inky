"""Import an FBX as static mesh into the project (run inside Unreal's Python).

Usage (headless):
    UnrealEditor-Cmd.exe TattooShopSimulator.uproject -run=pythonscript
        -script="Tools/Unreal/import_fbx.py <file.fbx> /Game/Meshes"
"""
import sys

import unreal


def import_fbx(fbx_path, dest_path):
    task = unreal.AssetImportTask()
    task.filename = fbx_path
    task.destination_path = dest_path
    task.automated = True
    task.replace_existing = True
    task.save = True

    options = unreal.FbxImportUI()
    options.import_mesh = True
    options.import_materials = False
    options.import_textures = False
    options.import_as_skeletal = False
    options.static_mesh_import_data.import_uniform_scale = 1.0
    options.static_mesh_import_data.combine_meshes = True
    options.static_mesh_import_data.auto_generate_collision = False
    task.options = options

    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    for path in task.imported_object_paths:
        unreal.log(f"TSS_IMPORT ok: {path}")
    return task.imported_object_paths


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("Usage: import_fbx.py <file.fbx> <destination, e.g. /Game/Meshes>")
    import_fbx(sys.argv[1], sys.argv[2])
