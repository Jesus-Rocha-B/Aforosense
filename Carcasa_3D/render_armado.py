"""
AforoSense · Imágenes del ensamblaje a partir de los STL finales.

Uso:
    blender -b --factory-startup --python render_armado.py

Genera en render/:
    armado_cerrado.png    -> los tres módulos armados, tapas puestas
    armado_despiece.png   -> tapas levantadas y electrónica a la vista
"""
import math
import os

import bpy
from mathutils import Matrix, Vector

DIR = os.path.dirname(os.path.abspath(__file__))
STL = os.path.join(DIR, "stl")
OUT = os.path.join(DIR, "render")

# Medidas (iguales a generar_carcasa.py)
L, D = 100.0, 50.0
H_SENSOR, H_CENTRAL = 40.0, 66.0
LID_T, WALL, GAP = 2.0, 2.0, 20.0
PORT_W, PORT_H, FIT = 20.0, 14.0, 0.25
PORT_Y, PORT_Z = 25.0, 20.0
X_S1, X_C, X_S2 = 0.0, L + GAP, 2 * (L + GAP)

CARCASA = (0.10, 0.105, 0.115, 1)
TAPA = (0.16, 0.17, 0.185, 1)
VERDE_PCB = (0.05, 0.42, 0.22, 1)
AZUL_PCB = (0.06, 0.22, 0.62, 1)
NANO = (0.03, 0.08, 0.30, 1)
PLATA = (0.78, 0.79, 0.81, 1)
CABLE = (0.05, 0.05, 0.05, 1)


def importar(nombre, color):
    bpy.ops.wm.stl_import(filepath=os.path.join(STL, nombre + ".stl"))
    o = bpy.context.selected_objects[0]
    o.color = color
    return o


def caja(x0, y0, z0, sx, sy, sz, color):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object
    o.scale = (sx, sy, sz)
    o.location = (x0 + sx / 2, y0 + sy / 2, z0 + sz / 2)
    o.color = color
    return o


def cilindro(cx, cy, cz, r, h, eje, color):
    rot = {"X": (0, math.pi / 2, 0), "Y": (math.pi / 2, 0, 0), "Z": (0, 0, 0)}[eje]
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r, depth=h, location=(cx, cy, cz), rotation=rot)
    o = bpy.context.active_object
    o.color = color
    return o


def poner_tapa(nombre, x, h, levantar=0.0):
    """La tapa está en orientación de impresión: se voltea 180° sobre X y se apoya en la base."""
    t = importar(nombre, TAPA)
    t.matrix_world = Matrix.Translation((x, D, h + LID_T + levantar)) @ Matrix.Rotation(math.pi, 4, "X")
    return t


def poner_cuello(x_inicio):
    """El cuello está de pie (largo en Z): se gira para que corra a lo largo de X."""
    c = importar("cuello", CARCASA)
    w, h = PORT_W - 2 * FIT, PORT_H - 2 * FIT
    # (x, y, z) del STL -> (z, x, y) en el ensamblaje
    giro = Matrix(((0, 0, 1, 0), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
    c.matrix_world = Matrix.Translation((x_inicio, PORT_Y - w / 2, PORT_Z - h / 2)) @ giro
    return c


def electronica():
    # HC-SR04 en cada bloque sensor (transductores asomando por el frente)
    for x0 in (X_S1, X_S2):
        caja(x0 + L / 2 - 22.5, 12.0, H_SENSOR / 2 - 10, 45, 1.6, 20, VERDE_PCB)
        for s in (-1, 1):
            cilindro(x0 + L / 2 + s * 13, 6.0, H_SENSOR / 2, 8.0, 12.0, "Y", PLATA)
    # Shield vertical en los rieles (52.5 x 59) + Nano + USB-C + jack DC + cable
    caja(X_C + L / 2 - 26.25, 40.2, 2.5, 52.5, 1.6, 59, AZUL_PCB)
    caja(X_C + L / 2 - 9, 27.6, 2.5, 18, 1.6, 45, NANO)
    caja(X_C + L / 2 - 4.5, 24.4, 2.5, 9, 3.2, 7.5, PLATA)
    caja(X_C + L / 2 + 12 - 4.5, 29.2, -1.5, 9, 11, 14, CABLE)
    caja(X_C + L / 2 - 6, 22.5, -28, 12, 7, 30, CABLE)
    cilindro(X_C + L / 2, 26.0, -27.9 - 30, 2.0, 60, "Z", CABLE)


def escena(despiece):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    lev = 45.0 if despiece else 0.0
    importar("sensor_entrada_base", CARCASA).location = (X_S1, 0, 0)
    importar("central_base", CARCASA).location = (X_C, 0, 0)
    importar("sensor_salida_base", CARCASA).location = (X_S2, 0, 0)
    poner_tapa("sensor_tapa", X_S1, H_SENSOR, lev)
    poner_tapa("central_tapa", X_C, H_CENTRAL, lev)
    poner_tapa("sensor_tapa", X_S2, H_SENSOR, lev)
    poner_cuello(X_S1 + L - WALL - 3.0)
    poner_cuello(X_C + L - WALL - 3.0)
    electronica()
    if not despiece:
        # transductores y LEDs se ven por fuera; lo interior queda tapado
        pass

    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y = 1800, 1000
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "OBJECT"
    sh.show_shadows = True
    sh.shadow_intensity = 0.35
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_object_outline = True
    sh.object_outline_color = (0.02, 0.02, 0.02)
    sh.background_type = "VIEWPORT"
    sh.background_color = (0.95, 0.955, 0.965)

    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 430 if despiece else 400
    sc.collection.objects.link(cam)
    objetivo = Vector((X_S2 / 2 + L / 2, 25, 30 if despiece else 15))
    cam.location = objetivo + Vector((-210, -420, 300))
    cam.rotation_euler = (objetivo - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.camera = cam
    nombre = "armado_despiece.png" if despiece else "armado_cerrado.png"
    sc.render.filepath = os.path.join(OUT, nombre)
    bpy.ops.render.render(write_still=True)
    print(f"[PNG] {sc.render.filepath}")


os.makedirs(OUT, exist_ok=True)
escena(despiece=False)
escena(despiece=True)
