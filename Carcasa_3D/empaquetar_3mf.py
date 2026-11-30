"""
AforoSense · Empaquetador de proyectos 3MF para FlashForge Studio / Orca Slicer
================================================================================

Toma los STL de stl/ (generados por generar_carcasa.py) y arma proyectos 3MF en el
formato que usan FlashForge Studio y Orca Slicer, con el perfil de la AD5X ya cargado:
al abrirlos solo hay que pulsar "Laminar".

Uso:
    python3 empaquetar_3mf.py

Perfil base: perfil_base_AD5X.config, copiado de un proyecto real de esta impresora
(Flashforge AD5X, boquilla 0.4, placa PEI texturizada, Flashforge Generic HS PLA).
Sobre esa base se cambian solo los ajustes de AJUSTES_AFOROSENSE.
"""

import json
import os
import struct
import uuid
import zipfile
from xml.sax.saxutils import escape

DIR = os.path.dirname(os.path.abspath(__file__))
STL_DIR = os.path.join(DIR, "stl")
PERFIL_BASE = os.path.join(DIR, "perfil_base_AD5X.config")

PLACA = (220.0, 220.0)          # área imprimible de la AD5X (del perfil)
SEP = 5.0                       # separación entre piezas en la placa

# Ajustes de impresión para piezas funcionales de encaje (sobre el perfil base)
AJUSTES_AFOROSENSE = {
    "print_settings_id": "AforoSense 0.20mm @FF AD5X",
    # Paredes de 2 mm macizas: 5 líneas de 0.42 mm (sin huecos entre perímetros)
    "wall_loops": "5",
    # Piso y placa de tapas de 2 mm macizos: 10 capas de 0.2 mm
    "bottom_shell_layers": "10",
    "top_shell_layers": "5",
    "sparse_infill_density": "20%",
    # Ninguna pieza necesita soportes (agujeros y puertos son puentes cortos)
    "enable_support": "0",
    # Perímetro exterior más lento = medidas más exactas en los encajes
    "outer_wall_speed": "150",
    "seam_position": "back",
}
COLOR_FILAMENTO_1 = "#000000"   # negro, como el prototipo


def leer_stl(path):
    """STL binario -> (vértices únicos, triángulos indexados)."""
    data = open(path, "rb").read()
    n = struct.unpack("<I", data[80:84])[0]
    idx, verts, tris = {}, [], []
    for i in range(n):
        off = 84 + i * 50 + 12
        tri = []
        for k in range(3):
            v = struct.unpack("<3f", data[off + 12 * k: off + 12 * k + 12])
            key = tuple(round(c, 4) for c in v)
            if key not in idx:
                idx[key] = len(verts)
                verts.append(key)
            tri.append(idx[key])
        if len(set(tri)) == 3:
            tris.append(tri)
    return verts, tris


def perfil():
    cfg = json.load(open(PERFIL_BASE, encoding="utf-8"))
    cfg.update(AJUSTES_AFOROSENSE)
    colores = list(cfg["filament_colour"])
    colores[0] = COLOR_FILAMENTO_1
    cfg["filament_colour"] = colores
    diff = list(cfg.get("different_settings_to_system", [""]))
    cambiados = sorted(set(filter(None, diff[0].split(";"))) | set(AJUSTES_AFOROSENSE) - {"print_settings_id"})
    diff[0] = ";".join(cambiados)
    cfg["different_settings_to_system"] = diff
    return cfg


def construir(nombre_salida, piezas):
    """piezas: lista de (nombre, archivo_stl, (x_min, y_min)) en la placa."""
    cfg = perfil()
    objs_main, rels, build, ms_objs, ms_plate, ms_asm, archivos = [], [], [], [], [], [], {}
    ocupado = []   # rectángulos ya colocados, para detectar piezas encimadas
    for i, (nombre, stl, (px, py)) in enumerate(piezas, start=1):
        verts, tris = leer_stl(os.path.join(STL_DIR, stl))
        mn = [min(v[a] for v in verts) for a in range(3)]
        mx = [max(v[a] for v in verts) for a in range(3)]
        size = [mx[a] - mn[a] for a in range(3)]
        if px + size[0] > PLACA[0] or py + size[1] > PLACA[1]:
            raise ValueError(f"{nombre} se sale de la placa de {PLACA[0]:.0f} x {PLACA[1]:.0f} mm")
        rect = (px, py, px + size[0], py + size[1])
        for otro, r in ocupado:
            if rect[0] < r[2] + 2 and r[0] < rect[2] + 2 and rect[1] < r[3] + 2 and r[1] < rect[3] + 2:
                raise ValueError(f"{nombre} queda encima de {otro} (o a menos de 2 mm)")
        ocupado.append((nombre, rect))
        c = [(mn[a] + mx[a]) / 2 for a in range(3)]
        tx, ty, tz = px + size[0] / 2, py + size[1] / 2, size[2] / 2

        part_id, obj_id = 2 * i - 1, 2 * i
        ruta = f"3D/Objects/{nombre}.model"
        vx = "".join(f'<vertex x="{v[0]-c[0]:.4f}" y="{v[1]-c[1]:.4f}" z="{v[2]-c[2]:.4f}"/>' for v in verts)
        tx_ = "".join(f'<triangle v1="{a}" v2="{b}" v3="{d}"/>' for a, b, d in tris)
        archivos[ruta] = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
            'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
            'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
            ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
            f' <resources><object id="{part_id}" p:UUID="{uuid.uuid4()}" type="model"><mesh>'
            f'<vertices>{vx}</vertices><triangles>{tx_}</triangles></mesh></object></resources>\n'
            ' <build/>\n</model>\n')
        objs_main.append(
            f'  <object id="{obj_id}" p:UUID="{uuid.uuid4()}" type="model"><components>'
            f'<component p:path="/{ruta}" objectid="{part_id}" p:UUID="{uuid.uuid4()}" '
            'transform="1 0 0 0 1 0 0 0 1 0 0 0"/></components></object>')
        rels.append(f' <Relationship Target="/{ruta}" Id="rel-{i}" '
                    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>')
        t = f"1 0 0 0 1 0 0 0 1 {tx:.4f} {ty:.4f} {tz:.4f}"
        build.append(f'  <item objectid="{obj_id}" p:UUID="{uuid.uuid4()}" transform="{t}" printable="1"/>')
        n = escape(nombre)
        ms_objs.append(
            f'  <object id="{obj_id}">\n'
            f'    <metadata key="name" value="{n}"/>\n'
            '    <metadata key="extruder" value="1"/>\n'
            f'    <part id="{part_id}" subtype="normal_part">\n'
            f'      <metadata key="name" value="{n}"/>\n'
            '      <metadata key="matrix" value="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"/>\n'
            '    </part>\n  </object>')
        ms_plate.append(
            '    <model_instance>\n'
            f'      <metadata key="object_id" value="{obj_id}"/>\n'
            '      <metadata key="instance_id" value="0"/>\n'
            f'      <metadata key="identify_id" value="{1000 + i}"/>\n'
            '    </model_instance>')
        ms_asm.append(f'   <assemble_item object_id="{obj_id}" instance_id="0" transform="{t}" offset="0 0 0" />')

    main = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
        'xmlns:BambuStudio="http://schemas.bambulab.com/package/2021" '
        'xmlns:p="http://schemas.microsoft.com/3dmanufacturing/production/2015/06" requiredextensions="p">\n'
        ' <metadata name="Application">BambuStudio-01.10.01.50</metadata>\n'
        ' <metadata name="BambuStudio:3mfVersion">1</metadata>\n'
        ' <metadata name="Title">AforoSense - carcasa</metadata>\n'
        ' <resources>\n' + "\n".join(objs_main) + '\n </resources>\n'
        f' <build p:UUID="{uuid.uuid4()}">\n' + "\n".join(build) + '\n </build>\n</model>\n')
    model_settings = (
        '<?xml version="1.0" encoding="UTF-8"?>\n<config>\n' + "\n".join(ms_objs) + '\n'
        '  <plate>\n'
        '    <metadata key="plater_id" value="1"/>\n'
        '    <metadata key="plater_name" value="AforoSense"/>\n'
        '    <metadata key="locked" value="false"/>\n' + "\n".join(ms_plate) + '\n  </plate>\n'
        '  <assemble>\n' + "\n".join(ms_asm) + '\n  </assemble>\n</config>\n')
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">\n'
        ' <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>\n'
        ' <Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>\n'
        ' <Default Extension="png" ContentType="image/png"/>\n'
        ' <Default Extension="gcode" ContentType="text/x.gcode"/>\n</Types>\n')
    root_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        ' <Relationship Target="/3D/3dmodel.model" Id="rel-1" '
        'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/>\n</Relationships>\n')
    model_rels = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">\n'
        + "\n".join(rels) + '\n</Relationships>\n')

    salida = os.path.join(DIR, nombre_salida)
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("3D/3dmodel.model", main)
        z.writestr("3D/_rels/3dmodel.model.rels", model_rels)
        for ruta, txt in archivos.items():
            z.writestr(ruta, txt)
        z.writestr("Metadata/model_settings.config", model_settings)
        z.writestr("Metadata/project_settings.config", json.dumps(cfg, indent=4, ensure_ascii=False))
    print(f"[3MF] {nombre_salida}: {len(piezas)} piezas, perfil '{cfg['print_settings_id']}'")


def main():
    fila = [SEP, SEP + 50 + SEP, SEP + 2 * (50 + SEP), SEP + 3 * (50 + SEP)]
    col2 = SEP + 100 + SEP
    construir("AforoSense_kit_AD5X.3mf", [
        ("sensor_entrada_base", "sensor_entrada_base.stl", (SEP, fila[0])),
        ("sensor_salida_base", "sensor_salida_base.stl", (col2, fila[0])),
        ("central_base", "central_base.stl", (SEP, fila[1])),
        ("central_tapa", "central_tapa.stl", (col2, fila[1])),
        ("sensor_tapa_1", "sensor_tapa.stl", (SEP, fila[2])),
        ("sensor_tapa_2", "sensor_tapa.stl", (col2, fila[2])),
        ("cuello_1", "cuello.stl", (SEP, fila[3])),
        ("cuello_2", "cuello.stl", (SEP + 29, fila[3])),
        ("pasacable_1", "pasacable.stl", (SEP + 58, fila[3])),
        ("pasacable_2", "pasacable.stl", (SEP + 89, fila[3])),
    ])
    construir("AforoSense_prueba_sensor.3mf", [
        ("prueba_sensor", "prueba_sensor.stl", (84.5, 97.5)),
    ])
    construir("AforoSense_prueba_central.3mf", [
        ("prueba_central", "prueba_central.stl", (60.0, 85.0)),
    ])


if __name__ == "__main__":
    main()
