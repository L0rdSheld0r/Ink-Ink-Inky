"""Generate the five tattoo machine props (antique to modern), one .blend each.

Usage (headless):
    blender.exe -b --factory-startup --python Tools/Blender/make_tattoo_machines.py -- <out_dir>

Each file holds one joined mesh SM_TattooMachine_<NN>_<Name> plus a UCX_ box
collision. Needle axis is Z with the needle tip pointing down; pivot is the
bottom center of the bounds (CLAUDE.md). 1 unit = 1 m. Procedural materials
are for Blender renders; in Unreal only the material slots carry over.
"""
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

PARTS = []


# --------------------------------------------------------------------------
# Scene and materials
# --------------------------------------------------------------------------

def clear_scene():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for d in list(coll):
            coll.remove(d)
    PARTS.clear()
    s = bpy.context.scene
    s.unit_settings.system = "METRIC"
    s.unit_settings.scale_length = 1.0


def _new_mat(name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except (AttributeError, TypeError):
        pass
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (600, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (300, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m, nt, bsdf


def _set(bsdf, name, value):
    if name in bsdf.inputs:
        bsdf.inputs[name].default_value = value


def _bump(nt, bsdf, height, strength, distance=0.0004):
    b = nt.nodes.new("ShaderNodeBump")
    b.inputs["Strength"].default_value = strength
    if "Distance" in b.inputs:
        b.inputs["Distance"].default_value = distance
    nt.links.new(height, b.inputs["Height"])
    nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])


def mat_basic(name, color, metal=0.0, rough=0.5, coat=0.0, emit=None, emit_strength=0.0,
              transmission=0.0, ior=1.45):
    m, nt, b = _new_mat(name)
    _set(b, "Base Color", (*color, 1.0))
    _set(b, "Metallic", metal)
    _set(b, "Roughness", rough)
    _set(b, "Coat Weight", coat)
    _set(b, "Transmission Weight", transmission)
    _set(b, "IOR", ior)
    if emit:
        _set(b, "Emission Color", (*emit, 1.0))
        _set(b, "Emission Strength", emit_strength)
    m.diffuse_color = (*color, 1.0)
    return m


def _ramp(nt, fac, stops, target, is_color):
    r = nt.nodes.new("ShaderNodeValToRGB")
    els = r.color_ramp.elements
    for i, (pos, val) in enumerate(stops):
        e = els[i] if i < len(els) else els.new(pos)
        e.position = pos
        e.color = (*val, 1.0) if is_color else (val, val, val, 1.0)
    nt.links.new(fac, r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], target)


def mat_noisy(name, colors, roughs, metals, scale=60.0, detail=8.0, bump=0.0):
    """Noise-driven variation, e.g. rust, patina or worn paint."""
    m, nt, b = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
    fac = nz.outputs["Fac"]
    _ramp(nt, fac, colors, b.inputs["Base Color"], True)
    _ramp(nt, fac, roughs, b.inputs["Roughness"], False)
    _ramp(nt, fac, metals, b.inputs["Metallic"], False)
    if bump:
        _bump(nt, b, fac, bump)
    m.diffuse_color = (*colors[-1][1], 1.0)
    return m


def mat_wave(name, c1, c2, metal, rough, scale, direction="Z", distortion=0.0, bump=0.2):
    """Band pattern: copper wire windings, wood grain."""
    m, nt, b = _new_mat(name)
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type = "BANDS"
    wv.bands_direction = direction
    wv.inputs["Scale"].default_value = scale
    wv.inputs["Distortion"].default_value = distortion
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    _ramp(nt, wv.outputs["Fac"], [(0.0, c1), (1.0, c2)], b.inputs["Base Color"], True)
    _set(b, "Metallic", metal)
    _set(b, "Roughness", rough)
    if bump:
        _bump(nt, b, wv.outputs["Fac"], bump)
    m.diffuse_color = (*c2, 1.0)
    return m


# Shared materials -----------------------------------------------------------

def m_steel():
    return mat_noisy("M_Steel", [(0.0, (0.52, 0.52, 0.53)), (1.0, (0.72, 0.72, 0.74))],
                     [(0.0, 0.16), (1.0, 0.32)], [(0.0, 1.0), (1.0, 1.0)], scale=220)


def m_rust():
    return mat_noisy("M_Rust",
                     [(0.0, (0.02, 0.016, 0.013)), (0.45, (0.035, 0.016, 0.007)),
                      (0.55, (0.09, 0.024, 0.005)), (1.0, (0.05, 0.015, 0.004))],
                     [(0.0, 0.45), (0.5, 0.92)], [(0.0, 0.8), (0.5, 0.0)],
                     scale=110, detail=10, bump=0.5)


def m_brass_old():
    return mat_noisy("M_BrassOld",
                     [(0.0, (0.12, 0.11, 0.05)), (0.45, (0.42, 0.3, 0.1)), (0.7, (0.72, 0.52, 0.2))],
                     [(0.0, 0.7), (0.6, 0.3)], [(0.0, 0.3), (0.5, 1.0)], scale=40, bump=0.15)


def m_brass():
    return mat_basic("M_Brass", (0.82, 0.6, 0.24), metal=1.0, rough=0.22)


def m_rubber():
    return mat_basic("M_Rubber", (0.02, 0.02, 0.022), rough=0.65)


def m_gold():
    return mat_basic("M_Gold", (1.0, 0.74, 0.32), metal=1.0, rough=0.15)


def m_cartridge(tint=(0.85, 0.9, 0.95)):
    return mat_basic("M_CartridgeClear", tint, rough=0.08, transmission=1.0, ior=1.5)


# --------------------------------------------------------------------------
# Primitives
# --------------------------------------------------------------------------

AXIS_ROT = {"Z": (0.0, 0.0, 0.0), "X": (0.0, math.pi / 2, 0.0), "Y": (math.pi / 2, 0.0, 0.0)}


def _add(obj, mat, bevel=0.0, segs=2):
    obj.data.materials.append(mat)
    if bevel > 0:
        md = obj.modifiers.new("Bevel", "BEVEL")
        md.width = bevel
        md.segments = segs
        md.limit_method = "ANGLE"
        md.angle_limit = math.radians(40)
    PARTS.append(obj)
    return obj


def cyl(r, h, loc, axis="Z", mat=None, verts=32, bevel=0.0, segs=2, r_top=None):
    rot = AXIS_ROT[axis]
    if r_top is None:
        bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc, rotation=rot)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, radius2=r_top, depth=h,
                                        location=loc, rotation=rot)
    return _add(bpy.context.active_object, mat, bevel, segs)


def cylz(r, z0, z1, mat, x=0.0, y=0.0, **kw):
    return cyl(r, z1 - z0, (x, y, (z0 + z1) / 2), "Z", mat, **kw)


def cone_z(r0, r1, z0, z1, mat, x=0.0, y=0.0, **kw):
    """Cone along +Z: radius r0 at z0, r1 at z1."""
    return cyl(r0, z1 - z0, (x, y, (z0 + z1) / 2), "Z", mat, r_top=r1, **kw)


def box(x0, x1, y0, y1, z0, z1, mat, bevel=0.0, segs=2, rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.active_object
    o.data.transform(Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1.0)))
    if rot:
        o.rotation_euler = rot
    return _add(o, mat, bevel, segs)


def torus(R, r, loc, axis="Z", mat=None, seg=40, mseg=8):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, major_segments=seg,
                                     minor_segments=mseg, location=loc, rotation=AXIS_ROT[axis])
    return _add(bpy.context.active_object, mat)


def sphere(r, loc, mat, scale=(1.0, 1.0, 1.0), segs=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=segs // 2, radius=r, location=loc)
    o = bpy.context.active_object
    o.data.transform(Matrix.Diagonal((*scale, 1.0)))
    return _add(o, mat)


def assemble(name):
    """Apply modifiers, join all parts, set pivot to bottom center, add UCX collision."""
    vl = bpy.context.view_layer
    bpy.ops.object.select_all(action="DESELECT")
    for o in PARTS:
        vl.objects.active = o
        o.select_set(True)
        for md in list(o.modifiers):
            bpy.ops.object.modifier_apply(modifier=md.name)
        o.select_set(False)
    for o in PARTS:
        o.select_set(True)
    vl.objects.active = PARTS[0]
    bpy.ops.object.join()
    obj = vl.objects.active
    obj.name = name
    obj.data.name = name
    try:
        bpy.ops.object.shade_smooth_by_angle(angle=math.radians(35))
    except (AttributeError, RuntimeError):
        bpy.ops.object.shade_smooth()
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    bb = [Vector(c) for c in obj.bound_box]
    lo = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    hi = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    pivot = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    obj.data.transform(Matrix.Translation(-pivot))
    obj.location = (0.0, 0.0, 0.0)
    lo -= pivot
    hi -= pivot

    bpy.ops.mesh.primitive_cube_add(size=1.0)
    ucx = bpy.context.active_object
    ucx.data.transform(Matrix.Translation((lo + hi) / 2) @ Matrix.Diagonal((*(hi - lo), 1.0)))
    ucx.name = "UCX_" + name
    ucx.data.name = "UCX_" + name
    ucx.display_type = "WIRE"
    ucx.hide_render = True

    dims = hi - lo
    tris = sum(len(p.vertices) - 2 for p in obj.data.polygons)
    print(f"TSS_MESH {name}: {dims.x*100:.1f} x {dims.y*100:.1f} x {dims.z*100:.1f} cm, {tris} tris")
    return obj


# --------------------------------------------------------------------------
# Machines (needle axis Z, tip down, body toward +Y, viewed from +X)
# --------------------------------------------------------------------------

def build_01_antique():
    """~1890s rotary pen: tarnished brass, rusty motor, wooden handle."""
    steel, rust, brass = m_steel(), m_rust(), m_brass_old()
    wood = mat_wave("M_WoodDark", (0.012, 0.005, 0.002), (0.06, 0.024, 0.009), 0.0, 0.45,
                    scale=160, direction="X", distortion=3.0, bump=0.1)

    cylz(0.0005, -0.004, 0.006, steel, verts=12)
    cone_z(0.0016, 0.0055, 0.0, 0.026, brass)
    cylz(0.0055, 0.026, 0.05, brass)
    cylz(0.012, 0.05, 0.056, brass, bevel=0.0008)
    cylz(0.0105, 0.056, 0.112, wood, verts=40, bevel=0.001)
    cylz(0.012, 0.112, 0.118, brass, bevel=0.0008)
    cylz(0.006, 0.118, 0.15, rust)
    # Gear housing between tube and motor
    box(-0.013, 0.013, -0.012, 0.034, 0.148, 0.18, rust, bevel=0.002)
    for y in (-0.006, 0.028):
        cyl(0.0024, 0.002, (0.0138, y, 0.164), "X", brass, verts=16)
    # Motor along X with brass caps and bands
    mz, my = 0.2, 0.012
    cyl(0.019, 0.05, (0.0, my, mz), "X", rust, verts=40, bevel=0.0015)
    for x in (-0.0275, 0.0275):
        cyl(0.0202, 0.005, (x, my, mz), "X", brass, verts=40, bevel=0.001)
    for x in (-0.01, 0.01):
        torus(0.0192, 0.0012, (x, my, mz), "X", brass)
    cyl(0.0025, 0.012, (0.036, my, mz), "X", steel, verts=16)
    # Flywheel facing +X
    fx = 0.042
    torus(0.021, 0.0028, (fx, my, mz), "X", rust, seg=48, mseg=12)
    cyl(0.0048, 0.007, (fx, my, mz), "X", brass, verts=24, bevel=0.0006)
    for k in range(5):
        a = k * 2 * math.pi / 5
        off = Vector((0.0, -math.sin(a), math.cos(a))) * 0.0115
        box(-0.0012, 0.0012, -0.0012, 0.0012, -0.0085, 0.0085, rust,
            rot=(a, 0.0, 0.0)).location = Vector((fx, my, mz)) + off
    cyl(0.0016, 0.01, (fx + 0.004, my, mz + 0.014), "X", steel, verts=12)
    # Binding posts on top
    for x in (-0.012, 0.012):
        cylz(0.0022, mz + 0.015, mz + 0.03, brass, x=x, y=my, verts=16)
        cylz(0.0042, mz + 0.022, mz + 0.026, brass, x=x, y=my, verts=6)
    return assemble("SM_TattooMachine_01_Antique")


def build_02_classic_coil():
    """Classic dual-coil machine: worn black iron frame, copper coils, brass posts."""
    steel, brass = m_steel(), m_brass()
    frame = mat_noisy("M_IronPaintWorn",
                      [(0.0, (0.022, 0.022, 0.025)), (0.64, (0.022, 0.022, 0.025)), (0.7, (0.42, 0.4, 0.38))],
                      [(0.64, 0.38), (0.7, 0.3)], [(0.64, 0.0), (0.7, 1.0)], scale=14, detail=12)
    copper = mat_wave("M_CopperWire", (0.45, 0.16, 0.05), (0.9, 0.45, 0.22), 1.0, 0.25,
                      scale=300, direction="Z", bump=0.6)
    washer = mat_basic("M_BlackWasher", (0.03, 0.03, 0.03), metal=0.3, rough=0.4)

    cylz(0.0005, -0.004, 0.006, steel, verts=12)
    cone_z(0.0016, 0.0055, 0.0, 0.025, steel)
    cylz(0.0115, 0.025, 0.095, steel, verts=40, bevel=0.0008)
    for i in range(9):
        torus(0.0115, 0.0011, (0, 0, 0.035 + i * 0.0062), "Z", steel, seg=40, mseg=6)
    cylz(0.0055, 0.095, 0.14, steel)
    # Tube vise and frame
    box(-0.01, 0.01, -0.007, 0.015, 0.124, 0.142, frame, bevel=0.0015)
    cyl(0.0032, 0.012, (0.015, 0.004, 0.133), "X", brass, verts=16)
    cyl(0.0055, 0.004, (0.022, 0.004, 0.133), "X", brass, verts=6)
    box(-0.009, 0.009, 0.0, 0.066, 0.14, 0.147, frame, bevel=0.0015)
    box(-0.007, 0.007, 0.058, 0.066, 0.14, 0.216, frame, bevel=0.0015)
    box(-0.006, 0.006, 0.028, 0.066, 0.206, 0.216, frame, bevel=0.0015)
    # Coils
    for y in (0.022, 0.044):
        cylz(0.0095, 0.149, 0.182, copper, y=y, verts=40)
        cylz(0.0105, 0.147, 0.149, washer, y=y, verts=40)
        cylz(0.0105, 0.182, 0.184, washer, y=y, verts=40)
        cylz(0.004, 0.184, 0.186, steel, y=y, verts=16)
    # Armature, springs, contact screw, needle bar
    box(-0.0045, 0.0045, -0.004, 0.048, 0.187, 0.191, steel, bevel=0.0006)
    box(-0.004, 0.004, 0.044, 0.06, 0.191, 0.1918, steel)
    box(-0.0035, 0.0035, 0.031, 0.0318, 0.191, 0.201, steel)
    cylz(0.0025, 0.2015, 0.228, brass, y=0.0314, verts=16)
    cylz(0.0045, 0.217, 0.222, brass, y=0.0314, verts=6)
    cylz(0.0009, 0.006, 0.19, steel, verts=12)
    cylz(0.002, 0.186, 0.192, brass, verts=16)
    # Binding posts
    for y in (0.045, 0.058):
        cylz(0.0028, 0.216, 0.228, brass, y=y, verts=16)
        cylz(0.0042, 0.221, 0.224, brass, y=y, verts=6)
    return assemble("SM_TattooMachine_02_ClassicCoil")


def build_03_rotary():
    """Rotary machine: anodized blue aluminum frame, exposed motor, cam drive."""
    steel, rubber, gold = m_steel(), m_rubber(), m_gold()
    blue = mat_basic("M_AluAnodizedBlue", (0.04, 0.16, 0.55), metal=1.0, rough=0.3)
    dark = mat_basic("M_AluDark", (0.07, 0.07, 0.08), metal=1.0, rough=0.35)
    silver = mat_basic("M_AluBrushed", (0.8, 0.8, 0.82), metal=1.0, rough=0.25)

    cylz(0.0005, -0.004, 0.006, steel, verts=12)
    cone_z(0.0016, 0.0058, 0.0, 0.024, rubber)
    cylz(0.0125, 0.024, 0.095, rubber, verts=40, bevel=0.0015)
    for i in range(10):
        torus(0.0125, 0.0009, (0, 0, 0.033 + i * 0.0058), "Z", rubber, seg=40, mseg=6)
    cylz(0.0055, 0.095, 0.138, steel)
    # Frame body with side screws
    box(-0.011, 0.011, -0.008, 0.05, 0.132, 0.18, blue, bevel=0.004, segs=3)
    for x in (-0.0112, 0.0112):
        for y, z in ((0.006, 0.142), (0.038, 0.142), (0.006, 0.17), (0.038, 0.17)):
            cyl(0.0018, 0.0012, (x, y, z), "X", silver, verts=16)
    cyl(0.0035, 0.012, (0.016, -0.002, 0.14), "X", silver, verts=24, bevel=0.0005)
    # Motor on top
    mz, my = 0.192, 0.026
    cyl(0.012, 0.032, (0.0, my, mz), "X", silver, verts=40, bevel=0.0008)
    for x in (-0.017, 0.017):
        cyl(0.0125, 0.003, (x, my, mz), "X", dark, verts=40, bevel=0.0006)
    # Cam wheel and linkage to the needle slider
    cyl(0.009, 0.003, (0.0205, my, mz), "X", gold, verts=32, bevel=0.0005)
    cyl(0.0015, 0.006, (0.0235, my - 0.005, mz + 0.004), "X", steel, verts=12)
    box(0.0225, 0.0245, -0.002, my - 0.003, mz - 0.002, mz + 0.006, dark, bevel=0.0005)
    box(-0.004, 0.004, -0.004, 0.004, 0.18, 0.198, silver, bevel=0.0008)
    cyl(0.0015, 0.02, (0.013, 0.0, 0.19), "X", steel, verts=12)
    cylz(0.0009, 0.006, 0.182, steel, verts=12)
    # RCA jack at the back
    cyl(0.0045, 0.01, (0.0, 0.055, 0.15), "Y", gold, verts=24, bevel=0.0005)
    cyl(0.0025, 0.006, (0.0, 0.062, 0.15), "Y", gold, verts=16)
    return assemble("SM_TattooMachine_03_Rotary")


def build_04_pen():
    """Corded pen machine with needle cartridge, black and red anodized aluminum."""
    steel, gold, rubber = m_steel(), m_gold(), m_rubber()
    clear = m_cartridge()
    black = mat_basic("M_AluBlackMatte", (0.03, 0.03, 0.035), metal=0.7, rough=0.42)
    red = mat_basic("M_AluAnodizedRed", (0.6, 0.035, 0.03), metal=1.0, rough=0.3)
    silver = mat_basic("M_AluBrushed", (0.78, 0.78, 0.8), metal=1.0, rough=0.28)
    membrane = mat_basic("M_CartridgeMembrane", (0.05, 0.05, 0.06), rough=0.5)

    cylz(0.0005, -0.004, 0.006, steel, verts=12)
    cone_z(0.0016, 0.006, 0.0, 0.02, clear)
    cylz(0.0065, 0.02, 0.045, clear, verts=32)
    cylz(0.0068, 0.04, 0.045, membrane, verts=32)
    cylz(0.0004, 0.004, 0.04, steel, verts=8)
    # Grip
    cylz(0.0122, 0.045, 0.095, silver, verts=48, bevel=0.0015)
    for i in range(8):
        torus(0.0123, 0.0008, (0, 0, 0.052 + i * 0.0055), "Z", black, seg=48, mseg=6)
    cylz(0.0135, 0.095, 0.099, red, verts=48, bevel=0.0006)
    # Body
    cone_z(0.0128, 0.0145, 0.099, 0.104, black, verts=48)
    cylz(0.0145, 0.104, 0.172, black, verts=48, bevel=0.0012)
    cylz(0.0152, 0.128, 0.138, red, verts=48, bevel=0.0008)
    for z in (0.13, 0.133, 0.136):
        torus(0.0152, 0.0006, (0, 0, z), "Z", red, seg=48, mseg=6)
    cylz(0.0147, 0.156, 0.158, red, verts=48)
    sphere(0.0145, (0, 0, 0.172), black, scale=(1.0, 1.0, 0.45), segs=48)
    # RCA plug and cord start
    cylz(0.0038, 0.177, 0.188, gold, verts=24, bevel=0.0005)
    cylz(0.0042, 0.188, 0.205, rubber, verts=24, bevel=0.001)
    cylz(0.0026, 0.205, 0.23, rubber, verts=16)
    return assemble("SM_TattooMachine_04_Pen")


def build_05_wireless_pen():
    """2026 wireless pen: white ceramic, chrome, battery module, glowing LEDs and display."""
    steel = m_steel()
    clear = m_cartridge((0.7, 0.92, 1.0))
    white = mat_basic("M_CeramicWhite", (0.86, 0.86, 0.84), rough=0.18, coat=1.0)
    chrome = mat_basic("M_Chrome", (0.92, 0.92, 0.94), metal=1.0, rough=0.04)
    gunmetal = mat_basic("M_Gunmetal", (0.11, 0.115, 0.13), metal=1.0, rough=0.22)
    silicone = mat_basic("M_SiliconeGrip", (0.05, 0.055, 0.06), rough=0.62)
    led = mat_basic("M_LedCyan", (0.1, 0.8, 1.0), emit=(0.05, 0.75, 1.0), emit_strength=5.0)
    screen = mat_basic("M_Display", (0.01, 0.02, 0.03), rough=0.1, emit=(0.03, 0.35, 0.6), emit_strength=1.5)
    membrane = mat_basic("M_CartridgeMembrane", (0.05, 0.05, 0.06), rough=0.5)

    cylz(0.0005, -0.004, 0.006, steel, verts=12)
    cone_z(0.0016, 0.006, 0.0, 0.02, clear)
    cylz(0.0065, 0.02, 0.045, clear, verts=32)
    cylz(0.0068, 0.04, 0.045, membrane, verts=32)
    cylz(0.0004, 0.004, 0.04, steel, verts=8)
    # Grip: soft silicone with a chrome collar
    cone_z(0.0115, 0.0128, 0.045, 0.06, silicone, verts=48)
    cylz(0.0128, 0.06, 0.094, silicone, verts=48, bevel=0.002, segs=3)
    for i in range(6):
        torus(0.0129, 0.0007, (0, 0, 0.064 + i * 0.005), "Z", gunmetal, seg=48, mseg=6)
    cylz(0.0138, 0.094, 0.099, chrome, verts=48, bevel=0.0008)
    # Ceramic body with LED ring, display and buttons on the +X side
    cone_z(0.0135, 0.015, 0.099, 0.108, white, verts=64)
    cylz(0.015, 0.108, 0.162, white, verts=64, bevel=0.0015, segs=3)
    cylz(0.0153, 0.118, 0.1205, led, verts=64)
    box(0.0138, 0.0154, -0.006, 0.006, 0.128, 0.148, screen, bevel=0.0007)
    for z in (0.153, 0.158):
        sphere(0.0022, (0.0147, 0.0, z), chrome, scale=(0.6, 1.0, 1.0), segs=16)
    # Battery module
    cylz(0.0153, 0.162, 0.165, chrome, verts=64, bevel=0.0005)
    cylz(0.0148, 0.165, 0.2, gunmetal, verts=64, bevel=0.0015, segs=3)
    for i in range(4):
        sphere(0.0011, (0.0145, 0.0, 0.172 + i * 0.006), led, segs=12)
    sphere(0.0148, (0, 0, 0.2), gunmetal, scale=(1.0, 1.0, 0.35), segs=48)
    cylz(0.004, 0.2045, 0.2058, chrome, verts=32)
    return assemble("SM_TattooMachine_05_WirelessPen")


BUILDERS = [build_01_antique, build_02_classic_coil, build_03_rotary, build_04_pen, build_05_wireless_pen]


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        raise SystemExit("Missing output dir: ... --python make_tattoo_machines.py -- <out_dir>")
    out_dir = os.path.abspath(argv[0])
    os.makedirs(out_dir, exist_ok=True)
    for build in BUILDERS:
        clear_scene()
        obj = build()
        path = os.path.join(out_dir, obj.name + ".blend")
        bpy.ops.wm.save_as_mainfile(filepath=path)
        print(f"TSS_SAVED {path}")


if __name__ == "__main__":
    main()
