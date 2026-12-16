"""Render a studio preview image of a prop (Cycles, GPU if available).

Single asset (renders every mesh in the open file except UCX_ collision):
    blender.exe -b <asset.blend> --python Tools/Blender/render_preview.py -- <out.png>

Lineup of several assets side by side (left to right in the given order):
    blender.exe -b --factory-startup --python Tools/Blender/render_preview.py -- <out.png> <a.blend> <b.blend> ...

The studio setup (backdrop, lights, camera) is added only for rendering;
nothing is saved back to the .blend files.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

TILT = math.radians(-18)  # lean the top toward image right for a livelier shot


def setup_gpu(scene):
    scene.render.engine = "CYCLES"
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
            try:
                prefs.compute_device_type = backend
            except TypeError:
                continue
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type != "CPU"]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type != "CPU"
                scene.cycles.device = "GPU"
                print(f"TSS_RENDER device {backend}: {[d.name for d in gpus]}")
                return
    except (KeyError, AttributeError) as e:
        print(f"TSS_RENDER GPU setup failed, using CPU: {e}")
    scene.cycles.device = "CPU"


def load_objects(scene, blend_paths, spacing):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    objs = []
    n = len(blend_paths)
    for i, path in enumerate(blend_paths):
        with bpy.data.libraries.load(os.path.abspath(path), link=False) as (src, dst):
            dst.objects = [name for name in src.objects if not name.startswith("UCX_")]
        for o in dst.objects:
            if o is None or o.type != "MESH":
                continue
            scene.collection.objects.link(o)
            o.location = (0.0, (i - (n - 1) / 2) * spacing, 0.0)
            objs.append(o)
    return objs


def bounds(objs):
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi, pts


def look_at(obj, target):
    obj.rotation_euler = (target - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_backdrop(scene, center, floor_z, size, view_dir):
    """Floor that curves up into a wall behind the subject (photo sweep)."""
    profile = []
    for i in range(9):
        profile.append((2.0 - i * 0.25, 0.0))
    for i in range(1, 17):
        a = -math.pi / 2 - i * (math.pi / 2) / 16
        profile.append((-0.3 + 0.5 * math.cos(a), 0.5 + 0.5 * math.sin(a)))
    profile.append((-0.8, 2.5))
    verts, faces = [], []
    for x in (-2.5, 2.5):
        for y, z in profile:
            verts.append((x, y, z))
    n = len(profile)
    for i in range(n - 1):
        faces.append((i, i + 1, n + i + 1, n + i))
    me = bpy.data.meshes.new("Backdrop")
    me.from_pydata(verts, [], faces)
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new("Backdrop", me)
    scene.collection.objects.link(ob)
    ob.scale = (size, size, size)
    ob.location = (center.x, center.y, floor_z)
    ob.rotation_euler = (0.0, 0.0, math.atan2(view_dir.y, view_dir.x) - math.pi / 2)
    mat = bpy.data.materials.new("M_Backdrop")
    try:
        mat.use_nodes = True
    except (AttributeError, TypeError):
        pass
    bsdf = next(nd for nd in mat.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (0.012, 0.0115, 0.011, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.55
    me.materials.append(mat)


def add_area(scene, name, loc, target, size, energy, color):
    ld = bpy.data.lights.new(name, "AREA")
    ld.size = size
    ld.energy = energy
    ld.color = color
    ob = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(ob)
    ob.location = loc
    look_at(ob, target)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        raise SystemExit("Missing output path: ... --python render_preview.py -- <out.png> [a.blend ...]")
    out_path = os.path.abspath(argv[0])
    extra = argv[1:]
    scene = bpy.context.scene

    if extra:
        objs = load_objects(scene, extra, spacing=0.11)
        res = (2400, 1100)
        view_dir = Vector((1.0, -0.18, 0.28)).normalized()
    else:
        for o in scene.objects:
            if o.name.startswith("UCX_"):
                o.hide_render = True
        objs = [o for o in scene.objects if o.type == "MESH" and not o.name.startswith("UCX_")]
        res = (1400, 1400)
        view_dir = Vector((1.0, -0.5, 0.32)).normalized()

    for o in objs:
        o.rotation_euler.x += TILT
    bpy.context.view_layer.update()

    lo, hi, pts = bounds(objs)
    center = (lo + hi) / 2
    size = max(hi - lo)
    up = Vector((0.0, 0.0, 1.0))
    right = (-view_dir).cross(up).normalized()

    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.resolution_percentage = 100

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 85
    cam_data.clip_start = 0.01
    cam = bpy.data.objects.new("PreviewCam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = center + view_dir
    look_at(cam, center)
    bpy.context.view_layer.update()
    coords = [c for p in pts for c in p]
    fit_loc, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), coords)
    cam.location = center + (Vector(fit_loc) - center) * 1.18

    add_backdrop(scene, center, lo.z - 0.12 * size, size * 1.2, view_dir)
    s = size / 0.25
    key = center + size * (1.6 * view_dir - 1.4 * right + 1.8 * up)
    fill = center + size * (1.8 * view_dir + 1.8 * right + 0.2 * up)
    rim = center + size * (-1.8 * view_dir + 1.0 * right + 1.4 * up)
    add_area(scene, "Key", key, center, 1.0 * size, 22 * s * s, (1.0, 0.9, 0.78))
    add_area(scene, "Fill", fill, center, 0.6 * size, 7 * s * s, (0.85, 0.9, 1.0))
    add_area(scene, "Rim", rim, center, 0.3 * size, 40 * s * s, (0.6, 0.8, 1.0))

    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    try:
        world.use_nodes = True
    except (AttributeError, TypeError):
        pass
    bg = next((nd for nd in world.node_tree.nodes if nd.type == "BACKGROUND"), None)
    if bg:
        bg.inputs["Color"].default_value = (0.012, 0.012, 0.014, 1.0)

    setup_gpu(scene)
    scene.cycles.samples = 256
    scene.cycles.use_denoising = True
    try:
        scene.view_settings.view_transform = "AgX"
        scene.view_settings.look = "AgX - Medium High Contrast"
    except TypeError:
        pass
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = out_path
    bpy.ops.render.render(write_still=True)
    print(f"TSS_RENDER ok: {out_path}")


if __name__ == "__main__":
    main()
