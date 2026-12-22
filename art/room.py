"""The picture on top of the profile: a projector, a cow and four projects on a table.

blender -b -P art/room.py -- OUT_DIR [--px 1600] [--samples 128] [--slide -1] [--threads 0]
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import models as M  # noqa: E402
import objects as O  # noqa: E402

LLEIDA = (0.62, 41.6)
ROUTES = [(-74, 40.7), (-122, 37.4), (8.7, 50.1), (24.9, 60.2), (-6.3, 53.3), (-46.6, -23.5)]
# How strongly each slide lights the room.
POWER = [6.5, 3.2, 8.0]
TINT = [(1, 0.25, 0.08, 1), (1, 0.95, 0.85, 1), (0.1, 0.25, 1, 1)]


def light(name, loc, target, size, power, color):
    l = bpy.data.lights.new(name, "AREA")
    l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", size[0], size[1], power, color
    o = bpy.data.objects.new(name, l)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)


def plane(name, size, loc, turn, mat):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=turn)
    o = bpy.context.object
    o.name, o.scale = name, (*size, 1)
    o.data.materials.append(mat)
    return o


def screen():
    m = bpy.data.materials.new("screen")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    tex = n.new("ShaderNodeTexImage")
    out, emit, path, mix = n.new("ShaderNodeOutputMaterial"), n.new("ShaderNodeEmission"), n.new("ShaderNodeLightPath"), n.new("ShaderNodeMix")
    mix.inputs["B"].default_value = 1.0
    l.new(path.outputs["Is Camera Ray"], mix.inputs["Factor"])
    l.new(mix.outputs["Result"], emit.inputs["Strength"])
    l.new(tex.outputs["Color"], emit.inputs["Color"])
    l.new(emit.outputs[0], out.inputs["Surface"])
    return m, tex, mix


def beam():
    """Dust in the light: a frustum from the lens to the picture that only the camera sees."""
    x, z, w, h = -5.4, 16.4, 25.6, 9.6
    eye = (25.2, -0.6, 5.6)
    pts = [eye] + [(x + i * w, 14.8, z + j * h) for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    me = bpy.data.meshes.new("beam")
    me.from_pydata(pts, [], [(0, 1, 2), (0, 2, 3), (0, 3, 4), (0, 4, 1)])
    ob = bpy.data.objects.new("beam", me)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new("beam")
    m.use_nodes = True
    n, l = m.node_tree.nodes, m.node_tree.links
    n.clear()
    out, add, clear, emit = (n.new("ShaderNode" + k) for k in ("OutputMaterial", "AddShader", "BsdfTransparent", "Emission"))
    pos, dist, fall = n.new("ShaderNodeNewGeometry"), n.new("ShaderNodeVectorMath"), n.new("ShaderNodeMapRange")
    dist.operation = "DISTANCE"
    dist.inputs[1].default_value = eye
    fall.interpolation_type = "SMOOTHSTEP"
    fall.inputs["From Max"].default_value = 24
    fall.inputs["To Min"].default_value, fall.inputs["To Max"].default_value = 0.085, 0.0
    l.new(pos.outputs["Position"], dist.inputs[0])
    l.new(dist.outputs["Value"], fall.inputs["Value"])
    l.new(fall.outputs["Result"], emit.inputs["Strength"])
    l.new(emit.outputs[0], add.inputs[0])
    l.new(clear.outputs[0], add.inputs[1])
    l.new(add.outputs[0], out.inputs["Surface"])
    me.materials.append(m)
    ob.visible_diffuse = ob.visible_glossy = ob.visible_shadow = False
    return emit


def place(ob, loc, turn=0.0, size=1.0, tilt=0.0):
    ob.location, ob.scale = loc, (size,) * 3
    ob.rotation_euler = (math.radians(tilt), 0, math.radians(turn))


# object, wall colour, light it gives, camera target and distance, turn, size, extra height
TILES = {
    "monolith": (["projector"], (20, 17, 16), 6.0, (0, 5.6), 38, 180 + 28, 1.0),
    "podstudio": (["buds"], (255, 84, 38), 2.2, (0, 3.4), 23, -14, 1.2),
    "trashuq": (["board"], (243, 239, 230), 1.5, (0, 3.9), 25, 16, 1.05),
    "egressmap": (["ball", "meridian", "stand"], (36, 92, 255), 2.2, (0, 6.4), 40, None, 1.0),
}


def tile(opt, out, tex, mix, wall, cam):
    """One object by itself, in front of a wall of one colour."""
    s = bpy.context.scene
    name = list(TILES)[opt["--tile"]]
    keep, colour, power, (x, z), dist, turn, size = TILES[name]
    for root in keep:
        o = bpy.data.objects["root-" + root]
        o.location.x, o.location.y = 0, 0
        if turn is not None:
            o.rotation_euler.z = math.radians(turn)
    bpy.data.objects["beam"].hide_render = bpy.data.objects["wall"].hide_render = True
    # Only the object and its shadow: cards.py puts the flat colour behind.
    s.render.film_transparent = True
    bpy.data.objects["table"].is_shadow_catcher = True
    wall.visible_camera = False
    im = bpy.data.images.new("flat", 4, 4)
    im.generated_color = (*[(c / 255 / 12.92 if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4) for c in colour], 1)
    im.colorspace_settings.name = "Non-Color"
    tex.image = im
    mix.inputs["A"].default_value = power
    wall.scale, wall.location = (160, 90, 1), (0, 24, 30)
    if name == "monolith":
        # The lamp is on: bright in the middle, dark glass at the edge.
        t = bpy.data.materials["glass"].node_tree
        g, face, fall = t.nodes["Principled BSDF"].inputs, t.nodes.new("ShaderNodeTexCoord"), t.nodes.new("ShaderNodeMapRange")
        far = t.nodes.new("ShaderNodeVectorMath")
        far.operation = "DISTANCE"
        far.inputs[1].default_value = (0, 5.3, 5.6)
        fall.interpolation_type = "SMOOTHERSTEP"
        fall.inputs["From Min"].default_value, fall.inputs["From Max"].default_value = 0.25, 1.75
        fall.inputs["To Min"].default_value, fall.inputs["To Max"].default_value = 3.0, 0.0
        t.links.new(face.outputs["Object"], far.inputs[0])
        t.links.new(far.outputs["Value"], fall.inputs["Value"])
        t.links.new(fall.outputs["Result"], g["Emission Strength"])
        g["Emission Color"].default_value = (1, 0.66, 0.34, 1)
    cam.data.lens = 60
    cam.location = (x, -dist, z + dist * 0.16)
    cam.rotation_euler = (Vector((x, 0, z + dist * 0.06)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    for l in ("fill", "edge"):
        bpy.data.lights[l].energy *= {"podstudio": 2.5, "trashuq": 2.9, "egressmap": 3.2, "monolith": 2.7}[name]
    s.render.resolution_x, s.render.resolution_y = opt["--px"], round(opt["--px"] * 0.8)
    s.render.filepath = os.path.join(out, f"{name}.png")
    bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1 :]
    out = args.pop(0)
    opt = {"--px": 1600, "--samples": 128, "--slide": -1, "--tile": -1, "--threads": 0}
    while args:
        key = args.pop(0)
        opt[key] = int(args.pop(0))
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    only = list(TILES.values())[opt["--tile"]][0] if opt["--tile"] >= 0 else None

    def put(name, build, *where):
        if only is None or name in only:
            place(O.built("root-" + name, build), *where)

    put("cow", O.cow, (-18.2, 1.0, 0), 12, 1.08)
    put("board", O.board, (-5.6, 2.6, 3.9), 9, 1.05, -12)
    put("buds", O.earbuds, (5.2, -2.0, 2.7), -10, 1.2)
    put("ball", lambda: O.globe(HERE + "/land.png", ROUTES, LLEIDA), (16.0, 3.6, 6.9), -90 + 6, 1.0, 16)
    put("meridian", O.globe_stand, (16.0, 3.6, 6.9), -10)
    put("stand", O.globe_foot, (16.0, 3.6, 0), 0)
    put("projector", O.projector, (28.6, -5.0, 0), 38, 0.98)

    wall = M.material("wall", (0.13, 0.105, 0.095), 0.9)
    table = M.material("table", (0.055, 0.05, 0.048), 0.33)
    plane("wall", (200, 90), (0, 15, 20), (math.radians(90), 0, 0), wall)
    plane("table", (200, 90), (0, -30, 0), (0, 0, 0), table)
    mat, tex, mix = screen()
    plane("screen", (51.2, 19.2), (-5.4, 14.9, 16.4), (math.radians(90), 0, 0), mat)

    light("fill", (-14, -34, 26), (0, 0, 3), (26, 14), 9500, (1.0, 0.93, 0.86))
    light("edge", (44, -2, 20), (4, -4, 2), (5, 14), 2600, (0.82, 0.9, 1.0))
    dust = beam()
    s.world = bpy.data.worlds.new("w")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs[0].default_value = (0.5, 0.55, 0.65, 1)
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.03

    cam = bpy.data.cameras.new("c")
    cam.lens, cam.sensor_width = 70, 36
    c = bpy.data.objects.new("c", cam)
    c.location = (4.4, -131, 18)
    c.rotation_euler = (Vector((4.4, 0, 12.6)) - c.location).to_track_quat("-Z", "Y").to_euler()
    s.collection.objects.link(c)
    s.camera = c

    s.render.engine = "CYCLES"
    s.render.threads_mode, s.render.threads = "FIXED", opt["--threads"] or max(1, (os.cpu_count() or 4) * 3 // 4)
    s.cycles.samples = opt["--samples"]
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 6
    s.render.use_persistent_data = True
    s.view_settings.view_transform = "Standard"
    if opt["--tile"] >= 0:
        return tile(opt, out, tex, mix, bpy.data.objects["screen"], c)
    s.render.resolution_x, s.render.resolution_y = opt["--px"], round(opt["--px"] * 0.47)
    for n, power in enumerate(POWER):
        if opt["--slide"] not in (-1, n):
            continue
        tex.image = bpy.data.images.load(HERE + f"/slide{n}.png")
        mix.inputs["A"].default_value = power
        dust.inputs["Color"].default_value = TINT[n]
        s.render.filepath = os.path.join(out, f"room{n}.png")
        bpy.ops.render.render(write_still=True)


main()
