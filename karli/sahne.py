"""Karlı gece köy yolu + kar küreme kamyonu (tamamı kodla modellenir). blender 5.3 bpy, Cycles CPU."""
import bpy, bmesh, math, random, sys, json, time, numpy as np
from mathutils import Vector, Matrix, noise
A = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
SHOT = A.get("shot", "a"); FR = A.get("kare", [0]); OUT = A.get("out", "/tmp/w/r"); RX = A.get("rx", 540); SPP = A.get("spp", 48)
FPS = 30
R = random.Random(5)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; COL = S.collection

# ---------- malzemeler ----------
def mat(ad, renk, rough=.6, metal=0, emit=None, guc=0, coat=0):
    m = bpy.data.materials.new(ad); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*renk, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if coat: b.inputs["Coat Weight"].default_value = coat
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = guc
    return m

def gurultu_bump(m, olcek, guc, mesafe=.05, detay=6, renk=None):
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord"); n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = olcek; n.inputs["Detail"].default_value = detay
    nt.links.new(tc.outputs["Object"], n.inputs["Vector"])
    bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = guc; bp.inputs["Distance"].default_value = mesafe
    nt.links.new(n.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    if renk:
        r = nt.nodes.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].position = .35; r.color_ramp.elements[1].position = .68
        r.color_ramp.elements[0].color = (*renk[0], 1); r.color_ramp.elements[1].color = (*renk[1], 1)
        nt.links.new(n.outputs["Fac"], r.inputs["Fac"]); nt.links.new(r.outputs["Color"], b.inputs["Base Color"])
    return m

def karli(m, esik=.35, yumusak=.25, olcek=6):
    """Yüzeyin yukarı bakan kısmını karla kaplar."""
    nt = m.node_tree; L = nt.links; b = nt.nodes["Principled BSDF"]
    out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
    k = nt.nodes.new("ShaderNodeBsdfPrincipled"); k.inputs["Base Color"].default_value = (.86, .9, .96, 1); k.inputs["Roughness"].default_value = .55
    g = nt.nodes.new("ShaderNodeNewGeometry"); s = nt.nodes.new("ShaderNodeSeparateXYZ"); L.new(g.outputs["Normal"], s.inputs[0])
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = olcek; L.new(g.outputs["Position"], n.inputs["Vector"])
    a = nt.nodes.new("ShaderNodeMath"); a.operation = "MULTIPLY_ADD"; L.new(n.outputs["Fac"], a.inputs[0]); a.inputs[1].default_value = .7; L.new(s.outputs["Z"], a.inputs[2])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.inputs["From Min"].default_value = esik + .35; mr.inputs["From Max"].default_value = esik + .35 + yumusak
    L.new(a.outputs[0], mr.inputs["Value"])
    mx = nt.nodes.new("ShaderNodeMixShader"); L.new(mr.outputs["Result"], mx.inputs[0]); L.new(b.outputs[0], mx.inputs[1]); L.new(k.outputs[0], mx.inputs[2])
    L.new(mx.outputs[0], out.inputs["Surface"]); return m

KAR = gurultu_bump(mat("kar", (.84, .89, .96), .5), 9, .55, .06, 8)
KARTOP = gurultu_bump(mat("kartop", (.86, .9, .97), .55), 5, .4, .05, 6)
YOL = gurultu_bump(mat("yol", (.5, .55, .62), .5), 3.4, .75, .07, 10, ((.46, .50, .57), (.82, .87, .94)))
AHSAP = karli(gurultu_bump(mat("ahsap", (.12, .06, .03), .75), 7, .5, .02, 6, ((.06, .03, .016), (.19, .1, .05))), .62)
TAS = karli(gurultu_bump(mat("tas", (.25, .24, .23), .85), 3.2, .9, .08, 3, ((.10, .10, .10), (.34, .32, .30))), .55)
def CAM(g, c=(1, .55, .2)):
    m = mat("pencere", (.02, .02, .02), .2, 0, c, g); nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (7, 7, .6); L.new(tc.outputs["Object"], mp.inputs[0])
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.3; n.inputs["Detail"].default_value = 3; L.new(mp.outputs[0], n.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB"); L.new(n.outputs["Fac"], cr.inputs[0]); e = cr.color_ramp.elements; e[0].position = .33; e[0].color = (.42, .13, .02, 1); e[1].position = .66; e[1].color = (1, .60, .22, 1); L.new(cr.outputs[0], b.inputs["Emission Color"]); return m
DEMIR = karli(mat("demir", (.02, .02, .022), .5, .6), .6)
IGNE = karli(gurultu_bump(mat("igne", (.015, .045, .025), .8), 12, .5, .03), .10, .3, 3)
GOVDE = mat("govde", (.05, .032, .02), .9)
TURUNCU = karli(gurultu_bump(mat("turuncu", (.86, .22, .015), .33, 0, coat=.4), 4, .06, .01), .80, .12, 9)
SIYAH = mat("siyah", (.015, .015, .017), .55)
LASTIK = karli(gurultu_bump(mat("lastik", (.02, .02, .02), .9), 14, .8, .03), .35, .3, 14)
CAMM = mat("cam", (.012, .016, .022), .08, 0, coat=1)
CELIK = mat("celik", (.45, .47, .5), .3, .9)
BEYAZ = mat("beyazserit", (.85, .85, .85), .4); KIRM = mat("kirmizi", (.62, .02, .015), .4)
FAR = mat("far", (1, 1, 1), .3, 0, (1, .93, .80), 90)
SIS = mat("sis", (1, 1, 1), .3, 0, (1, .85, .6), 30)
TEPE = mat("tepe", (1, .4, 0), .3, 0, (1, .36, .02), 60)
STOP = mat("stop", (.5, 0, 0), .3, 0, (1, .02, .01), 4)
LAMBA = mat("lamba", (1, .7, .35), .3, 0, (1, .58, .22), 26)

# ---------- yardımcılar ----------
def nesne(ad, v, f, m, puruz=False, parent=None):
    me = bpy.data.meshes.new(ad); me.from_pydata(v, [], f); me.materials.append(m); me.update()
    if puruz: me.shade_smooth()
    o = bpy.data.objects.new(ad, me); COL.objects.link(o); o.parent = parent; return o

def kutu(x0, y0, z0, x1, y1, z1, m, parent=None, pah=0, ad="kutu"):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = Vector(((x0 + x1) / 2 + v.co.x * (x1 - x0), (y0 + y1) / 2 + v.co.y * (y1 - y0), (z0 + z1) / 2 + v.co.z * (z1 - z0)))
    if pah: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=pah, segments=3, affect="EDGES", profile=.6)
    me = bpy.data.meshes.new(ad); bm.to_mesh(me); bm.free(); me.materials.append(m)
    if pah: me.shade_smooth()
    o = bpy.data.objects.new(ad, me); COL.objects.link(o); o.parent = parent; return o

def silindir(c, r, h, eks, m, parent=None, n=28, pah=.0, r2=None):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=h)
    if pah: bmesh.ops.bevel(bm, geom=[e for e in bm.edges if len(e.link_faces) == 2 and any(len(f.verts) > 4 for f in e.link_faces)], offset=pah, segments=2, affect="EDGES")
    rot = {"x": Matrix.Rotation(math.pi / 2, 4, "Y"), "y": Matrix.Rotation(math.pi / 2, 4, "X"), "z": Matrix()}[eks]
    bm.transform(Matrix.Translation(c) @ rot); me = bpy.data.meshes.new("sil"); bm.to_mesh(me); bm.free(); me.materials.append(m)
    for p in me.polygons: p.use_smooth = len(p.vertices) == 4
    o = bpy.data.objects.new("sil", me); COL.objects.link(o); o.parent = parent; return o

def kar_yigin(x0, y0, x1, y1, z, h, m=KARTOP, parent=None, res=.09, tohum=0, sark=.05):
    """Üst yüzeye yumuşak, kenarları yuvarlak kar yastığı."""
    nx, ny = max(4, int((x1 - x0) / res)), max(4, int((y1 - y0) / res)); v = []; f = []
    for j in range(ny + 1):
        for i in range(nx + 1):
            u, w = i / nx, j / ny; kx, ky = min(u, 1 - u) * (x1 - x0), min(w, 1 - w) * (y1 - y0)
            e = min(1, min(kx, ky) / (h * .9)); e = math.sqrt(max(0, 1 - (1 - e) ** 2))
            x, y = x0 - sark + u * (x1 - x0 + 2 * sark), y0 - sark + w * (y1 - y0 + 2 * sark)
            n = noise.noise((x * 1.3 + tohum, y * 1.3, 3.1)) * .35 + noise.noise((x * 4 + tohum, y * 4, 1)) * .1
            v.append((x, y, z + e * h * (1 + n) - (1 - e) * .06))
    for j in range(ny):
        for i in range(nx): a = j * (nx + 1) + i; f.append((a, a + 1, a + nx + 2, a + nx + 1))
    return nesne("karyigin", v, f, m, True, parent)

# ---------- zemin: kamera (0,0), yol +y yönünde hafif kıvrılır ----------
def yol_x(y): return -1.1 - .00055 * max(0, y - 6) ** 2 * 6 * .55 if y > 6 else -1.1
YG = 2.9  # yol yarı genişliği
def zem_h(x, y):
    d = abs(x - yol_x(y)); n = noise.noise((x * .23, y * .23, 0)); n2 = noise.noise((x * .9, y * .9, 5)); n3 = noise.noise((x * 2.6, y * 2.6, 9))
    if d < YG:
        iz = 0
        for t in (-1.0, 1.0):
            q = (x - yol_x(y) - t) / .33; iz -= .055 * math.exp(-q * q)
        return iz + n2 * .02 + n3 * .012 + .05 * (d / YG) ** 4
    s = min(1, (d - YG) / .9); s = s * s * (3 - 2 * s)
    kenar = .62 * s * math.exp(-max(0, d - YG - .9) * .35)          # küreme sırtı
    return .05 + kenar * (1 + n2 * .7 + n3 * .35) + s * (.28 + n * .35 + n2 * .10) + max(0, d - 9) * .10 * (1 + n * .5) + n3 * .03 * s

def zemin():
    xs = np.concatenate([np.arange(-46, -9, .55), np.arange(-9, 7, .10), np.arange(7, 46, .55)])
    ys = np.concatenate([np.arange(-4, 16, .10), np.arange(16, 42, .24), np.arange(42, 120, .9)])
    v = [(x, y, zem_h(x, y)) for y in ys for x in xs]; nx = len(xs); f = []; mi = []
    for j in range(len(ys) - 1):
        for i in range(nx - 1):
            a = j * nx + i; f.append((a, a + 1, a + nx + 1, a + nx))
            mi.append(1 if abs((xs[i] + xs[i + 1]) / 2 - yol_x(ys[j])) < YG - .1 else 0)
    o = nesne("zemin", v, f, KAR, True); o.data.materials.append(YOL); o.data.polygons.foreach_set("material_index", mi)

# ---------- karlı çam ----------
def cam_mesh(tohum, boy=7.0, detay=1.0):
    r = random.Random(tohum); v = []; f = []; vk = []; fk = []
    kat = int(17 * detay)
    for k in range(kat):
        t = k / (kat - 1); z = boy * (.10 + .86 * t); Rk = boy * .30 * (1 - t) ** .85 + .10
        n = max(5, int((15 - 7 * t)))
        for i in range(n):
            a = 2 * math.pi * (i + r.random() * .8) / n; L = Rk * r.uniform(.78, 1.12); dus = L * r.uniform(.42, .62); gen = L * r.uniform(.20, .28) + .05
            ca, sa = math.cos(a), math.sin(a); seg = 6; base = len(v); bk = len(vk)
            for s in range(seg + 1):
                u = s / seg; rr = L * u; zz = z - dus * u ** 1.5 + .10 * math.sin(u * math.pi) * L * .5; w = gen * math.sin(min(1, u * 1.25 + .12) * math.pi * .86) ** .8 * (1 - .15 * u) + .015
                jj = r.uniform(.8, 1.2)
                for q, yy in ((-1, -.16), (-.5, -.02), (0, .07), (.5, -.02), (1, -.16)):
                    x = rr * ca - q * w * jj * sa; y = rr * sa + q * w * jj * ca
                    v.append((x, y, zz + yy * w * 2.2 + r.uniform(-.02, .02)))
                    if abs(q) <= .5 or True:
                        qq = q * .80; h = (.10 + .11 * (L / (boy * .3))) * (1 - (abs(q)) ** 2.4) * math.sin(min(1, u * .95 + .08) * math.pi) ** .55
                        vk.append((rr * ca - qq * w * jj * sa, rr * sa + qq * w * jj * ca, zz + yy * w * 2.0 + h * r.uniform(.8, 1.15) - .012))
            for s in range(seg):
                for q in range(4):
                    b = base + s * 5 + q; f.append((b, b + 1, b + 6, b + 5)); b = bk + s * 5 + q; fk.append((b, b + 1, b + 6, b + 5))
    me = bpy.data.meshes.new("cam"); nv = len(v); me.from_pydata(v + vk, [], f + [tuple(i + nv for i in q) for q in fk])
    me.materials.append(IGNE); me.materials.append(KARTOP); me.polygons.foreach_set("material_index", [0] * len(f) + [1] * len(fk)); me.shade_smooth(); me.update(); return me

def camlar():
    ms = [cam_mesh(s) for s in range(4)]; gm = bpy.data.meshes.new("g")
    bm = bmesh.new(); bmesh.ops.create_cone(bm, segments=10, radius1=.16, radius2=.05, depth=3); bm.transform(Matrix.Translation((0, 0, 1.2))); bm.to_mesh(gm); bm.free(); gm.materials.append(GOVDE)
    yer = [(-7.2, 13, 1.05), (-9.5, 19, 1.35), (-7.9, 26, 1.1), (4.6, 24.5, 1.15), (7.4, 21, 1.4), (9.5, 29, 1.5), (-12.5, 12, 1.3), (5.2, 33, 1.2), (-12.5, 27, 1.5)]
    r = random.Random(2)
    for _ in range(150):
        y = r.uniform(34, 105); x = r.uniform(-44, 40)
        if abs(x - yol_x(y)) > 5.5: yer.append((x, y, r.uniform(1.0, 2.0)))
    for i, (x, y, s) in enumerate(yer):
        for me in (ms[i % 4], gm):
            o = bpy.data.objects.new("cam", me); COL.objects.link(o); o.location = (x, y, zem_h(x, y) - .15); o.scale = (s * r.uniform(.9, 1.1), s * r.uniform(.9, 1.1), s); o.rotation_euler = (r.uniform(-.03, .03), r.uniform(-.03, .03), r.uniform(0, 6.28))

# ---------- köy evi (sağda) ----------
def ev(px, py, rot, olc=1.0, isik=14, detay=True, tohum=0):
    p = bpy.data.objects.new("ev", None); COL.objects.link(p); p.location = (px, py, zem_h(px, py) - .1); p.rotation_euler[2] = rot; p.scale = (olc,) * 3
    X, Y, T, Z = 2.6, 3.4, 1.0, 4.2
    kutu(-X, -Y, -1, X, Y, T, TAS, p, .04)
    if detay:
        n = 17
        for i in range(n):
            z0 = T + i * (Z - T) / n; h = (Z - T) / n
            kutu(-X - .03, -Y - .03, z0, X + .03, Y + .03, z0 + h * .93, AHSAP, p, .035)
    else: kutu(-X, -Y, T, X, Y, Z, AHSAP, p)
    # çatı + kalın kar
    e, c = .75, 2.0
    vs = []; 
    for yy in (-Y - e, Y + e):
        for dz in (0, .14): vs += [(-X - e, yy, Z - .35 + dz), (0, yy, Z + c + dz), (X + e, yy, Z - .35 + dz)]
    nesne("cati", vs, [(0, 1, 4, 3), (1, 2, 5, 4), (6, 7, 10, 9), (7, 8, 11, 10), (3, 4, 10, 9), (4, 5, 11, 10), (0, 1, 7, 6), (1, 2, 8, 7), (0, 3, 9, 6), (2, 5, 11, 8)], AHSAP, parent=p)
    # üçgen alınlık
    for yy in (-Y, Y): nesne("alin", [(-X, yy, Z - .02), (X, yy, Z - .02), (0, yy, Z + c * .80)], [(0, 1, 2)], AHSAP, parent=p)
    nu, nv = 44, 60; v = []; f = []; h = .52
    for j in range(nv + 1):
        for i in range(nu + 1):
            u = i / nu * 2 - 1; w = j / nv; yy = -Y - e - .10 + w * (2 * Y + 2 * e + .20); x = u * (X + e + .12)
            taban = Z + c + .14 - abs(u) * (c + .35) - (.0 if abs(u) < .9 else (abs(u) - .9) * 1.0)
            k1 = min(1, (1 - abs(u)) * (X + e) / .42); k2 = min(1, min(w, 1 - w) * (2 * Y) / .42)
            ek = math.sqrt(max(0, 1 - (1 - min(k1, k2)) ** 2)); nn = noise.noise((x * .8 + tohum, yy * .8, 2)) * .3 + noise.noise((x * 2.7, yy * 2.7 + tohum, 7)) * .10
            tepe = -.10 * math.exp(-(u * 6) ** 2)
            v.append((x, yy, taban + ek * h * (1 + nn) + tepe - (1 - ek) * .12))
    for j in range(nv):
        for i in range(nu): a = j * (nu + 1) + i; f.append((a, a + 1, a + nu + 2, a + nu + 1))
    nesne("catikar", v, f, KARTOP, True, p)
    # sarkıt buzlar
    if detay:
        buz = mat("buz", (.75, .88, 1), .08, 0); buz.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = .8
        rr = random.Random(tohum)
        for sx in (-1, 1):
            for i in range(46):
                L = rr.uniform(.08, .5) ** 1.1; yy = -Y - e + .1 + rr.random() * (2 * Y + 2 * e - .2); silindir((sx * (X + e + .03), yy, Z - .38 - L / 2), .006, L, "z", buz, p, 6, r2=rr.uniform(.018, .034))
        for i in range(60):
            u = rr.uniform(-1, 1); L = rr.uniform(.06, .42); silindir((u * (X + e), -Y - e - .02, Z + c - abs(u) * (c + .35) - L / 2), .006, L, "z", buz, p, 6, r2=rr.uniform(.016, .03))
    # pencereler: sıcak ışık
    def pencere(eks, a, z, g=.95, y=1.15):
        W = CAM(isik)
        for s in ([-1] if eks == "y" else [-1, 1]):
            if eks == "y": q = lambda x0, z0, x1, z1, d0, d1, m: kutu(a + x0, -Y - d1, z + z0, a + x1, -Y - d0, z + z1, m, p, .01)
            else: q = lambda x0, z0, x1, z1, d0, d1, m, s=s: kutu(min(s * (X + d0), s * (X + d1)), a + x0, z + z0, max(s * (X + d0), s * (X + d1)), a + x1, z + z1, m, p, .01)
            q(-g / 2, 0, g / 2, y, .02, .045, W)
            for k in (-g / 2 - .06, -.025, g / 2 - .0): q(k, -.05, k + .06, y + .05, .04, .09, SIYAH if False else AHSAP)
            for k in (-.06, y * .5, y): q(-g / 2 - .06, k, g / 2 + .06, k + .055, .04, .10, AHSAP)
            q(-g / 2 - .14, -.13, g / 2 + .14, -.05, .03, .24, AHSAP); q(-g / 2 - .13, -.05, g / 2 + .13, .06, .05, .25, KARTOP)
    pencere("y", -1.25, 1.75); pencere("y", 1.25, 1.75); pencere("y", 0, 4.05, .7, .75)
    pencere("x", -1.7, 1.75); pencere("x", .2, 1.75); pencere("x", 2.0, 1.75)
    kutu(.9, .8, 5, 1.5, 1.4, 7.0, TAS, p, .03); kar_yigin(.86, .76, 1.54, 1.44, 7.0, .25, parent=p)
    return p

# ---------- sokak lambası ----------
def lamba(x, y, h=3.6, guc=420):
    z = zem_h(x, y) - .1; p = bpy.data.objects.new("lamba", None); COL.objects.link(p); p.location = (x, y, z)
    silindir((0, 0, h / 2), .06, h, "z", DEMIR, p, 14); silindir((0, 0, .35), .13, .7, "z", DEMIR, p, 14, r2=.08)
    for a in range(4):
        t = a * math.pi / 2 + math.pi / 4; silindir((math.cos(t) * .17, math.sin(t) * .17, h + .27), .014, .5, "z", DEMIR, p, 6)
    silindir((0, 0, h + .02), .20, .05, "z", DEMIR, p, 4); silindir((0, 0, h + .62), .30, .22, "z", DEMIR, p, 4, r2=.05)
    silindir((0, 0, h + .26), .075, .32, "z", LAMBA, p, 14)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=.33)
    for v in bm.verts: v.co.z = max(-.04, v.co.z * .72) + h + .60 + noise.noise(v.co * 3) * .04
    me = bpy.data.meshes.new("lk"); bm.to_mesh(me); bm.free(); me.materials.append(KARTOP); me.shade_smooth(); o = bpy.data.objects.new("lk", me); COL.objects.link(o); o.parent = p
    l = bpy.data.lights.new("lamba", "POINT"); l.energy = guc; l.color = (1, .60, .26); l.shadow_soft_size = .12
    lo = bpy.data.objects.new("lamba", l); COL.objects.link(lo); lo.location = (x, y, z + h + .28); lo.visible_camera = False
    return (x, y, z + h + .28)

# ---------- çit ----------
def cit():
    r = random.Random(8); ys = np.arange(3.1, 17, .62); XX = lambda y: yol_x(y) + YG + 1.25 + .1 * math.sin(y)
    for y in ys:
        x = XX(y); z = zem_h(x, y); h = r.uniform(.72, .86); s = .075
        o = kutu(-s, -s * .8, -.3, s, s * .8, h, AHSAP, None, .015); o.location = (x, y, z); o.rotation_euler = (r.uniform(-.05, .05), r.uniform(-.06, .06), r.uniform(-.2, .2))
        bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=18, v_segments=10, radius=.19)
        for v in bm.verts: v.co.z = max(-.05, v.co.z * 1.0) ; v.co += v.co.normalized() * noise.noise(v.co * 5 + Vector((y, 0, 0))) * .03
        me = bpy.data.meshes.new("ck"); bm.to_mesh(me); bm.free(); me.materials.append(KARTOP); me.shade_smooth(); k = bpy.data.objects.new("ck", me); COL.objects.link(k); k.location = (x, y, z + h + .02); k.scale = (r.uniform(.85, 1.1),) * 3
    for zz in (.28, .58):
        for a, b in zip(ys[:-1], ys[1:]):
            pa = Vector((XX(a), a, zem_h(XX(a), a) + zz)); pb = Vector((XX(b), b, zem_h(XX(b), b) + zz)); d = pb - pa; L = d.length
            for m, g, dz, hh in ((AHSAP, .035, 0, .05), (KARTOP, .06, .07, .035)):
                o = kutu(-L / 2 - .03, -g, -hh, L / 2 + .03, g, hh, m, None, .02); o.location = (pa + pb) / 2 + Vector((0, 0, dz)); o.rotation_euler = d.to_track_quat("X", "Z").to_euler()

# ---------- kar küreme kamyonu (ön yüz -y; genişlik x) ----------
def kamyon():
    p = bpy.data.objects.new("kamyon", None); COL.objects.link(p); t = p
    kutu(-1.0, .3, .72, 1.0, 7.0, .98, SIYAH, t, .03)                       # şasi
    # kabin: profil (y,z) dışbükey
    prof = [(-.02, .95), (-.06, 1.75), (.22, 2.78), (.42, 2.95), (1.95, 2.98), (2.05, 2.85), (2.05, .95)]
    v = [(-1.2, y, z) for y, z in prof] + [(1.2, y, z) for y, z in prof]; n = len(prof)
    bm = bmesh.new(); vv = [bm.verts.new(q) for q in v]
    bm.faces.new(vv[:n]); bm.faces.new(vv[n:][::-1]); [bm.faces.new((vv[i], vv[n + i], vv[n + (i + 1) % n], vv[(i + 1) % n])) for i in range(n)]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.07, segments=4, affect="EDGES")
    me = bpy.data.meshes.new("kabin"); bm.to_mesh(me); bm.free(); me.materials.append(TURUNCU); me.shade_smooth(); o = bpy.data.objects.new("kabin", me); COL.objects.link(o); o.parent = t
    # ön cam (eğik), yan camlar
    def egik(x0, x1, z0, z1, kal, m, dy=0):  # ön eğik yüzeye yapışık
        f = lambda z: -.06 + (z - 1.75) * (.28 / 1.03)
        return nesne("oncam", [(x0, f(z0) - kal + dy, z0), (x1, f(z0) - kal + dy, z0), (x1, f(z1) - kal + dy, z1), (x0, f(z1) - kal + dy, z1)], [(0, 1, 2, 3)], m, parent=t)
    egik(-1.08, 1.08, 1.80, 2.64, .012, SIYAH); egik(-1.02, 1.02, 1.86, 2.60, .02, CAMM)
    for s in (-1, 1):
        o = kutu(s * .42 - .38, -.0, 0, s * .42 + .38, .012, .02, SIYAH, t); o.location = (0, .0, 1.90); o.rotation_euler = (.26, s * .35, 0); o.location.y = -.06
        kutu(s * 1.2 - .012, .45, 1.85, s * 1.2 + .012, 1.45, 2.55, CAMM, t, .01)
        kutu(s * 1.42 - .10, .05, 1.75, s * 1.42 + .10, .16, 2.35, SIYAH, t, .03); kutu(min(s * 1.2, s * 1.42), .1, 2.28, max(s * 1.2, s * 1.42), .14, 2.32, SIYAH, t)
    # ızgara, tampon, farlar
    kutu(-.78, -.12, 1.12, .78, -.02, 1.66, SIYAH, t, .02)
    for i in range(5): kutu(-.74, -.15, 1.17 + i * .10, .74, -.10, 1.20 + i * .10, CELIK, t, .006)
    kutu(-1.22, -.22, .62, 1.22, .15, 1.02, SIYAH, t, .05)
    for s in (-1, 1):
        kutu(s * .98 - .17, -.27, .72, s * .98 + .17, -.18, .94, SIYAH, t, .02); silindir((s * .98, -.285, .83), .088, .03, "y", FAR, t)
        silindir((s * .62, -.24, .80), .05, .03, "y", SIS, t)
        kutu(s * 1.0 - .05, -.02 - .06, 3.02, s * 1.0 + .05, .0, 3.06, SIS, t) if False else None
        silindir((s * .78, .55, 3.10), .07, .06, "z", SIYAH, t); silindir((s * .78, .55, 3.21), .085, .16, "z", TEPE, t, pah=.02)
        kutu(s * 1.02 - .15, -.42, 1.60, s * 1.02 + .15, -.22, 1.86, SIYAH, t, .04); silindir((s * 1.02, -.43, 1.73), .10, .03, "y", FAR, t); kutu(s * 1.02 - .03, -.25, 1.66, s * 1.02 + .03, .0, 1.72, SIYAH, t)
        kar_yigin(s * 1.02 - .15, -.42, s * 1.02 + .15, -.22, 1.85, .09, parent=t, res=.03)
    kutu(-.62, .42, 3.0, .62, .70, 3.08, SIYAH, t, .02)
    for i in range(5): silindir((-.4 + i * .2, .10 + .13, 2.985), .028, .05, "y", SIS, t, 12)
    kar_yigin(-1.05, .80, 1.05, 1.95, 2.97, .16, parent=t, tohum=4)
    # damper: kum/tuz haznesi
    prof = [(-1.22, 2.55), (-1.22, 1.55), (-.85, 1.0), (.85, 1.0), (1.22, 1.55), (1.22, 2.55)]
    y0, y1 = 2.35, 6.9; v = [(x, y0, z) for x, z in prof] + [(x, y1, z) for x, z in prof]; n = 6
    nesne("damper", v, [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], TURUNCU, parent=t)
    for i in range(8):
        yy = y0 + .05 + i * (y1 - y0 - .1) / 7
        for s in (-1, 1): kutu(s * 1.22 - .04, yy - .04, 1.5, s * 1.22 + .04, yy + .04, 2.58, TURUNCU, t, .01)
    kutu(-1.27, y0 - .04, 2.5, 1.27, y1 + .04, 2.62, TURUNCU, t, .02); kar_yigin(-1.2, y0, 1.2, y1, 2.55, .42, parent=t, tohum=9)
    # arka: stop, serpici, şerit
    kutu(-1.2, 6.95, .75, 1.2, 7.05, 1.05, SIYAH, t, .02)
    for s in (-1, 1): kutu(s * .95 - .16, 7.05, .82, s * .95 + .16, 7.07, .98, STOP, t); silindir((s * .95, 6.92, 2.80), .08, .16, "z", TEPE, t)
    for i in range(8): kutu(-1.2 + i * .3, 6.93, 1.16, -1.2 + i * .3 + .3, 6.945, 1.42, KIRM if i % 2 else BEYAZ, t)
    # tekerlekler
    tek = []
    for yy in (1.15, 4.6, 5.85):
        for s in (-1, 1):
            o = silindir((0, 0, 0), .56, .36, "x", LASTIK, t, 40, .05); o.location = (s * 1.0, yy, .56); tek.append(o)
            q = silindir((0, 0, 0), .30, .38, "x", CELIK, t, 24); q.location = (s * 1.0, yy, .56); tek.append(q)
            for k in range(8):
                a = k * math.pi / 4; z = kutu(-.19, -.05 + math.cos(a) * .54 - .02, math.sin(a) * .54 - .04, .19, .05 + math.cos(a) * .54, math.sin(a) * .54 + .04, LASTIK, q); 
    # bıçak: kavisli çelik, 28 derece açılı, turuncu, üst kenarı kırmızı-beyaz
    b = bpy.data.objects.new("bicak", None); COL.objects.link(b); b.parent = t; b.location = (0, -1.25, .0); b.rotation_euler[2] = math.radians(-24)
    nx, nz = 40, 14; v = []; f = []; mi = []
    for i in range(nx + 1):
        u = i / nx; x = -1.75 + 3.5 * u; H = .80 + .22 * (1 - u)
        for j in range(nz + 1):
            w = j / nz; a = math.radians(-62 + 128 * w); v.append((x, .52 * (1 - math.cos(a)) - .30, H * (.5 + .5 * math.sin(a) / math.sin(math.radians(66)))))
    for i in range(nx):
        for j in range(nz):
            a = i * (nz + 1) + j; f.append((a, a + nz + 1, a + nz + 2, a + 1)); mi.append(2 if j == 0 else (3 if (i // 5) % 2 else 4) if j >= nz - 2 else 0)
    o = nesne("bicak", v, f, TURUNCU, True, b); [o.data.materials.append(m) for m in (SIYAH, CELIK, KIRM, BEYAZ)]; o.data.polygons.foreach_set("material_index", mi)
    s = o.modifiers.new("k", "SOLIDIFY"); s.thickness = .03
    for x in (-.45, .45): kutu(x - .06, -1.0, .45, x + .06, -.1, .60, SIYAH, t, .01)
    for x in (-1.6, 1.6): silindir((x, .0, 1.35), .018, .7, "z", KIRM, b, 8)
    # bıçağın önünde biriken kar
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1)
    for q in bm.verts:
        c = q.co.copy(); q.co = Vector((c.x * 1.8, c.y * .55 - .25, c.z * (.40 + .14 * c.x))) * (1 + noise.fractal(c * 2.2, .9, 2.1, 6) * .20)
    me = bpy.data.meshes.new("yig"); bm.to_mesh(me); bm.free(); me.materials.append(KAR); me.shade_smooth(); o = bpy.data.objects.new("yig", me); COL.objects.link(o); o.parent = b
    # ışıklar
    for s in (-1, 1):
        l = bpy.data.lights.new("far", "SPOT"); l.energy = 950; l.color = (1, .92, .78); l.spot_size = math.radians(62); l.spot_blend = .8; l.shadow_soft_size = .08
        o = bpy.data.objects.new("far", l); COL.objects.link(o); o.parent = t; o.location = (s * 1.02, -.52, 1.73); o.rotation_euler = (math.radians(84), 0, math.radians(180 - 0)); o.rotation_euler = Vector((0, -1, -.13)).to_track_quat("-Z", "Y").to_euler()
        l = bpy.data.lights.new("stop", "POINT"); l.energy = 9; l.color = (1, .05, .02); l.shadow_soft_size = .1
        o = bpy.data.objects.new("stop", l); COL.objects.link(o); o.parent = t; o.location = (s * .95, 7.25, .9)
    tep = []
    for yy, z in ((.55, 3.45), (7.0, 3.05)):
        l = bpy.data.lights.new("tepe", "SPOT"); l.energy = 2000; l.color = (1, .42, .05); l.spot_size = math.radians(120); l.spot_blend = 1; l.shadow_soft_size = .1
        o = bpy.data.objects.new("tepe", l); COL.objects.link(o); o.parent = t; o.location = (0, yy, z); tep.append(o)
    return p, tek, tep

# ---------- kurulum ----------
zemin(); camlar(); cit()
EV = (5.6, 15.5); ev(*EV, math.radians(-16), 1.0, 2.6)
ev(-10.5, 36, math.radians(20), 1.0, 3.2, False, 3); ev(8.0, 44, math.radians(-30), 1.0, 3.2, False, 6); ev(-19, 52, math.radians(35), 1.1, 3.2, False, 8)
LMB = [lamba(2.65, 9.6), lamba(-5.0 - .9, 21.5, guc=520), lamba(1.6 - 1.2, 38, guc=600)]
el = bpy.data.lights.new("pencere", "AREA"); el.energy = 60; el.color = (1, .55, .2); el.size = 3; eo = bpy.data.objects.new("pencere", el); COL.objects.link(eo); eo.location = (4.6, 11.4, 2.2); eo.rotation_euler = Vector((-.3, -1, -.5)).to_track_quat("-Z", "Y").to_euler(); eo.visible_camera = False
KAM, TEK, TEP = kamyon()
# gökyüzü: koyu lacivert, ufka doğru hafif açık; ay ışığı
w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]
tc = nt.nodes.new("ShaderNodeTexCoord"); sx = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Generated"], sx.inputs[0]); cr = nt.nodes.new("ShaderNodeValToRGB"); nt.links.new(sx.outputs["Z"], cr.inputs[0]); nt.links.new(cr.outputs[0], bg.inputs[0])
cr.color_ramp.elements[0].color = (.050, .078, .150, 1); cr.color_ramp.elements[1].color = (.004, .009, .030, 1); cr.color_ramp.elements[1].position = .55; bg.inputs[1].default_value = .34
su = bpy.data.lights.new("ay", "SUN"); su.energy = .11; su.color = (.55, .70, 1); su.angle = .08; so = bpy.data.objects.new("ay", su); COL.objects.link(so); so.rotation_euler = Vector((.55, .35, -1)).to_track_quat("-Z", "Y").to_euler()

cd = bpy.data.cameras.new("cam"); CAMERA = bpy.data.objects.new("cam", cd); COL.objects.link(CAMERA); S.camera = CAMERA
cd.sensor_fit = "VERTICAL"; cd.sensor_height = 36; cd.lens = 34; cd.clip_end = 400
def kamera(shot, t):
    if shot == "a":  # hafif ileri kayma + kamyon yaklaşınca titreme
        yk = 40 - 6.6 * t; tit = max(0, 1 - abs(yk - 2) / 14) * .012
        pos = Vector((.55, -.9 + .16 * t, 1.62)); hedef = Vector((-.10, 14, 2.55))
        pos += Vector((math.sin(t * 1.7) * .012 + tit * math.sin(t * 47), 0, math.sin(t * 1.3) * .010 + tit * math.sin(t * 61 + 1)))
    else:            # b: kamyon uzaklaşıyor
        pos = Vector((.55 + math.sin(t * 1.7) * .012, .25 - .12 * t, 1.66)); hedef = Vector((-.10, 14, 2.55))
    CAMERA.location = pos; CAMERA.rotation_euler = (hedef - pos).to_track_quat("-Z", "Y").to_euler()

def kamyon_y(shot, t): return 40 - 6.6 * t if shot == "a" else 5.0 + 6.2 * t
def yerlestir(shot, t):
    y = kamyon_y(shot, t); s = 1 if shot == "a" else -1; y2 = y + s * 3
    x0 = yol_x(y) - .15; x1 = yol_x(y2) - .15; ac = math.atan2(-(x1 - x0), (y2 - y))
    KAM.location = (x0, y, .02 + .015 * math.sin(t * 9)); KAM.rotation_euler = (.004 * math.sin(t * 11), .006 * math.sin(t * 7), ac if shot == "a" else ac)
    for o in TEK: o.rotation_euler[0] = s * y / .56
    for i, o in enumerate(TEP):
        a = t * 2 * math.pi * 1.5 + i * 2; o.rotation_euler = Vector((math.cos(a), math.sin(a), -.18)).to_track_quat("-Z", "Y").to_euler()
    return y

rs = S.render; rs.engine = "CYCLES"; rs.resolution_x = RX; rs.resolution_y = RX * 16 // 9; rs.use_motion_blur = False; rs.use_persistent_data = True
cy = S.cycles; cy.device = "CPU"; cy.samples = SPP; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .06; cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"; cy.max_bounces = 3; cy.diffuse_bounces = 2; cy.glossy_bounces = 2; cy.transmission_bounces = 2; cy.caustics_reflective = False; cy.caustics_refractive = False; cy.sample_clamp_indirect = 3; cy.use_light_tree = True; cy.debug_use_spatial_splits = False
S.view_settings.view_transform = "Standard"; S.view_settings.exposure = -2; rs.image_settings.file_format = "PNG"; rs.image_settings.color_mode = "RGB"; rs.image_settings.color_depth = "16"; rs.image_settings.compression = 20
if A.get("threads"): rs.threads_mode = "FIXED"; rs.threads = A["threads"]
from bpy_extras.object_utils import world_to_camera_view as wv
import os; os.makedirs(OUT, exist_ok=True)
def ndc(p): q = wv(S, CAMERA, Vector(p)); return [q.x, 1 - q.y, q.z]
for k in FR:
    t = k / FPS; kamera(SHOT, t); y = yerlestir(SHOT, t); KAM.hide_render = False
    if A.get("bos"):
        for o in KAM.children_recursive: o.hide_render = True
    bpy.context.view_layer.update(); M = KAM.matrix_world
    pr = {"t": t, "y": y, "far": [ndc(M @ Vector((s * .98, -.45, 1.73))) for s in (-1, 1)], "far_yon": [ndc(M @ Vector((s * 1.02, -6, 1.0))) for s in (-1, 1)],
          "tepe": [ndc(M @ Vector((s * .78, .55, 3.21))) for s in (-1, 1)], "tepe_arka": [ndc(M @ Vector((s * .95, 6.92, 2.8))) for s in (-1, 1)], "stop": [ndc(M @ Vector((s * .95, 7.1, .9))) for s in (-1, 1)],
          "lamba": [ndc(q) for q in LMB], "P": [list(r) for r in (CAMERA.calc_matrix_camera(bpy.context.evaluated_depsgraph_get(), x=rs.resolution_x, y=rs.resolution_y) @ CAMERA.matrix_world.inverted())], "M": [list(r) for r in M], "tepe_aci": t * 2 * math.pi * 1.5}
    ad = f"{OUT}/{SHOT}{'bos' if A.get('bos') else ''}_{k:04d}"
    json.dump(pr, open(ad + ".json", "w")); rs.filepath = ad + ".png"; t0 = time.time(); bpy.ops.render.render(write_still=True); print("KARE", SHOT, k, round(time.time() - t0, 1), flush=True)
