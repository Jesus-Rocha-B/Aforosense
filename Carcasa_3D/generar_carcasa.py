"""
AforoSense · Carcasa imprimible (borrador paramétrico v0.1)
=============================================================

Genera las piezas de la carcasa en STL y dos imágenes de vista previa.

Uso (sin abrir la interfaz de Blender):
    blender -b --factory-startup --python generar_carcasa.py

Salida:
    stl/      -> una pieza por archivo, ya orientada para imprimir
    render/   -> vista_ensamblaje.png y vista_central_rayos_x.png

Ejes (todas las medidas en mm):
    X = largo del bloque (los tres bloques van en línea sobre X)
    Y = profundidad. Y=0 es la cara frontal (por donde miran los sensores),
        Y=D es la cara trasera (la que se fija al marco de la puerta)
    Z = alto. Z=0 es la base; la tapa va arriba.

Los valores marcados con  # MEDIR  son estimaciones de fichas técnicas típicas
y deben reemplazarse por medidas reales tomadas con calibrador.
"""

import math
import os

import bpy

# ---------------------------------------------------------------------------
# PARÁMETROS
# ---------------------------------------------------------------------------

# Impresión y ajustes generales
WALL = 2.0          # grosor de paredes
FLOOR = 2.0         # grosor del piso
LID_T = 2.0         # grosor de la tapa
LIP_H = 4.0         # alto del labio de encastre de la tapa
LIP_T = 1.6         # grosor del labio
FIT = 0.25          # holgura por lado entre piezas que encajan

# Bloques laterales (sensores): medidas dadas por el usuario
SENSOR_L, SENSOR_D, SENSOR_H = 100.0, 50.0, 40.0

# Bloque central (Arduino Nano + shield)
# El usuario indicó 100 x 60 x 40 (largo x alto x profundidad). Se propone
# subir la profundidad a 50 para que quepan los Dupont y quede al ras con los
# sensores. Para volver al tamaño original: CENTRAL_D = 40.0
# Alto 66 (no 60): el shield real mide ~59 mm y va vertical; con 60 no entraba.
CENTRAL_L, CENTRAL_D, CENTRAL_H = 100.0, 50.0, 66.0

# Separación entre bloques (cuello pasacables)
NECK_GAP = 20.0     # distancia libre entre bloques
# Abertura lateral para los cables. Por cada cuello pasan 4 cables Dupont
# (VCC, GND, TRIG, ECHO; Ø 1.2–1.6 mm). Lo que limita es que pase el conector
# al armar: 4 conectores sueltos lado a lado miden 10.4 x 2.54 mm. Con 20 x 14
# el hueco interior del cuello queda en 15.5 x 9.5 mm: pasan con holgura y los
# cables van ordenados en plano.
PORT_W, PORT_H = 20.0, 14.0    # abertura en las paredes (Y x Z)
PORT_FROM_BACK = 25.0          # centro del puerto medido desde la cara trasera (centrado)
PORT_Z = 20.0                  # centro del puerto en Z (igual en los 3 bloques)

# HC-SR04
# Fuente: fichas de vendedores (45 x 20 x 15 mm; transductores Ø16 x 12 mm).
# La separación de 26 mm sale de soportes comerciales hechos para el HC-SR04.
HC_W, HC_H, HC_T = 45.0, 20.0, 1.6       # placa (X, Z, grosor); algunas fichas dicen 21 de alto
TRANS_D = 16.0                            # diámetro del transductor
TRANS_L = 12.0                            # cuánto sobresale de la placa
TRANS_PITCH = 26.0                        # distancia entre centros
# Agujero ajustado para que el sensor no baile. Los agujeros impresos salen ~0.1–0.2 mm
# más chicos, así que 16.7 queda casi a presión. Imprime la placa de prueba (trae
# 16.4 / 16.7 / 17.0) y deja aquí el diámetro que entre firme sin forzar.
TRANS_HOLE = 16.7
TRANS_HOLE_OPCIONES = (16.4, 16.7, 17.0)

# Nano I/O Shield V1.0 (va vertical, deslizado en rieles contra la pared trasera)
# Medido en fotos con regla (2026-11-12): placa de expansión para Nano con
# headers S/V/G y jack DC, ~52 x 59 mm. El USB-C del Nano queda al centro del
# lado de 52 mm, al ras; ese lado va hacia abajo.
SHIELD_W = 52.5      # ancho en X (lado del USB); los rieles aceptan 51.5–53.5
SHIELD_H = 59.0      # alto en Z
RAIL_OVERLAP = 1.0   # cuánto cubren los rieles el borde del shield (no tocar los headers)
SHIELD_T = 1.6
SHIELD_GAP_BACK = 6.0     # espacio entre shield y pared trasera (soldaduras)
NANO_STACK = 8.5 + 2.5 + 1.6   # header hembra + plástico de los pines del Nano + PCB del Nano
USB_CONN_T = 3.2          # alto del USB-C sobre el PCB del Nano (tope medido: ~15.8 mm sobre el shield)

# Jack DC del shield: está junto al USB-C, en el mismo borde, y sobresale de él
DC_X_OFFSET = 12.0   # centro del jack respecto del USB-C (a la derecha, mirando de frente)
DC_ANCHO = 9.0       # cuerpo del jack (X)
DC_ALTO = 11.0       # altura del jack sobre el shield (Y)
DC_SOBRESALE = 4.0   # cuánto sale del borde del shield (atraviesa el piso)
NANO_USB_OFFSET = 0.0     # >0: el conector queda dentro del borde del shield
USB_X = CENTRAL_L / 2     # USB-C centrado en el lado del shield
USB_HOLE_W, USB_HOLE_D = 13.0, 8.0        # salida USB en el piso (X, Y)

# LEDs en la cara frontal del bloque central
LED_HOLE = 5.1      # a presión: el LED de 5 mm entra justo y su pestaña de 5.8 hace tope

# Anclajes para bridas (cintillos) en el piso: fijan los cables junto a cada abertura
BRIDA_ANCHO = 3.6   # túnel para bridas de hasta 3 mm
BRIDA_ALTO = 2.0
LED_Z = 50.0
LED_X = ()          # el equipo no lleva LEDs a la vista; para agregarlos: (35.0, 65.0)

# Agujeros para fijar al marco (pared trasera)
MOUNT_HOLE = 4.0

# Tapas atornilladas: un poste en cada esquina interior con agujero guía para
# tornillo autorroscante M3 (o M3 x 8 normal, que hace rosca en el PLA).
POSTE = 6.0            # lado del poste de esquina
GUIA_M3 = 2.5          # agujero guía en el poste
PASO_M3 = 3.4          # agujero pasante en la tapa
PROF_GUIA = 10.0       # profundidad del agujero guía

# Collar del cuello: tope que fija la separación entre bloques
COLLAR = 2.0

OUT = os.path.dirname(os.path.abspath(__file__))
STL_DIR = os.path.join(OUT, "stl")
RENDER_DIR = os.path.join(OUT, "render")


# ---------------------------------------------------------------------------
# AYUDANTES DE GEOMETRÍA
# ---------------------------------------------------------------------------

def _active(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def box(name, x0, y0, z0, sx, sy, sz):
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    o = bpy.context.active_object
    o.name = name
    o.scale = (sx, sy, sz)
    o.location = (x0 + sx / 2, y0 + sy / 2, z0 + sz / 2)
    bpy.ops.object.transform_apply(location=True, rotation=False, scale=True)
    return o


def cyl(name, cx, cy, cz, r, h, axis="Z", verts=96):
    rot = {"X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0), "Z": (0, 0, 0)}[axis]
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h,
                                        location=(cx, cy, cz), rotation=rot)
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=False)
    return o


def _boolean(target, tools, op):
    for t in tools:
        m = target.modifiers.new(name="b", type="BOOLEAN")
        m.operation = op
        m.object = t
        try:
            m.solver = "EXACT"
        except TypeError:
            pass
        _active(target)
        bpy.ops.object.modifier_apply(modifier=m.name)
        bpy.data.objects.remove(t, do_unlink=True)
    return target


def cut(target, *tools):
    return _boolean(target, tools, "DIFFERENCE")


def add(target, *tools):
    return _boolean(target, tools, "UNION")


POSTE_H = 12.0         # alto del poste colgante bajo la tapa


def piramide(name, base, z0, apex):
    """Pirámide con base cuadrada (4 puntos xy a altura z0) y vértice en apex (x, y, z)."""
    import bmesh
    me = bpy.data.meshes.new(name)
    verts = [(x, y, z0) for x, y in base] + [apex]
    faces = [(0, 1, 2, 3), (1, 0, 4), (2, 1, 4), (3, 2, 4), (0, 3, 4)]
    me.from_pydata(verts, [], faces)
    me.update()
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def poste_colgante(name, x, y, L, D, H):
    """Poste de esquina de POSTE_H de alto pegado a dos paredes, con un apoyo a 45°
    debajo que termina en la esquina: se imprime sin soportes y no baja hasta el piso."""
    x0, y0 = x - POSTE / 2 - 0.01, y - POSTE / 2 - 0.01
    s = POSTE + 0.02
    z0 = H - POSTE_H
    p = box(name, x0, y0, z0, s, s, POSTE_H)
    cx = WALL - 0.3 if x < L / 2 else L - WALL + 0.3       # esquina interior (dentro de la pared)
    cy = WALL - 0.3 if y < D / 2 else D - WALL + 0.3
    drop = math.hypot(s, s) + 0.5                           # 45° también en la diagonal
    base = [(x0, y0), (x0 + s, y0), (x0 + s, y0 + s), (x0, y0 + s)]
    return add(p, piramide(name + "_apoyo", base, z0 + 0.01, (cx, cy, z0 - drop)))


def esquinas(L, D, tapa=False):
    """Centros (x, y) de los 2 postes en diagonal (delantero izquierdo y trasero derecho).

    La tapa se imprime volteada (y' = D - y), así que sus agujeros van espejados en Y.
    """
    c = WALL + POSTE / 2
    pts = [(c, c), (L - c, D - c)]
    return [(x, D - y) for x, y in pts] if tapa else pts


def hollow_box(name, L, D, H):
    """Caja abierta por arriba, con postes de esquina para atornillar la tapa."""
    outer = box(name, 0, 0, 0, L, D, H)
    inner = box(name + "_in", WALL, WALL, FLOOR, L - 2 * WALL, D - 2 * WALL, H)
    b = cut(outer, inner)
    for i, (x, y) in enumerate(esquinas(L, D)):
        add(b, poste_colgante(f"{name}_poste{i}", x, y, L, D, H))
    cut(b, *[cyl(f"{name}_guia{i}", x, y, H - PROF_GUIA / 2 + 0.5, GUIA_M3 / 2, PROF_GUIA + 1, verts=32)
             for i, (x, y) in enumerate(esquinas(L, D))])
    return b


def lid(name, L, D):
    """Tapa en orientación de impresión: placa abajo, labio hacia arriba.

    El labio centra la tapa y los 4 tornillos de esquina la fijan. El labio se
    recorta en las esquinas para dejar sitio a los postes.
    """
    plate = box(name, 0, 0, 0, L, D, LID_T)
    ox, oy = WALL + FIT, WALL + FIT
    lw, ld = L - 2 * ox, D - 2 * oy
    ring = box(name + "_ring", ox, oy, LID_T, lw, ld, LIP_H)
    hole = box(name + "_ringin", ox + LIP_T, oy + LIP_T, LID_T - 1, lw - 2 * LIP_T, ld - 2 * LIP_T, LIP_H + 2)
    cut(ring, hole)
    s = WALL + POSTE + 0.5
    cut(ring, *[box(f"{name}_esq{i}", x0, y0, LID_T - 1, s + 1, s + 1, LIP_H + 2)
                for i, (x0, y0) in enumerate(((-1, -1), (L - s, -1), (-1, D - s), (L - s, D - s)))])
    t = add(plate, ring)
    cut(t, *[cyl(f"{name}_paso{i}", x, y, LID_T / 2, PASO_M3 / 2, LID_T + 2, verts=32)
             for i, (x, y) in enumerate(esquinas(L, D, tapa=True))])
    return t


def port_cut(name, x_wall, D):
    """Corte rectangular en una pared X para el cuello pasacables."""
    yc = D - PORT_FROM_BACK
    return box(name, x_wall - 1, yc - PORT_W / 2, PORT_Z - PORT_H / 2, WALL + 2, PORT_W, PORT_H)


def anclaje_brida(name, xc, yc):
    """Puente en el piso con un túnel transversal: la brida pasa por debajo y abraza los cables."""
    puente = box(name, xc - 3.0, yc - 4.5, FLOOR - 0.01, 6.0, 9.0, BRIDA_ALTO + 2.0 + 0.01)
    tunel = box(name + "_t", xc - BRIDA_ANCHO / 2, yc - 6.0, FLOOR - 0.02, BRIDA_ANCHO, 12.0, BRIDA_ALTO + 0.02)
    return cut(puente, tunel)


def mount_holes(name, D, xs, z):
    return [cyl(f"{name}{i}", x, D - WALL / 2, z, MOUNT_HOLE / 2, WALL + 2, axis="Y", verts=48)
            for i, x in enumerate(xs)]


# ---------------------------------------------------------------------------
# PIEZAS
# ---------------------------------------------------------------------------

def sensor_base(name, port_side):
    L, D, H = SENSOR_L, SENSOR_D, SENSOR_H
    b = hollow_box(name, L, D, H)

    # Agujeros de los transductores en la cara frontal (Y=0)
    holes = [cyl(f"{name}_t{i}", L / 2 + s * TRANS_PITCH / 2, WALL / 2, H / 2,
                 TRANS_HOLE / 2, WALL + 2, axis="Y") for i, s in enumerate((-1, 1))]
    cut(b, *holes)

    # Puerto hacia el bloque central
    x_wall = L - WALL if port_side == "+X" else 0.0
    cut(b, port_cut(name + "_port", x_wall, D))

    # Agujeros de fijación al marco
    cut(b, *mount_holes(name + "_m", D, (12.0, L - 12.0), H / 2))

    # Repisas bajo el borde inferior del HC-SR04 (dejan libre el header). Quedan 0.6 mm
    # por debajo de la placa: quien centra el sensor son los agujeros, así no importa
    # si el PCB mide 20 o 21 mm de alto.
    pcb_x0 = L / 2 - HC_W / 2
    pcb_z0 = H / 2 - HC_H / 2 - 0.6
    y_back = TRANS_L + HC_T
    for i, (x0, x1) in enumerate(((pcb_x0, L / 2 - 8.0), (L / 2 + 8.0, pcb_x0 + HC_W))):
        add(b, box(f"{name}_rep{i}", x0, WALL - 0.01, FLOOR - 0.01, x1 - x0, y_back - WALL + 0.01, pcb_z0 - FLOOR + 0.01))

    # Anclaje de brida junto a la abertura de cables
    xb = L - WALL - 10.0 if port_side == "+X" else WALL + 10.0
    add(b, anclaje_brida(name + "_brida", xb, D - PORT_FROM_BACK))
    return b


def sensor_lid(name):
    L, D, H = SENSOR_L, SENSOR_D, SENSOR_H
    t = lid(name, L, D)
    # Nervios que empujan el HC-SR04 contra la cara frontal al cerrar la tapa.
    # En coordenadas de impresión y' = D - y.
    y_back = TRANS_L + HC_T + 0.2
    rib_len = (H - LID_T) - (H / 2 + 2)       # baja hasta 2 mm sobre el centro de la placa
    # Van sobre los 3 mm de cada extremo de la placa, lejos de las soldaduras de los transductores.
    for i, s in enumerate((-1, 1)):
        xc = L / 2 + s * (HC_W / 2 - 1.5)
        add(t, box(f"{name}_rib{i}", xc - 1.5, D - (y_back + 3), LID_T - 0.01, 3, 3, rib_len))
    return t


def central_geometry():
    """Coordenadas internas que se usan tanto en la pieza como en la vista previa."""
    D = CENTRAL_D
    shield_y0 = D - WALL - SHIELD_GAP_BACK - SHIELD_T - 0.2       # cara de componentes
    nano_pcb_front = shield_y0 - NANO_STACK
    usb_yc = nano_pcb_front - USB_CONN_T / 2
    usb_face_z = FLOOR + 0.5
    shield_z0 = usb_face_z + NANO_USB_OFFSET
    return dict(shield_y0=shield_y0, usb_yc=usb_yc, usb_face_z=usb_face_z, shield_z0=shield_z0)


def central_base(name):
    L, D, H = CENTRAL_L, CENTRAL_D, CENTRAL_H
    g = central_geometry()
    b = hollow_box(name, L, D, H)

    # Puertos a ambos lados
    cut(b, port_cut(name + "_pa", 0.0, D), port_cut(name + "_pb", L - WALL, D))

    # Salida USB por el piso, alineada con el conector del Nano
    cut(b, box(name + "_usb", USB_X - USB_HOLE_W / 2, g["usb_yc"] - USB_HOLE_D / 2, -1,
               USB_HOLE_W, USB_HOLE_D, FLOOR + 2))

    # Abertura para el jack DC (sobresale del borde del shield y atraviesa el piso)
    dc_y1 = g["shield_y0"] + 1.0
    dc_y0 = g["shield_y0"] - DC_ALTO - 1.0
    cut(b, box(name + "_dc", USB_X + DC_X_OFFSET - DC_ANCHO / 2 - 1.0, dc_y0, -1,
               DC_ANCHO + 2.0, dc_y1 - dc_y0, FLOOR + 2))

    # LEDs en el frente
    cut(b, *[cyl(f"{name}_led{i}", x, WALL / 2, LED_Z, LED_HOLE / 2, WALL + 2, axis="Y", verts=48)
             for i, x in enumerate(LED_X)])

    # Fijación al marco
    cut(b, *mount_holes(name + "_m", D, (14.0, L - 14.0), H / 2))   # lejos de los postes de esquina

    # Rieles verticales para el shield (se desliza desde arriba)
    slot_y0 = g["shield_y0"] - 0.2
    slot_t = SHIELD_T + 0.4
    rail_y0 = slot_y0 - 1.2                       # labio frontal fino (1.2 mm)
    for i, s in enumerate((-1, 1)):
        edge = L / 2 + s * SHIELD_W / 2
        rail_w = 4.0 + RAIL_OVERLAP
        x0 = edge - 4.0 if s < 0 else edge - RAIL_OVERLAP
        rail = box(f"{name}_rail{i}", x0, rail_y0, FLOOR - 0.01, rail_w, (D - WALL) - rail_y0 + 0.01, H - FLOOR - LID_T - 1)
        slot_w = RAIL_OVERLAP + 0.6          # 0.5 de holgura al costado + atraviesa el labio
        sx0 = edge - 0.5 if s < 0 else edge - RAIL_OVERLAP - 0.1
        slot = box(f"{name}_slot{i}", sx0, slot_y0, g["shield_z0"], slot_w, slot_t, H)
        cut(rail, slot)
        add(b, rail)

    # Anclajes de brida junto a cada abertura de cables
    for i, xb in enumerate((WALL + 10.0, L - WALL - 10.0)):
        add(b, anclaje_brida(f"{name}_brida{i}", xb, D - PORT_FROM_BACK))
    return b


def central_lid(name):
    L, D, H = CENTRAL_L, CENTRAL_D, CENTRAL_H
    g = central_geometry()
    t = lid(name, L, D)
    # Nervio que impide que el shield se salga del riel
    shield_top = g["shield_z0"] + SHIELD_H
    rib_len = max(0.0, (H - LID_T) - shield_top - 0.5)
    if rib_len > 1.0:
        y_mid = g["shield_y0"] + SHIELD_T / 2
        add(t, box(name + "_rib", L / 2 - 10, D - (y_mid + 1.5), LID_T - 0.01, 20, 3, rib_len))
    return t


def placa_prueba(name):
    """Placa plana para probar los agujeros del HC-SR04 antes de imprimir la carcasa.

    Mismo grosor que la pared frontal y misma separación. Trae tres pares de agujeros
    (TRANS_HOLE_OPCIONES, de menor a mayor) marcados con 1, 2 y 3 puntos a la izquierda:
    el par más chico en el que el sensor entra sin forzar es el diámetro a usar.
    """
    margin, mark = 4.0, 8.0
    d_max = max(TRANS_HOLE_OPCIONES)
    paso = d_max + 4.0
    w = mark + TRANS_PITCH + d_max + 2 * margin
    h = len(TRANS_HOLE_OPCIONES) * paso + margin
    p = box(name, 0, 0, 0, w, h, WALL)
    cx = mark + margin + d_max / 2 + TRANS_PITCH / 2
    cutters = []
    for r, d in enumerate(TRANS_HOLE_OPCIONES):
        yc = margin / 2 + paso / 2 + r * paso
        for s in (-1, 1):
            cutters.append(cyl(f"{name}_h{r}{s}", cx + s * TRANS_PITCH / 2, yc, WALL / 2, d / 2, WALL + 2))
        for k in range(r + 1):                       # marcas: 1, 2 o 3 puntos
            cutters.append(cyl(f"{name}_m{r}{k}", 3.0, yc + (k - r / 2) * 3.0, WALL / 2, 0.9, WALL + 2, verts=24))
    return cut(p, *cutters)


PRUEBA_CENTRAL_H = 15.0   # alto del recorte de prueba del bloque central


def prueba_central(name):
    """Parte baja del bloque central: piso con salida USB + inicio de los rieles.

    Sirve para comprobar que el shield entra en los rieles y que el USB-C queda
    alineado con la abertura, gastando una fracción del material del bloque completo.
    """
    b = central_base(name)
    return cut(b, box(name + "_corte", -5, -5, PRUEBA_CENTRAL_H, CENTRAL_L + 10, CENTRAL_D + 10, CENTRAL_H))


def cuello(name):
    """Tubo que une dos bloques (impreso de pie). Atraviesa ambas paredes y sobresale 3 mm.

    El collar del medio es más grande que la abertura: hace tope contra las dos paredes,
    así la separación entre bloques queda fija y el tubo no se corre hacia ninguno.
    """
    length = NECK_GAP + 2 * WALL + 2 * 3.0
    w, h = PORT_W - 2 * FIT, PORT_H - 2 * FIT
    t = box(name, 0, 0, 0, w, h, length)
    z0 = 3.0 + WALL + FIT
    add(t, box(name + "_collar", -COLLAR, -COLLAR, z0, w + 2 * COLLAR, h + 2 * COLLAR, NECK_GAP - 2 * FIT))
    cut(t, box(name + "_in", 2, 2, -1, w - 4, h - 4, length + 2))
    return t


def pasacable(name):
    """Tapón para el puerto cuando el bloque va separado (opción 2 marcos): deja pasar un cable de ~6 mm."""
    fw, fh = PORT_W + 6, PORT_H + 6
    w, h = PORT_W - 2 * FIT, PORT_H - 2 * FIT
    flange = box(name, 0, 0, 0, fw, fh, 2.0)
    plug = box(name + "_plug", (fw - w) / 2, (fh - h) / 2, 1.99, w, h, WALL + 3.0)
    add(flange, plug)
    cut(flange, cyl(name + "_h", fw / 2, fh / 2, 0, 3.25, 20, verts=48))
    return flange


# ---------------------------------------------------------------------------
# EXPORTACIÓN Y VISTA PREVIA
# ---------------------------------------------------------------------------

def export_stl(o, filename):
    _active(o)
    path = os.path.join(STL_DIR, filename)
    if hasattr(bpy.ops.wm, "stl_export"):
        bpy.ops.wm.stl_export(filepath=path, export_selected_objects=True, global_scale=1.0,
                              apply_modifiers=True, ascii_format=False)
    else:
        bpy.ops.export_mesh.stl(filepath=path, use_selection=True, global_scale=1.0)
    dims = tuple(round(v, 1) for v in o.dimensions)
    print(f"[STL] {filename:<28} {dims[0]} x {dims[1]} x {dims[2]} mm")


def mesh_triangles(o):
    """Vértices y triángulos de la malla con las transformaciones del objeto aplicadas."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.transform(o.matrix_world)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bad = sum(1 for e in bm.edges if not e.is_manifold)
    verts = [tuple(v.co) for v in bm.verts]
    bm.verts.index_update()
    tris = [tuple(v.index for v in f.verts) for f in bm.faces]
    bm.free()
    return verts, tris, bad


def export_3mf(items, path, plate=(220.0, 220.0)):
    """3MF estándar (núcleo 3MF, unidades mm) con varias piezas acomodadas en una placa.

    items: lista de (nombre, objeto, (x, y)) — (x, y) es la esquina mínima en la placa.
    FlashForge Studio y Orca Slicer lo abren como un proyecto con piezas separadas.
    """
    import zipfile
    from xml.sax.saxutils import escape
    objs_xml, build_xml = [], []
    for i, (name, o, (px, py)) in enumerate(items, start=1):
        verts, tris, _ = mesh_triangles(o)
        minx = min(v[0] for v in verts); miny = min(v[1] for v in verts); minz = min(v[2] for v in verts)
        maxx = max(v[0] for v in verts); maxy = max(v[1] for v in verts)
        if px + (maxx - minx) > plate[0] or py + (maxy - miny) > plate[1]:
            raise ValueError(f"{name} se sale de la placa")
        vx = "".join(f'<vertex x="{v[0]-minx+px:.4f}" y="{v[1]-miny+py:.4f}" z="{v[2]-minz:.4f}"/>' for v in verts)
        tx = "".join(f'<triangle v1="{a}" v2="{b}" v3="{c}"/>' for a, b, c in tris)
        objs_xml.append(f'<object id="{i}" name="{escape(name)}" type="model"><mesh><vertices>{vx}</vertices>'
                        f'<triangles>{tx}</triangles></mesh></object>')
        build_xml.append(f'<item objectid="{i}"/>')
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n'
             '<model unit="millimeter" xml:lang="es-PE" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             '<metadata name="Title">AforoSense - carcasa</metadata>'
             f'<resources>{"".join(objs_xml)}</resources><build>{"".join(build_xml)}</build></model>')
    content_types = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                     '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                     '</Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
            'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("3D/3dmodel.model", model)
    print(f"[3MF] {os.path.basename(path)}  ({len(items)} piezas)")


def place_copy(o, name, loc, flip_lid_depth=None, color=(0.15, 0.15, 0.17, 1)):
    c = o.copy()
    c.data = o.data.copy()
    c.name = name
    c.hide_render = False
    bpy.context.collection.objects.link(c)
    if flip_lid_depth is not None:
        # tapa: girar 180° sobre X y llevarla a su posición
        c.rotation_euler = (math.pi, 0, 0)
        c.location = (loc[0], loc[1] + flip_lid_depth, loc[2])
    else:
        c.location = loc
    c.color = color
    return c


def setup_render():
    sc = bpy.context.scene
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 0.001
    sc.render.resolution_x, sc.render.resolution_y = 1600, 1000
    sc.render.film_transparent = False
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "OBJECT"
    sh.show_shadows = False
    sh.show_cavity = True
    sh.show_object_outline = True
    sc.world = sc.world or bpy.data.worlds.new("w")
    sc.world.color = (0.94, 0.95, 0.97)
    sc.display.shading.background_type = "WORLD" if hasattr(sh, "background_type") else sh.background_type


def camera(name, loc, target, ortho_scale):
    cam_data = bpy.data.cameras.new(name)
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho_scale
    cam_data.clip_end = 5000
    cam = bpy.data.objects.new(name, cam_data)
    bpy.context.collection.objects.link(cam)
    cam.location = loc
    direction = [t - l for t, l in zip(target, loc)]
    from mathutils import Vector
    cam.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = cam
    return cam


def render(path, xray=False):
    sh = bpy.context.scene.display.shading
    sh.show_xray = xray
    sh.xray_alpha = 0.35
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print(f"[PNG] {path}")


def main():
    os.makedirs(STL_DIR, exist_ok=True)
    os.makedirs(RENDER_DIR, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)

    parts = {
        "sensor_entrada_base": sensor_base("sensor_entrada_base", "+X"),
        "sensor_salida_base": sensor_base("sensor_salida_base", "-X"),
        "sensor_tapa": sensor_lid("sensor_tapa"),
        "central_base": central_base("central_base"),
        "central_tapa": central_lid("central_tapa"),
        "cuello": cuello("cuello"),
        "pasacable": pasacable("pasacable"),
        "prueba_sensor": placa_prueba("prueba_sensor"),
        "prueba_central": prueba_central("prueba_central"),
    }
    for n, o in parts.items():
        _, _, bad = mesh_triangles(o)
        print(f"[CHK] {n:<22} aristas no cerradas: {bad}")
        export_stl(o, n + ".stl")

    # Proyectos 3MF con el perfil de la AD5X (FlashForge Studio / Orca Slicer).
    # La distribución de las piezas en la placa está en empaquetar_3mf.py.
    import sys
    sys.path.insert(0, OUT)
    import empaquetar_3mf
    empaquetar_3mf.main()

    # ---- Ensamblaje de vista previa ----
    for o in parts.values():
        o.hide_render = True
    BLACK, LIDC = (0.16, 0.17, 0.19, 1), (0.28, 0.30, 0.34, 1)
    x_s1, x_c, x_s2 = -(SENSOR_L + NECK_GAP), 0.0, CENTRAL_L + NECK_GAP
    lift = 25.0
    place_copy(parts["sensor_entrada_base"], "A_s1", (x_s1, 0, 0), color=BLACK)
    place_copy(parts["central_base"], "A_c", (x_c, 0, 0), color=BLACK)
    place_copy(parts["sensor_salida_base"], "A_s2", (x_s2, 0, 0), color=BLACK)
    place_copy(parts["sensor_tapa"], "A_t1", (x_s1, 0, SENSOR_H + LID_T + lift), SENSOR_D, LIDC)
    place_copy(parts["central_tapa"], "A_tc", (x_c, 0, CENTRAL_H + LID_T + lift), CENTRAL_D, LIDC)
    place_copy(parts["sensor_tapa"], "A_t2", (x_s2, 0, SENSOR_H + LID_T + lift), SENSOR_D, LIDC)
    yc = CENTRAL_D - PORT_FROM_BACK
    for i, x in enumerate((x_s1 + SENSOR_L - WALL - 3, x_c + CENTRAL_L - WALL - 3)):
        n = place_copy(parts["cuello"], f"A_n{i}", (0, 0, 0), color=(0.85, 0.45, 0.1, 1))
        n.rotation_euler = (0, math.pi / 2, 0)
        n.location = (x, yc - (PORT_W - 2 * FIT) / 2, PORT_Z + (PORT_H - 2 * FIT) / 2)

    # Componentes de referencia (solo vista previa, no se exportan)
    g = central_geometry()
    GREEN, BLUE, NAVY, SILVER, GREY = (0.1, 0.55, 0.3, 1), (0.1, 0.35, 0.8, 1), (0.05, 0.1, 0.35, 1), (0.8, 0.8, 0.82, 1), (0.55, 0.55, 0.58, 1)
    for xs in (x_s1, x_s2):
        p = box("hc_pcb", xs + SENSOR_L / 2 - HC_W / 2, TRANS_L, SENSOR_H / 2 - HC_H / 2, HC_W, HC_T, HC_H)
        p.color = GREEN
        for s in (-1, 1):
            c = cyl("hc_t", xs + SENSOR_L / 2 + s * TRANS_PITCH / 2, TRANS_L / 2, SENSOR_H / 2, TRANS_D / 2, TRANS_L, axis="Y")
            c.color = SILVER
    sh = box("shield", CENTRAL_L / 2 - SHIELD_W / 2, g["shield_y0"], g["shield_z0"], SHIELD_W, SHIELD_T, SHIELD_H)
    sh.color = BLUE
    nano = box("nano", USB_X - 9, g["shield_y0"] - NANO_STACK, g["usb_face_z"], 18, 1.6, 45)
    nano.color = NAVY
    conn = box("usb", USB_X - 4.5, g["usb_yc"] - USB_CONN_T / 2, g["usb_face_z"], 9, USB_CONN_T, 7.5)
    conn.color = SILVER
    plug = box("plug", USB_X - 6, g["usb_yc"] - 3.5, g["usb_face_z"] - 30, 12, 7, 30 - 0.01)
    plug.color = GREY
    dc = box("dc", USB_X + DC_X_OFFSET - DC_ANCHO / 2, g["shield_y0"] - DC_ALTO, g["shield_z0"] - DC_SOBRESALE,
             DC_ANCHO, DC_ALTO, 14.0)
    dc.color = (0.05, 0.05, 0.05, 1)

    setup_render()
    cx = (x_s1 + x_s2 + SENSOR_L) / 2
    camera("cam_iso", (cx - 260, -420, 330), (cx, 25, 25), 420)
    render(os.path.join(RENDER_DIR, "vista_ensamblaje.png"))

    for o in bpy.data.objects:
        if o.name.startswith(("A_s", "A_t", "A_n", "hc_")):
            o.hide_render = True
    camera("cam_central", (CENTRAL_L / 2 - 130, -170, -60), (CENTRAL_L / 2, 25, 28), 150)
    render(os.path.join(RENDER_DIR, "vista_central_rayos_x.png"), xray=True)


main()
