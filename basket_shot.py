"""Primer-style blob shoots a basketball into a hoop.
Headless render:
  blender -b --factory-startup --python basket_shot.py -- [frames|preview]
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix, Euler

HERE = os.path.dirname(os.path.abspath(__file__))
MODE = sys.argv[sys.argv.index("--")+1] if "--" in sys.argv else "preview"

# ------------------------------------------------------------------ basics
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

def srgb2lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def lin(rgb):
    return tuple(srgb2lin(v) for v in rgb)

def principled(name, base, rough=0.5, metallic=0.0, emit=None, emit_strength=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base, 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if emit is not None:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    mat.diffuse_color = (*(emit or base), 1)
    return mat

# ------------------------------------------------------------------ render config
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 24
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.render.fps = 24
scene.frame_start = 1
scene.frame_end = 120
scene.view_settings.view_transform = 'Standard'
scene.render.image_settings.file_format = 'PNG'
scene.render.film_transparent = False

world = bpy.data.worlds.new("World")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.027, 0.031, 0.035, 1)
bg.inputs[1].default_value = 1.0

# ------------------------------------------------------------------ court floor: thick floating half-court wood plate
COURT_X0, COURT_X1 = -5.26, 7.4          # half-court plate extent (baseline end at right)
COURT_HY, COURT_TH = 3.25, 0.95
COURT_CY = 0.30
COURT_HX = (COURT_X1 - COURT_X0) / 2
COURT_CX = (COURT_X0 + COURT_X1) / 2
COURT_TOP = 0.0
LINE_Z = 0.005

bpy.ops.mesh.primitive_cube_add(size=1, location=(COURT_CX, COURT_CY, COURT_TOP - COURT_TH / 2))
court = bpy.context.active_object
court.name = "CourtPlate"
court.scale = (COURT_X1 - COURT_X0, 2 * COURT_HY, COURT_TH)
bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
bev = court.modifiers.new("Bevel", 'BEVEL')
bev.width = 0.055
bev.segments = 3

fm = bpy.data.materials.new("Wood")
fm.use_nodes = True
nt = fm.node_tree
bsdf = nt.nodes["Principled BSDF"]
tc = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Rotation"].default_value = (0, 0, 0)
mp.inputs["Scale"].default_value = (1.0, 1.0, 1.0)   # narrow strips running along the court
nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
brick = nt.nodes.new("ShaderNodeTexBrick")
brick.offset = 0.5
brick.inputs["Color1"].default_value = (*lin((116, 97, 69)), 1)
brick.inputs["Color2"].default_value = (*lin((96, 78, 54)), 1)
brick.inputs["Mortar"].default_value = (*lin((48, 36, 24)), 1)
brick.inputs["Scale"].default_value = 1.0
brick.inputs["Mortar Size"].default_value = 0.0035
brick.inputs["Mortar Smooth"].default_value = 0.35
brick.inputs["Brick Width"].default_value = 1.05
brick.inputs["Row Height"].default_value = 0.115
nt.links.new(mp.outputs["Vector"], brick.inputs["Vector"])
# fine wood grain, stretched along the planks
gmp = nt.nodes.new("ShaderNodeMapping")
gmp.inputs["Scale"].default_value = (0.35, 2.5, 1.0)
nt.links.new(tc.outputs["Object"], gmp.inputs["Vector"])
noise = nt.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 4.0
noise.inputs["Detail"].default_value = 5.0
noise.inputs["Roughness"].default_value = 0.58
nt.links.new(gmp.outputs["Vector"], noise.inputs["Vector"])
ramp = nt.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.33
ramp.color_ramp.elements[0].color = (0.80, 0.80, 0.80, 1)
ramp.color_ramp.elements[1].position = 0.70
ramp.color_ramp.elements[1].color = (1.10, 1.07, 1.02, 1)
nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
mix = nt.nodes.new("ShaderNodeMixRGB")
mix.blend_type = 'MULTIPLY'
mix.inputs["Fac"].default_value = 0.85
nt.links.new(brick.outputs["Color"], mix.inputs["Color1"])
nt.links.new(ramp.outputs["Color"], mix.inputs["Color2"])
nt.links.new(mix.outputs["Color"], bsdf.inputs["Base Color"])
rough_ramp = nt.nodes.new("ShaderNodeValToRGB")
rough_ramp.color_ramp.elements[0].position = 0.25
rough_ramp.color_ramp.elements[0].color = (0.55, 0.55, 0.55, 1)
rough_ramp.color_ramp.elements[1].position = 0.75
rough_ramp.color_ramp.elements[1].color = (0.84, 0.84, 0.84, 1)
nt.links.new(noise.outputs["Fac"], rough_ramp.inputs["Fac"])
nt.links.new(rough_ramp.outputs["Color"], bsdf.inputs["Roughness"])
bump = nt.nodes.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.12
nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

edge_mat = bpy.data.materials.new("CourtEdge")
edge_mat.use_nodes = True
et = edge_mat.node_tree
eb = et.nodes["Principled BSDF"]
eb.inputs["Roughness"].default_value = 0.8
etc = et.nodes.new("ShaderNodeTexCoord")
emp = et.nodes.new("ShaderNodeMapping")
emp.inputs["Scale"].default_value = (1.6, 1.6, 16.0)
et.links.new(etc.outputs["Object"], emp.inputs["Vector"])
enoise = et.nodes.new("ShaderNodeTexNoise")
enoise.inputs["Scale"].default_value = 2.5
enoise.inputs["Detail"].default_value = 3.0
et.links.new(emp.outputs["Vector"], enoise.inputs["Vector"])
eramp = et.nodes.new("ShaderNodeValToRGB")
eramp.color_ramp.elements[0].position = 0.38
eramp.color_ramp.elements[0].color = (*lin((50, 35, 23)), 1)
eramp.color_ramp.elements[1].position = 0.70
eramp.color_ramp.elements[1].color = (*lin((102, 76, 50)), 1)
et.links.new(enoise.outputs["Fac"], eramp.inputs["Fac"])
et.links.new(eramp.outputs["Color"], eb.inputs["Base Color"])

court.data.materials.append(fm)
court.data.materials.append(edge_mat)
for p in court.data.polygons:
    p.material_index = 0 if p.normal.z > 0.9 else 1

# ------------------------------------------------------------------ court markings (painted lines)
line_mat = principled("CourtLine", lin((236, 231, 218)), rough=0.55)
key_mat = principled("KeyPaint", lin((88, 112, 130)), rough=0.62)
accent_mat = principled("CourtAccent", lin((176, 58, 50)), rough=0.55)
LINE_W = 0.10
MID_W = 0.072

def flat_poly(name, verts, mat):
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], [list(range(len(verts)))])
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob

def court_strip(name, x0, y0, x1, y1, width, mat=line_mat, z=LINE_Z):
    dx, dy = x1 - x0, y1 - y0
    ln = math.hypot(dx, dy)
    ux, uy = dx / ln, dy / ln
    px_, py_ = -uy * width / 2, ux * width / 2
    vs = [(x0 - px_, y0 - py_, z), (x1 - px_, y1 - py_, z),
          (x1 + px_, y1 + py_, z), (x0 + px_, y0 + py_, z)]
    return flat_poly(name, vs, mat)

def court_arc(name, cx, cy, r_in, r_out, a0, a1, mat=line_mat, seg=40, z=LINE_Z):
    verts = []
    for i in range(seg + 1):
        a = a0 + (a1 - a0) * i / seg
        ca, sa = math.cos(a), math.sin(a)
        verts.append((cx + r_in * ca, cy + r_in * sa, z))
        verts.append((cx + r_out * ca, cy + r_out * sa, z))
    faces = []
    for i in range(seg):
        j = 2 * i
        faces.append([j, j + 2, j + 3, j + 1])
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob

def court_line_ring(name, cx, cy, radius, width, mat=line_mat, seg=64):
    return court_arc(name, cx, cy, radius - width / 2, radius + width / 2,
                     0.0, 2 * math.pi, mat=mat, seg=seg)

BL_X = 6.62
LEFT_X = COURT_X0 + 0.36
SIDE_NEAR = COURT_CY - COURT_HY + 0.27
SIDE_FAR = COURT_CY + COURT_HY - 0.27

# boundary lines (half court: near, far, baseline, half-court line at left)
court_strip("LineNear", LEFT_X, SIDE_NEAR, BL_X, SIDE_NEAR, LINE_W)
court_strip("LineFar", LEFT_X, SIDE_FAR, BL_X, SIDE_FAR, LINE_W)
court_strip("LineLeft", LEFT_X, SIDE_NEAR, LEFT_X, SIDE_FAR, LINE_W)
court_strip("LineBaseline", BL_X, SIDE_NEAR, BL_X, SIDE_FAR, LINE_W)

# key / paint area
KEY_X0 = 0.82
KEY_Y0, KEY_Y1 = COURT_CY - 1.8, COURT_CY + 1.8
flat_poly("KeyFill", [(KEY_X0, KEY_Y0, 0.0025), (BL_X, KEY_Y0, 0.0025),
                      (BL_X, KEY_Y1, 0.0025), (KEY_X0, KEY_Y1, 0.0025)], key_mat)
court_strip("KeyTop", KEY_X0, KEY_Y1, BL_X, KEY_Y1, LINE_W)
court_strip("KeyBottom", KEY_X0, KEY_Y0, BL_X, KEY_Y0, LINE_W)
court_strip("KeyFreeThrow", KEY_X0, KEY_Y0, KEY_X0, KEY_Y1, LINE_W)
for i, lx in enumerate((5.05, 4.10, 3.15, 2.20)):
    court_strip(f"LaneMarkT{i}", lx, KEY_Y1 + 0.02, lx, KEY_Y1 + 0.30, MID_W)
    court_strip(f"LaneMarkB{i}", lx, KEY_Y0 - 0.02, lx, KEY_Y0 - 0.30, MID_W)
court_line_ring("FreeThrowCircle", KEY_X0, COURT_CY, 1.55, LINE_W)

# three-point line and restricted arc
RIM_X = 5.0
TP_R = 6.0
TP_DY = 2.55
TP_X = RIM_X - math.sqrt(TP_R * TP_R - TP_DY * TP_DY)
court_strip("ThreePtTop", TP_X, COURT_CY + TP_DY, BL_X, COURT_CY + TP_DY, LINE_W)
court_strip("ThreePtBottom", TP_X, COURT_CY - TP_DY, BL_X, COURT_CY - TP_DY, LINE_W)
ang_top = math.atan2(TP_DY, TP_X - RIM_X)
ang_bot = math.atan2(-TP_DY, TP_X - RIM_X)
court_arc("ThreePtArc", RIM_X, COURT_CY, TP_R - LINE_W / 2, TP_R + LINE_W / 2,
          ang_top, 2 * math.pi + ang_bot, mat=line_mat, seg=48)
court_arc("RestrictedArc", RIM_X, COURT_CY, 1.16, 1.24, math.pi / 2, 3 * math.pi / 2,
          mat=line_mat, seg=28)

# ------------------------------------------------------------------ blob body
mb = bpy.data.metaballs.new("BlobMB")
mb.resolution = 0.07
mb.render_resolution = 0.045
mb.threshold = 0.6
def add_ball(x, y, z, r):
    el = mb.elements.new()
    el.type = 'BALL'
    el.co = (x, y, z)
    el.radius = r / 0.574
    el.stiffness = 2.0
# Pear profile: a broad low bulb with a narrower domed top. Sits lower and
# tapers faster than the old egg, so the widest point is ~2/3 down.
add_ball(0, 0, 0.0, 2.30)
add_ball(0, 0, 0.0, 1.92)
add_ball(0, 0, 1.75, 1.52)
add_ball(0, 0, 2.9, 1.65)
add_ball(0, -0.05, 3.6, 1.30)
add_ball(0, -0.10, 4.65, 1.20)
add_ball(0, -0.15, 4.55, 0.60)
mbobj = bpy.data.objects.new("BlobMB", mb)
scene.collection.objects.link(mbobj)
bpy.context.view_layer.objects.active = mbobj
mbobj.select_set(True)
bpy.ops.object.convert(target='MESH')
blob = bpy.context.active_object
blob.name = "Blob"
for p in blob.data.polygons:
    p.use_smooth = True
sub = blob.modifiers.new("Subdiv", 'SUBSURF')
sub.levels = 1
sub.render_levels = 1
# apply subsurf + normalize size: height 1.9, base at z=0, centered x/y
bpy.ops.object.modifier_apply(modifier="Subdiv")
me = blob.data
zs = [v.co.z for v in me.vertices]
xs = [v.co.x for v in me.vertices]
ys = [v.co.y for v in me.vertices]
h = max(zs) - min(zs)
s = 1.9 / h
cx = (max(xs) + min(xs)) / 2
cy = (max(ys) + min(ys)) / 2
minz = min(zs)
BLOB_ROT_Z = Matrix.Rotation(math.radians(90), 3, 'Z')  # face (-Y) now points +X (to the right)
for v in me.vertices:
    v.co = BLOB_ROT_Z @ Vector(((v.co.x - cx) * s, (v.co.y - cy) * s, (v.co.z - minz) * s))
me.update()
BLOB_H = 1.9
BLOB_X, BLOB_Y = -2.7, 0.0          # behind the three-point arc
blob.location = (BLOB_X, BLOB_Y, 0.0)
blob_mat = principled("BlobBody", lin((84, 137, 177)), rough=0.5)
blob.data.materials.append(blob_mat)

# ------------------------------------------------------------------ blob face (raycast placement)
def surf_point(origin, direction):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    hit, loc, nrm, idx, obj, mat = scene.ray_cast(dg, Vector(origin), Vector(direction).normalized())
    if not hit:
        raise RuntimeError("no hit " + str(direction))
    return loc, nrm

def add_face_sphere(name, d, rad, mat, squash=(1, 1, 1), push=0.02):
    loc, nrm = surf_point((BLOB_X, BLOB_Y, 0.95), d)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=rad, location=loc + nrm * push)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = squash
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.materials.append(mat)
    ob.parent = blob
    ob.matrix_parent_inverse = blob.matrix_world.inverted()
    return ob

mouth_mat = principled("Mouth", (0.010, 0.008, 0.012), rough=0.4)
white_mat = principled("White", (0.9, 0.9, 0.95), rough=0.05,
                       emit=(0.95, 0.97, 1.0), emit_strength=2.5)
# Eyes: small flat matte dots flush with the surface, like the Primer blob in
# the "Why do things exist?" video. In the reference the eyes are ~0.13 of the
# body width at eye level, circular, spaced ~0.45 of that width apart, and
# read as painted dots: no thinning, no gloss highlight, no bead sticking out.
# So each eye is a thin lens aligned to the surface normal (flattened along it)
# and sunk in so only a shallow cap is proud of the skin. No catch-light
# spheres — a highlight is exactly what made the old eyes look wet and bulgy.
def add_face_dot(name, origin, d, rad, half_thick, mat, proud=0.006):
    loc, nrm = surf_point(origin, d)
    nrm = nrm.normalized()
    bpy.ops.mesh.primitive_uv_sphere_add(radius=rad, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    # Local X is the normal axis. Thin that axis, then orient it to the normal.
    ob.scale = (half_thick / rad, 1.0, 1.0)
    ob.rotation_mode = 'QUATERNION'
    ob.rotation_quaternion = Vector((1.0, 0.0, 0.0)).rotation_difference(nrm)
    # Sink the centre so only a shallow cap clears the skin: a painted dot,
    # not a bead. The rim is buried, which hides any shadow ring.
    ob.location = loc + nrm * (proud - half_thick)
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.materials.append(mat)
    ob.parent = blob
    ob.matrix_parent_inverse = blob.matrix_world.inverted()
    return ob

eye_mat = principled("Eye", (0.003, 0.003, 0.004), rough=1.0)
# Vertical placement from the pear reference: eye centres sit ~16% of the body
# height below the top (old placement was ~42% down, mid-body), and the pair is
# spaced ~0.49 of the body width at that height apart, with dots ~0.15 of that
# width across.
EYE_Z = BLOB_H * (1.0 - 0.162)      # ~1.59
EYE_Y = 0.170
EYE_R = 0.051
EYE_HALF = 0.010
eyeL = add_face_dot("EyeL", (BLOB_X, -EYE_Y, EYE_Z), (1.0, 0.0, 0.0), EYE_R, EYE_HALF, eye_mat)
eyeR = add_face_dot("EyeR", (BLOB_X, EYE_Y, EYE_Z), (1.0, 0.0, 0.0), EYE_R, EYE_HALF, eye_mat)
mouth = add_face_sphere("Mouth", (1.0, 0.0, 0.10), 0.10, mouth_mat, squash=(0.5, 1.25, 0.65), push=0.005)

# ------------------------------------------------------------------ basketball (Blendkit "Basketball" by Kin Chen, CC0)
BALL_R = 0.32
ball_asset = os.path.join(HERE, "assets", "blendkit_basketball.blend")
with bpy.data.libraries.load(ball_asset, link=False) as (data_from, data_to):
    data_to.objects = ["Basketball02"]
ball = data_to.objects[0]
scene.collection.objects.link(ball)
ball.parent = None
ball.name = "Ball"
ball.matrix_world = Matrix.Identity(4)
ball.rotation_mode = 'XYZ'
bme = ball.data
bn = len(bme.vertices)
bc = Vector((sum(v.co.x for v in bme.vertices) / bn,
             sum(v.co.y for v in bme.vertices) / bn,
             sum(v.co.z for v in bme.vertices) / bn))
bravg = sum((v.co - bc).length for v in bme.vertices) / bn
bs = BALL_R / bravg
for v in bme.vertices:
    v.co = (v.co - bc) * bs
bme.update()
for p in bme.polygons:
    p.use_smooth = True
ball.location = (BLOB_X, BLOB_Y, 2.2)

# ------------------------------------------------------------------ hoop (old outdoor hoop, modelled after CGTrader "Old Basketball Hoop Low-poly PBR")
HX, HY, HZ = 5.0, 0.30, 4.6          # rim centre; hoop faces -X (to the left, toward blob)
RIM_R = 0.50
BOARD_TH = 0.085
BOARD_W = 2.8
BOARD_H = 2.4
BOARD_FRONT = HX + RIM_R + 0.16      # front face of the backboard (faces -X)
BOARD_Y = HY
BOARD_Z0 = HZ + 0.06                 # bottom edge of the backboard
POLE_X = BOARD_FRONT + BOARD_TH + 0.42
POLE_Y = BOARD_Y

trim_mat = principled("BoardTrimRed", lin((146, 62, 57)), rough=0.6)
rim_mat = principled("RimRed", lin((176, 58, 50)), rough=0.38, metallic=0.15)
pole_mat = principled("PoleBlue", lin((46, 96, 118)), rough=0.45, metallic=0.15)
sleeve_mat = principled("PoleSleeveBlue", lin((54, 106, 128)), rough=0.45, metallic=0.15)
slab_mat = principled("ConcreteSlab", lin((192, 190, 190)), rough=0.85)
silver_mat = principled("BoltSilver", lin((168, 170, 174)), rough=0.32, metallic=0.9)
net_mat = principled("Net", lin((236, 234, 228)), rough=0.85)

def wood_material(name, light, dark, grain=9.0, across=0.55, rough=0.8):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, across, grain)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    n1 = nt.nodes.new("ShaderNodeTexNoise")
    n1.inputs["Scale"].default_value = 2.4
    n1.inputs["Detail"].default_value = 7.0
    n1.inputs["Roughness"].default_value = 0.62
    nt.links.new(mp.outputs["Vector"], n1.inputs["Vector"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.36
    ramp.color_ramp.elements[0].color = (*lin(dark), 1)
    ramp.color_ramp.elements[1].position = 0.68
    ramp.color_ramp.elements[1].color = (*lin(light), 1)
    nt.links.new(n1.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.15
    nt.links.new(n1.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mat.diffuse_color = (*lin(light), 1)
    return mat

wood_mat = wood_material("BoardWoodWeathered", (182, 176, 183), (110, 104, 114))
ply_mat = wood_material("BoardPlyBack", (176, 148, 108), (120, 96, 68), grain=7.0, across=0.5)

def box(name, loc, size, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        m = ob.modifiers.new("Bevel", 'BEVEL')
        m.width = bevel
        m.segments = 2
    ob.data.materials.append(mat)
    return ob

def cyl_between(name, p1, p2, radius, mat, verts=14):
    p1 = Vector(p1); p2 = Vector(p2)
    d = p2 - p1
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=d.length, vertices=verts,
                                        location=(p1 + p2) / 2)
    ob = bpy.context.active_object
    ob.name = name
    ob.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.materials.append(mat)
    return ob

def board_outline(inset=0.0, n_arch=24):
    w = BOARD_W / 2 - inset
    top = BOARD_H - inset
    arch_h = 1.28 - inset
    cham = 0.16
    z_straight = top - arch_h
    pts = [(-w + cham, inset), (w - cham, inset), (w, inset + cham), (w, z_straight)]
    for i in range(1, n_arch):
        a = math.pi * i / n_arch
        pts.append((w * math.cos(a), z_straight + arch_h * math.sin(a)))
    pts += [(-w, z_straight), (-w, inset + cham)]
    return pts

def make_board_slab(name, pts, x_front, thickness, mat):
    n = len(pts)
    verts = [(x_front, BOARD_Y + u, BOARD_Z0 + v) for (u, v) in pts] + \
            [(x_front + thickness, BOARD_Y + u, BOARD_Z0 + v) for (u, v) in pts]
    faces = [list(range(n)), list(range(2 * n - 1, n - 1, -1))]
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j, n + i])
    mesh = bpy.data.meshes.new(name + "Mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    bm = bmesh.new(); bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(mesh); bm.free()
    ob = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(ob)
    ob.data.materials.append(mat)
    return ob

# backboard: red trim slab + weathered grey face panel (front) + plywood back panel
make_board_slab("BoardTrim", board_outline(0.0), BOARD_FRONT, BOARD_TH, trim_mat)
make_board_slab("BoardFace", board_outline(0.085), BOARD_FRONT - 0.006, 0.03, wood_mat)
make_board_slab("BoardBack", board_outline(0.085), BOARD_FRONT + BOARD_TH - 0.024, 0.03, ply_mat)
front_face = BOARD_FRONT - 0.006

def bar(name, loc, size, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    b = bpy.context.active_object
    b.name = name
    b.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    b.data.materials.append(mat)
    return b

# red target rectangle on the face
TW, TH_T = 1.04, 1.36
tz0 = BOARD_Z0 + 0.14
tz1 = tz0 + TH_T
bar_x = front_face - 0.004
bar("TargetTop", (bar_x, BOARD_Y, tz1), (0.016, TW + 0.055, 0.055), trim_mat)
bar("TargetBot", (bar_x, BOARD_Y, tz0), (0.016, TW + 0.055, 0.055), trim_mat)
bar("TargetL", (bar_x, BOARD_Y - TW / 2, (tz0 + tz1) / 2), (0.016, 0.055, TH_T), trim_mat)
bar("TargetR", (bar_x, BOARD_Y + TW / 2, (tz0 + tz1) / 2), (0.016, 0.055, TH_T), trim_mat)

# rim
bpy.ops.mesh.primitive_torus_add(major_radius=RIM_R, minor_radius=0.032,
                                 major_segments=64, minor_segments=12,
                                 location=(HX, HY, HZ))
rim = bpy.context.active_object
rim.name = "Rim"
for p in rim.data.polygons:
    p.use_smooth = True
rim.data.materials.append(rim_mat)

# rim mount: red plate on the board face + red bracket to the rim + bolts
box("RimPlate", (front_face - 0.022, BOARD_Y, HZ + 0.05), (0.044, 0.34, 0.34), trim_mat)
box("RimBracket", (5.57, BOARD_Y, HZ + 0.035), (0.20, 0.16, 0.06), rim_mat)
for i, dy in enumerate((-0.115, 0.115)):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.022, depth=0.02, vertices=14,
                                        location=(front_face - 0.052, BOARD_Y + dy, HZ + 0.16),
                                        rotation=(0, math.radians(90), 0))
    b = bpy.context.active_object
    b.name = f"RimBolt{i}"
    b.data.materials.append(silver_mat)

# pole with lower sleeve and base
POLE_TOP = HZ + 1.25
bpy.ops.mesh.primitive_cylinder_add(radius=0.088, depth=POLE_TOP - 0.14, vertices=24,
                                    location=(POLE_X, POLE_Y, 0.14 + (POLE_TOP - 0.14) / 2))
pole = bpy.context.active_object
pole.name = "Pole"
for p in pole.data.polygons:
    p.use_smooth = True
pole.data.materials.append(pole_mat)
bpy.ops.mesh.primitive_cylinder_add(radius=0.128, depth=1.0, vertices=24,
                                    location=(POLE_X, POLE_Y, 0.14 + 0.5))
sleeve = bpy.context.active_object
sleeve.name = "PoleSleeve"
for p in sleeve.data.polygons:
    p.use_smooth = True
sleeve.data.materials.append(sleeve_mat)
bpy.ops.mesh.primitive_cone_add(radius1=0.128, radius2=0.088, depth=0.10, vertices=24,
                                location=(POLE_X, POLE_Y, 1.19))
cap = bpy.context.active_object
cap.name = "PoleSleeveTaper"
for p in cap.data.polygons:
    p.use_smooth = True
cap.data.materials.append(sleeve_mat)

# base slab + blue plate + bolts
box("HoopSlab", (POLE_X, POLE_Y, 0.05), (1.0, 1.0, 0.10), slab_mat, bevel=0.02)
box("HoopPlate", (POLE_X, POLE_Y, 0.12), (0.70, 0.70, 0.04), pole_mat)
for i, (dx, dy) in enumerate(((-0.255, -0.255), (0.255, -0.255), (-0.255, 0.255), (0.255, 0.255))):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.028, depth=0.018, vertices=14,
                                        location=(POLE_X + dx, POLE_Y + dy, 0.149))
    b = bpy.context.active_object
    b.name = f"BaseBolt{i}"
    b.data.materials.append(silver_mat)

# board-to-pole bracket on the back of the board
back_x = BOARD_FRONT + BOARD_TH
box("BackPlate", (back_x + 0.02, BOARD_Y, HZ + 0.50), (0.04, 0.40, 0.85), trim_mat)
box("BackBeam", ((back_x + POLE_X) / 2, BOARD_Y, HZ + 0.22), (POLE_X - back_x + 0.02, 0.16, 0.15), trim_mat)
for i, zc in enumerate((HZ + 0.22, HZ + 0.60)):
    bpy.ops.mesh.primitive_cylinder_add(radius=0.115, depth=0.075, vertices=24,
                                        location=(POLE_X, POLE_Y, zc))
    c = bpy.context.active_object
    c.name = f"PoleClamp{i}"
    for p in c.data.polygons:
        p.use_smooth = True
    c.data.materials.append(trim_mat)
for i, sy in enumerate((-1, 1)):
    cyl_between(f"BackRod{i}",
                (POLE_X, POLE_Y + sy * 0.09, HZ + 0.60),
                (back_x + 0.045, BOARD_Y + sy * 0.15, HZ + 0.84),
                0.018, silver_mat)

# net (tapered lattice cylinder, wireframe), with swish shape key
NSEG = 20
NET_RINGS = [(0.0, RIM_R - 0.02), (0.20, 0.425), (0.42, 0.375), (0.64, 0.325), (0.84, 0.285), (1.0, 0.255)]
NET_LEN = 0.82
nv = []
nf = []
for ri, (frac, rad) in enumerate(NET_RINGS):
    for si in range(NSEG):
        a = 2 * math.pi * si / NSEG + (math.pi / NSEG if ri % 2 else 0.0)
        nv.append((rad * math.cos(a), rad * math.sin(a), HZ - frac * NET_LEN))
for ri in range(len(NET_RINGS) - 1):
    for si in range(NSEG):
        a = ri * NSEG + si
        b = ri * NSEG + (si + 1) % NSEG
        c = (ri + 1) * NSEG + (si + 1) % NSEG
        d = (ri + 1) * NSEG + si
        nf.append((a, b, c, d))
nmesh = bpy.data.meshes.new("NetMesh")
nmesh.from_pydata(nv, [], nf)
nmesh.update()
net = bpy.data.objects.new("Net", nmesh)
net.location = (HX, HY, 0)
scene.collection.objects.link(net)
wire = net.modifiers.new("Wire", 'WIREFRAME')
wire.thickness = 0.0115
wire.use_even_offset = True
net.data.materials.append(net_mat)
for p in net.data.polygons:
    p.use_smooth = True

# swish shape key
net.shape_key_add(name="Basis", from_mix=False)
swish = net.shape_key_add(name="swish", from_mix=False)
swish.slider_min = -1.0
for ri, (frac, rad) in enumerate(NET_RINGS):
    k = frac ** 1.2
    for si in range(NSEG):
        idx = ri * NSEG + si
        x, y, z = nv[idx]
        pin = 1.0 - 0.55 * k
        swish.data[idx].co = (x * pin, y * pin, z - 0.30 * k)

# ------------------------------------------------------------------ score HUD (camera-parented text)
cam_data = bpy.data.cameras.new("Cam")
cam_data.lens = 36
cam = bpy.data.objects.new("Cam", cam_data)
scene.collection.objects.link(cam)
cam.location = (-0.4, -20.5, 13.0)
target = Vector((0.4, 0.3, 3.6))
cam.rotation_euler = (target - cam.location).to_track_quat('-Z', 'Y').to_euler()
scene.camera = cam
bpy.context.view_layer.update()

hud_mat = bpy.data.materials.new("HUD")
hud_mat.use_nodes = True
ntw = hud_mat.node_tree
for n in list(ntw.nodes):
    ntw.nodes.remove(n)
out = ntw.nodes.new("ShaderNodeOutputMaterial")
em = ntw.nodes.new("ShaderNodeEmission")
em.inputs[0].default_value = (1, 1, 1, 1)
em.inputs[1].default_value = 1.6
ntw.links.new(em.outputs[0], out.inputs[0])

def make_text(name, body, x, y, size=0.78):
    cu = bpy.data.curves.new(name, 'FONT')
    cu.body = body
    cu.size = size
    cu.align_x = 'CENTER'
    cu.align_y = 'CENTER'
    ob = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(ob)
    ob.parent = cam
    ob.location = (x, y, -8.0)
    ob.data.materials.append(hud_mat)
    try:
        ob.visible_shadow = False
    except Exception:
        pass
    return ob

H_OFF_X = 0.0
score5 = make_text("Score5", "5", -1.95, 1.72)
score6 = make_text("Score6", "6", -1.95, 1.72)   # 5 -> 6 at the swish
score8 = make_text("Score8", "8", 0.85, 1.72)
score6.scale = (0.001, 0.001, 0.001)

# ------------------------------------------------------------------ lights
def sun(name, loc, target, energy, color=(1, 1, 1), angle=0.12):
    ld = bpy.data.lights.new(name, 'SUN')
    ld.energy = energy
    ld.color = color
    ld.angle = angle
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return lo

def area(name, loc, target, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, 'AREA')
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    scene.collection.objects.link(lo)
    lo.location = loc
    lo.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    return lo

sun("Key", (-7, -9, 13), (0.5, 0.3, 0), 3.2, (1.0, 0.97, 0.92), 0.15)
area("Fill", (0, -12, 7), (0, 0, 1.5), 700, 10, (0.85, 0.9, 1.0))

# ------------------------------------------------------------------ animation
# ---- blob squash/stretch + jumps
def key_scale(ob, frame, sx, sy, sz):
    ob.scale = (sx, sy, sz)
    ob.keyframe_insert("scale", frame=frame)

def key_loc(ob, frame, loc):
    ob.location = loc
    ob.keyframe_insert("location", frame=frame)

# initial blob keys: (frame, sx, sy, sz, zloc, rot_y)
blob_keys = [
    (1, 1.00, 1.00, 1.00, 0.00, 0.0),
    (8, 1.03, 1.03, 0.96, 0.00, 0.0),
    (12, 1.00, 1.00, 1.00, 0.00, 0.0),
    (16, 1.00, 1.00, 1.00, 0.00, 0.0),
    (18, 1.14, 1.14, 0.70, 0.00, 0.0),
    (19, 1.14, 1.14, 0.70, 0.00, 0.0),
    (20, 0.86, 0.86, 1.32, 0.00, 0.0),   # "pretend arm" flick: stretch up as the ball leaves
    (22, 0.92, 0.92, 1.22, 0.00, 0.0),
    (26, 1.05, 1.05, 0.95, 0.00, 0.16),
    (30, 1.00, 1.00, 1.00, 0.00, 0.14),
    (40, 1.00, 1.00, 1.00, 0.00, 0.08),
    (48, 1.00, 1.00, 1.00, 0.00, 0.0),
    (56, 1.00, 1.00, 1.00, 0.00, 0.0),
    (59, 1.00, 1.00, 1.00, 0.00, 0.0),
    (60, 1.00, 1.00, 1.00, 0.00, 0.0),
    (61, 1.00, 1.00, 1.00, 0.00, 0.0),
    (63, 1.15, 1.15, 0.70, 0.00, 0.0),
    (66, 0.88, 0.88, 1.25, 0.45, 0.0),
    (71, 1.00, 1.00, 1.05, 1.50, 0.0),
    (76, 0.95, 0.95, 1.12, 0.60, 0.0),
    (78, 1.18, 1.18, 0.68, 0.00, 0.0),
    (82, 0.94, 0.94, 1.10, 0.55, 0.0),
    (86, 1.00, 1.00, 1.00, 0.95, 0.0),
    (90, 1.12, 1.12, 0.78, 0.00, 0.0),
    (94, 1.00, 1.00, 1.00, 0.00, 0.0),
    (109, 1.02, 1.02, 0.98, 0.00, 0.0),
    (120, 1.00, 1.00, 1.00, 0.00, 0.0),
]
blob.rotation_mode = 'XYZ'
for f, sx, sy, sz, zl, ry in blob_keys:
    blob.location = (BLOB_X, BLOB_Y, zl)
    blob.scale = (sx, sy, sz)
    blob.rotation_euler = (0.0, ry, 0.0)
    blob.keyframe_insert("location", frame=f)
    blob.keyframe_insert("scale", frame=f)
    blob.keyframe_insert("rotation_euler", frame=f)

# ---- ball trajectory
# No arm on the blob: the ball floats beside its waist (as if held by an invisible
# hand at wrist height), bobs gently, and is flicked toward the hoop on frame 20.
LAUNCH_F = 20
ARRIVE_F = 60
G = 9.8
FPS = 24.0
HOVER_X, HOVER_Y, HOVER_Z = BLOB_X + 1.15, -0.22, 0.95   # beside blob's right side, waist height (three-point range)
HOVER_BOB = 0.035                                 # gentle float bob amplitude
HOVER_PERIOD = 24.0
def hover_z(f):
    return HOVER_Z + HOVER_BOB * math.sin(2 * math.pi * (f - 1) / HOVER_PERIOD)
X0, Y0 = HOVER_X, HOVER_Y
z0 = hover_z(LAUNCH_F)
T_total = (ARRIVE_F - LAUNCH_F) / FPS
vx = (HX - X0) / T_total
vy = (HY - Y0) / T_total
vz = ((HZ - z0) + 0.5 * G * T_total * T_total) / T_total

# simulate after arrival
post = {}
x, y, z = HX, HY, HZ
vz_inst = vz - G * T_total
vx_post = 0.65
vz_post = vz_inst
sim_z = HZ
for f in range(ARRIVE_F + 1, 121):
    dt = 1.0 / FPS
    if sim_z > HZ - NET_LEN + 0.1:
        # inside net: drag
        vx_post *= 0.80
        vz_post = vz_post + (-1.4 - vz_post) * 0.35
    else:
        vz_post -= G * dt
    vx_post *= 0.985
    sim_z += vz_post * dt
    x += vx_post * dt
    # floor bounce
    if sim_z < BALL_R and vz_post < 0:
        sim_z = BALL_R
        vz_post = -vz_post * 0.58
        vx_post *= 0.72
        if abs(vz_post) < 0.4:
            vz_post = 0.0
    post[f] = (x, y, sim_z, vz_post)

ball.rotation_mode = 'XYZ'
spin = 0.0
for f in range(1, 121):
    if f < LAUNCH_F:
        # hovers beside blob's waist, bobbing at wrist height
        pos = (X0, Y0, hover_z(f))
        sxx = 0.0
    elif f <= ARRIVE_F:
        t = (f - LAUNCH_F) / FPS
        px = X0 + vx * t
        pz = z0 + vz * t - 0.5 * G * t * t
        py = Y0 + vy * t
        pos = (px, py, pz)
        sxx = -0.34
    else:
        px, py, pz, _ = post[f]
        pos = (px, py, pz)
        sxx = -0.12 if pz > BALL_R + 0.05 else -0.04
    ball.location = pos
    spin += sxx
    ball.rotation_euler = (0.0, spin, 0.0)
    ball.keyframe_insert("location", frame=f)
    ball.keyframe_insert("rotation_euler", frame=f)

# ---- net swish shape key animation
swish_keys = [(1, 0.0), (59, 0.0), (62, 0.9), (65, 1.0), (68, -0.3), (71, 0.25),
              (74, -0.1), (77, 0.05), (80, 0.0), (120, 0.0)]
for f, v in swish_keys:
    swish.value = v
    swish.keyframe_insert("value", frame=f)

# ---- score change 5 -> 6 at ARRIVE_F
def key_scale_hud(ob, frame, s):
    ob.scale = (s, s, s)
    ob.keyframe_insert("scale", frame=frame)

score5.scale = (1, 1, 1)
score5.keyframe_insert("scale", frame=1)
score5.keyframe_insert("scale", frame=ARRIVE_F)
score5.scale = (0.001, 0.001, 0.001)
score5.keyframe_insert("scale", frame=ARRIVE_F + 1)
score5.keyframe_insert("scale", frame=120)

key_scale_hud(score6, 1, 0.001)
key_scale_hud(score6, ARRIVE_F, 0.001)
key_scale_hud(score6, ARRIVE_F + 1, 0.15)
key_scale_hud(score6, ARRIVE_F + 3, 1.30)
key_scale_hud(score6, ARRIVE_F + 6, 1.0)
key_scale_hud(score6, 120, 1.0)

# make constant interpolation for hide/show jumps
for fc in (score5.animation_data.action.fcurves if hasattr(score5.animation_data.action, "fcurves") else []):
    pass

# blender 4.4+/5.x slotted actions: adjust via keyframe interpolation on specific frames
def set_const(ob, f_from, f_to):
    try:
        act = ob.animation_data.action
        # Blender 5: action -> layers -> strips -> channelbags
        fcurves = []
        if hasattr(act, "fcurves") and len(act.fcurves):
            fcurves = list(act.fcurves)
        else:
            for layer in act.layers:
                for strip in layer.strips:
                    for slot in act.slots:
                        cb = strip.channelbag(slot)
                        if cb:
                            fcurves.extend(cb.fcurves)
        for fc in fcurves:
            for kp in fc.keyframe_points:
                if f_from <= kp.co.x <= f_to:
                    kp.interpolation = 'CONSTANT'
    except Exception as e:
        print("set_const skip", e)
set_const(score5, ARRIVE_F, ARRIVE_F + 1)
set_const(score6, ARRIVE_F, ARRIVE_F + 1)

# ------------------------------------------------------------------ camera framing (lights static)
# slight camera drift for life: tiny push-in
cam_keys = [(1, (-0.4, -20.8, 13.13)), (60, (-0.4, -20.5, 13.0)), (120, (-0.4, -20.2, 12.87))]
for f, loc in cam_keys:
    cam.location = loc
    cam.keyframe_insert("location", frame=f)

# ------------------------------------------------------------------ save + render
log = lambda *a: print("[basket]", *a, flush=True)
blend_path = os.path.join(HERE, "basket_shot.blend")
if MODE == "frames":
    frames_dir = os.path.join(HERE, "frames")
    os.makedirs(frames_dir, exist_ok=True)
    scene.render.filepath = os.path.join(frames_dir, "f_")
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    bpy.ops.render.render(animation=True)
    log("FRAMES_DONE")
else:
    preview_dir = os.path.join(HERE, "preview")
    os.makedirs(preview_dir, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=blend_path)
    for f in (1, 18, 24, 34, 47, 60, 66, 90):
        scene.frame_set(f)
        scene.render.filepath = os.path.join(preview_dir, f"p{f:03d}.png")
        bpy.ops.render.render(write_still=True)
        log("PREVIEW", f)
    log("PREVIEW_DONE")
