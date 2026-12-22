"""What's on the table. Every shape is built from the primitives in sdf.py."""
import math

import bpy
import numpy as np

import models as M
from sdf import at, both, box, capsule, cut, cylinder, ellipsoid, grow, join, look, mesh, rot, torus, tube


def parent(name, before):
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    for o in [o for o in bpy.context.scene.objects if o not in before and o is not root and o.parent is None]:
        o.parent = root
    return root


def built(name, build):
    before = set(bpy.context.scene.objects)
    build()
    return parent(name, before)


def cow():
    """The one from the profile picture, as a toy. It looks along +X with its head turned to -Y."""
    hide = M.material("hide", (0.83, 0.81, 0.77), 0.42, coat=0.25, sss=0.1)
    dark = M.material("patch", (0.018, 0.016, 0.016), 0.4, coat=0.25)
    pink = M.material("pink", (0.80, 0.36, 0.31), 0.42, coat=0.2, sss=0.2)
    horn = M.material("horn", (0.62, 0.47, 0.30), 0.4, coat=0.2)
    eye = M.material("eye", (0.01, 0.01, 0.012), 0.08, coat=1.0)
    grass = M.material("grass", (0.10, 0.34, 0.06), 0.5)

    legs = [capsule((x, y, 2.6), (x * 1.04, y * 1.04, 0.75), 0.86, 0.72) for x in (-2.3, 2.1) for y in (-1.15, 1.15)]
    torso = join(at(ellipsoid(3.75, 2.25, 2.25), (-0.1, 0, 4.1)), at(ellipsoid(2.1, 1.9, 2.0), (2.1, 0, 4.6)), k=1.2)
    body = join(torso, *legs, k=0.7)
    body = cut(body, lambda p: p[:, 2] - 0.02)
    mesh("body", body, (-4.4, -2.8, -0.1), (4.6, 2.8, 7.2), hide, 0.07)
    spots = [((-2.5, -1.9, 5.2), 1.35), ((0.5, -2.2, 3.7), 1.05), ((-0.7, 0.6, 6.4), 1.3), ((-3.2, 1.2, 3.6), 1.4), ((1.0, 2.0, 5.0), 1.2)]
    blobs = join(*[at(ellipsoid(r * 1.15, r, r * 0.9), c) for c, r in spots], k=0.4)
    mesh("spots", both(grow(body, 0.018), blobs), (-4.6, -3.2, 1.8), (3.0, 3.4, 7.4), dark, 0.05)
    hoof = join(*[at(cylinder(0.80, 0.36, 0.14), (x * 1.04, y * 1.04, 0.36)) for x in (-2.3, 2.1) for y in (-1.15, 1.15)])
    mesh("hooves", hoof, (-3.6, -2.3, -0.1), (3.4, 2.3, 0.9), dark, 0.05)
    mesh("tail", tube([(-3.6, 0, 4.9), (-4.2, -0.25, 4.5), (-4.35, -0.4, 3.6), (-4.3, -0.45, 2.9)], [0.2, 0.17, 0.15, 0.13]), (-4.8, -0.9, 2.5), (-3.2, 0.4, 5.3), hide, 0.045)
    mesh("tuft", at(ellipsoid(0.27, 0.27, 0.5), (-4.3, -0.45, 2.5)), (-4.8, -0.9, 1.9), (-3.9, 0, 3.1), dark, 0.04)

    # The head is modelled looking at -Y, then turned.
    before = set(bpy.context.scene.objects)
    skull = join(at(ellipsoid(1.55, 1.5, 1.65), (0, 0, 0.35)), at(ellipsoid(1.25, 1.2, 1.0), (0, -0.95, -0.55)), k=0.8)
    mesh("skull", skull, (-2, -2.6, -2), (2, 1.9, 2.4), hide, 0.05)
    muzzle = join(at(ellipsoid(1.32, 0.95, 0.88), (0, -1.65, -0.78)), k=0)
    muzzle = cut(muzzle, join(*[at(ellipsoid(0.17, 0.3, 0.25), (s * 0.55, -2.5, -0.5)) for s in (-1, 1)]), k=0.12)
    mesh("muzzle", muzzle, (-1.6, -2.9, -1.9), (1.6, -0.4, 0.3), pink, 0.035)
    mesh("mark", both(grow(skull, 0.018), at(ellipsoid(0.95, 1.6, 1.15), (0.98, -0.7, 0.95))), (-0.2, -2.6, -0.6), (2.2, 1.2, 2.5), dark, 0.035)
    for s in (-1, 1):
        ear = cut(at(ellipsoid(1.0, 0.28, 0.5), (s * 2.0, 0.1, 0.75), rot("y", s * 14)), at(ellipsoid(0.72, 0.2, 0.3), (s * 2.05, -0.2, 0.75), rot("y", s * 14)), k=0.1)
        mesh("ear", ear, (min(s * 0.9, s * 3.2), -0.4, 0), (max(s * 0.9, s * 3.2), 0.6, 1.5), dark if s > 0 else hide, 0.035)
        mesh("horn", tube([(s * 0.75, 0.1, 1.6), (s * 1.0, 0.1, 2.15), (s * 0.95, 0.05, 2.6)], [0.3, 0.22, 0.09]), (min(s * 0.3, s * 1.5), -0.4, 1.2), (max(s * 0.3, s * 1.5), 0.6, 2.8), horn, 0.035)
        c = M.on_surface(skull, (s * 0.72, -4, 0.62), (0, 1, 0))
        if s > 0:
            mesh("rim", at(ellipsoid(0.36, 0.2, 0.42), c), c - 0.6, c + 0.6, hide, 0.03)
        mesh("eye", at(ellipsoid(0.25, 0.2, 0.31), c + np.array([0, -0.09, 0])), c - 0.5, c + 0.5, eye, 0.025)
    r = np.random.default_rng(4)
    for i in range(6):
        x = -0.2 + i * 0.17
        a = np.array([x, -2.35, -1.25])
        b = a + [r.uniform(-0.5, 0.5), -0.5 - r.random() * 0.4, -0.55 + r.random() * 0.7]
        mid = (a + b) / 2 + [0, -0.15, 0.12]
        mesh("blade", tube([a, mid, b], [0.07, 0.06, 0.02]), np.minimum(a, b) - 0.3, np.maximum(a, b) + 0.3, grass, 0.025)
    head = parent("head", before)
    head.location = (3.3, -0.55, 6.55)
    head.rotation_euler = (math.radians(-4), 0, math.radians(38))
    return head


def projector():
    """Looks along +Y."""
    shell = M.material("shell", (0.82, 0.80, 0.77), 0.38, coat=0.2)
    dark = M.material("vent", (0.02, 0.02, 0.022), 0.5)
    b = at(box(5.6, 5.2, 4.6, 1.25), (0, 0, 5.2))
    slots = join(*[at(box(3.6, 0.8, 0.17, 0.16), (0, -5.2, 3.0 + i * 0.72)) for i in range(7)])
    side = join(*[at(box(0.8, 3.0, 0.17, 0.16), (s * 5.6, 0.2, 3.0 + i * 0.72)) for i in range(7) for s in (-1, 1)])
    ring = at(torus(4.9, 0.05), (0, 0, 9.1))
    mesh("shell", cut(cut(cut(b, slots, 0.12), side, 0.12), at(cylinder(2.45, 1.2, 0.2), (0, 5.4, 5.6), rot("x", 90)), 0.2), (-5.9, -5.5, 0.3), (5.9, 5.5, 10.1), shell, 0.075)
    mesh("inside", at(box(5.0, 4.6, 4.0, 0.9), (0, 0, 5.2)), (-5.2, -4.8, 1), (5.2, 4.8, 9.4), dark, 0.12)
    for x in (-3.6, 3.6):
        for y in (-3.4, 3.4):
            mesh("foot", at(cylinder(0.75, 0.4, 0.12), (x, y, 0.4)), (x - 1, y - 1, -0.1), (x + 1, y + 1, 1), dark, 0.06)
    mesh("dial", at(cylinder(1.5, 0.32, 0.16), (0, 0.6, 9.95)), (-1.7, -1.1, 9.5), (1.7, 2.3, 10.4), dark, 0.05)
    glass = M.material("glass", (0.02, 0.025, 0.05), 0.04, coat=1.0)
    mesh("barrel", cut(at(cylinder(2.35, 0.5, 0.1), (0, 4.9, 5.6), rot("x", 90)), at(cylinder(1.75, 1, 0.1), (0, 5.4, 5.6), rot("x", 90)), 0.1), (-2.5, 4.3, 3.1), (2.5, 5.6, 8.1), dark, 0.05)
    mesh("lens", at(ellipsoid(1.8, 0.55, 1.8), (0, 4.75, 5.6)), (-1.9, 4.1, 3.7), (1.9, 5.4, 7.5), glass, 0.05)
    mesh("led", at(ellipsoid(0.13, 0.1, 0.13), (4.0, -5.2, 7.9)), (3.7, -5.5, 7.6), (4.3, -5, 8.2), M.material("on", (1.0, 0.25, 0.08), emit=9), 0.02)


HEART = ["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"]


def board():
    """A small Linux board with a LED matrix, standing in the XZ plane and facing -Y."""
    pcb = M.material("pcb", (0.005, 0.10, 0.17), 0.35, coat=0.6)
    dark = M.material("chip", (0.018, 0.018, 0.02), 0.45)
    gold = M.material("gold", (0.9, 0.62, 0.25), 0.25, metal=1)
    tin = M.material("tin", (0.72, 0.73, 0.75), 0.28, metal=1)
    glow = M.material("glow", (0.35, 0.75, 1.0), emit=7)
    off = M.material("off", (0.45, 0.5, 0.55), 0.4)

    def b(name, x, z, w, h, d, mat, r=0.04, y=0.0):
        mesh(name, at(box(w / 2, d / 2, h / 2, r), (x, -0.1 - d / 2 - y, z)), (x - w / 2 - 0.1, -0.3 - d - y, z - h / 2 - 0.1), (x + w / 2 + 0.1, 0.1 - y, z + h / 2 + 0.1), mat, 0.04)

    plate = at(box(5.0, 0.1, 3.8, 0.09), (0, 0, 0))
    holes = join(*[at(cylinder(0.26, 1), (x, 0, z), rot("x", 90)) for x, z in ((-4.4, 3.2), (4.4, 2.0), (-4.4, -3.2), (4.4, -2.4))])
    mesh("pcb", cut(plate, holes), (-5.2, -0.2, -4), (5.2, 0.2, 4), pcb, 0.045)
    mesh("rings", both(cut(at(box(5.0, 0.115, 3.8, 0.05), (0, 0, 0)), holes), join(*[at(cylinder(0.42, 1), (x, 0, z), rot("x", 90)) for x, z in ((-4.4, 3.2), (4.4, 2.0), (-4.4, -3.2), (4.4, -2.4))])), (-5.2, -0.2, -4), (5.2, 0.2, 4), gold, 0.04)
    for z, n, x0 in ((3.35, 18, -3.6), (-3.35, 14, -1.6)):
        w = n * 0.4
        strip = at(box(w / 2, 0.55, 0.24, 0.03), (x0 + w / 2, -0.62, z))
        pins = join(*[at(box(0.09, 0.4, 0.09, 0.01), (x0 + 0.2 + i * 0.4, -1.2, z)) for i in range(n)])
        mesh("header", cut(strip, pins), (x0 - 0.1, -1.3, z - 0.4), (x0 + w + 0.1, 0, z + 0.4), dark, 0.03)
    b("usb", -4.6, 0.9, 1.3, 1.6, 0.6, tin, 0.18)
    b("cpu", -1.5, 0.9, 2.0, 2.0, 0.22, dark)
    b("mem", -1.7, -1.5, 1.7, 1.5, 0.2, dark)
    b("radio", 0.6, -2.0, 1.2, 1.2, 0.26, tin)
    b("coil", -3.4, -1.4, 0.9, 0.9, 0.45, dark, 0.12)
    r = np.random.default_rng(2)
    for i in range(26):
        x, z = r.uniform(-3.6, 0.9), r.uniform(-2.8, 2.8)
        if any(abs(x - a) < c + 0.25 and abs(z - e) < d + 0.25 for a, e, c, d in ((-1.5, 0.9, 1, 1), (-1.7, -1.5, 0.85, 0.75), (0.6, -2, 0.6, 0.6), (-3.4, -1.4, 0.45, 0.45))):
            continue
        b("part", x, z, 0.26, 0.15, 0.12, tin if i % 3 else dark, 0.02)
    for j in range(8):
        for i in range(9):
            lit = 1 <= j <= 6 and 1 <= i <= 7 and HEART[j - 1][i - 1] == "1"
            b("dot", 1.35 + i * 0.32, 2.3 - j * 0.46 + 0.1, 0.17, 0.27, 0.07, glow if lit else off, 0.02)


def globe(land, routes, home):
    """`land` is an equirectangular mask. Routes leave `home` (lon, lat)."""
    R = 5.0
    bpy.ops.mesh.primitive_uv_sphere_add(segments=160, ring_count=80, radius=R)
    ball = bpy.context.object
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new("earth")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    tex = n.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(land)
    tex.image.colorspace_settings.name = "Non-Color"
    mix = n.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    mix.inputs["A"].default_value = (0.012, 0.02, 0.04, 1)
    mix.inputs["B"].default_value = (0.62, 0.62, 0.60, 1)
    bump = n.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.08
    p = n["Principled BSDF"]
    p.inputs["Roughness"].default_value = 0.32
    p.inputs["Coat Weight"].default_value = 0.4
    l.new(tex.outputs["Color"], mix.inputs["Factor"])
    l.new(tex.outputs["Color"], bump.inputs["Height"])
    l.new(mix.outputs["Result"], p.inputs["Base Color"])
    l.new(bump.outputs["Normal"], p.inputs["Normal"])
    ball.data.materials.append(m)

    def on(lon, lat):
        # Blender's UV sphere puts longitude -180 at -X.
        a, b = math.radians(lon), math.radians(lat)
        return np.array([math.cos(b) * math.cos(a), math.cos(b) * math.sin(a), math.sin(b)])

    line = M.material("route", (1.0, 0.10, 0.02), emit=3.2)
    a = on(*home)
    ends = [a]
    for to in routes:
        c = on(*to)
        w = math.acos(np.clip(a @ c, -1, 1))
        pts = []
        for t in np.linspace(0, 1, 36):
            q = (math.sin((1 - t) * w) * a + math.sin(t * w) * c) / math.sin(w)
            pts.append(q * R * (1 + 0.42 * w * t * (1 - t) * 1.3))
        ends.append(c)
        lo, hi = np.min(pts, axis=0) - 0.2, np.max(pts, axis=0) + 0.2
        mesh("arc", tube(pts, 0.045), lo, hi, line, 0.05)
    for k, e in enumerate(ends):
        s = 0.2 if k == 0 else 0.13
        mesh("pin", at(ellipsoid(s, s, s), e * R), e * R - 0.3, e * R + 0.3, line, 0.03)


def globe_stand():
    tin = M.material("tin", (0.72, 0.73, 0.75), 0.28, metal=1)
    arc = [(5.45 * math.sin(math.radians(a)), 0, 5.45 * math.cos(math.radians(a))) for a in range(-2, 183, 5)]
    mesh("meridian", tube(arc, 0.13), (-0.6, -0.4, -5.8), (5.9, 0.4, 5.8), tin, 0.06)


def globe_foot():
    tin = M.material("tin", (0.72, 0.73, 0.75), 0.28, metal=1)
    mesh("foot", join(at(cylinder(2.5, 0.16, 0.12), (0, 0, 0.17)), capsule((0, 0, 0.2), (0, 0, 1.1), 0.3, 0.2), k=0.6), (-2.8, -2.8, -0.1), (2.8, 2.8, 1.5), tin, 0.06)


def earbuds():
    lid, seam = M.open_case()
    lid.rotation_euler = (math.radians(-104), 0, 0)
    for m in (-1, 1):
        bud = built("bud", M.pro_bud)
        bud.location = (m * 1.42, 0.1, seam - 0.05 + 0.5)
        bud.scale = (-m * M.SEAT, M.SEAT, M.SEAT)
