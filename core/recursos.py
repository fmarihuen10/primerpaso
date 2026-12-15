"""Siguientes pasos concretos: cursos gratuitos para lo que falta y perfiles ChileValora más cercanos.

Datos verificados a mano (con fecha) en:
- data/cursos.json:       {"<id competencia>": [{titulo, proveedor, url, gratis, nota, verificado}]}
- data/chilevalora.json:  {"nota": "...", "perfiles": [{codigo, nombre, sector, url, areas[], competencias[ids], verificado}]}
Si falta un archivo, las funciones devuelven listas vacías (la app sigue funcionando).
"""
import json
from functools import lru_cache

from core import skills


@lru_cache(maxsize=1)
def _cursos() -> dict:
    try:
        with open(skills.DATA / "cursos.json", encoding="utf-8") as f:
            return {k: v for k, v in json.load(f).items() if not k.startswith("_") and isinstance(v, list)}
    except (OSError, ValueError):
        return {}


@lru_cache(maxsize=1)
def _perfiles() -> list[dict]:
    try:
        with open(skills.DATA / "chilevalora.json", encoding="utf-8") as f:
            datos = json.load(f)
        return [p for p in datos.get("perfiles", []) if p.get("nombre") and p.get("competencias")]
    except (OSError, ValueError, AttributeError):
        return []


def _ids_por_nombre() -> dict:
    filas, _ = skills.catalogo()
    return {c["nombre"]: c["id"] for c in filas}


def _nombres_por_id() -> dict:
    filas, _ = skills.catalogo()
    return {c["id"]: c["nombre"] for c in filas}


def cursos_para(areas: list[dict], max_areas: int = 3, maximo: int = 4) -> list[dict]:
    """Cursos para lo que le falta en sus áreas con mejor calce: [{competencia, area, cursos[]}]."""
    cursos, ids = _cursos(), _ids_por_nombre()
    vistos, resultado = set(), []
    for a in [a for a in areas if a.get("calce", 0) > 0][:max_areas]:
        for nombre in a.get("faltan", []):
            cid = ids.get(nombre)
            if not cid or cid in vistos or not cursos.get(cid):
                continue
            vistos.add(cid)
            resultado.append({"competencia": nombre, "area": a["area"], "cursos": cursos[cid][:2]})
            if len(resultado) >= maximo:
                return resultado
    return resultado


def perfiles_cercanos(ids_usuario, areas: list[dict], maximo: int = 3) -> list[dict]:
    """Perfiles ChileValora ordenados por cuánto de sus competencias ya demostró la persona."""
    ids_usuario = set(ids_usuario)
    if not ids_usuario:
        return []
    nombres = _nombres_por_id()
    top = {a["area"] for a in areas[:3] if a.get("calce", 0) > 0}
    lista = []
    for p in _perfiles():
        comps = [c for c in p["competencias"] if c in nombres]
        if not comps:
            continue
        tiene = [c for c in comps if c in ids_usuario]
        en_sus_areas = bool(top.intersection(p.get("areas", [])))
        # Exigimos al menos una competencia TÉCNICA en común (ids C..): las transversales son
        # demasiado genéricas para sugerir un oficio. Fuera de sus áreas fuertes, al menos 2 en común.
        if not any(c.startswith("C") for c in tiene) or (not en_sus_areas and len(tiene) < 2):
            continue
        cercania = round(100 * len(tiene) / len(comps))
        lista.append({
            "codigo": p.get("codigo", ""),
            "nombre": p["nombre"][:1].upper() + p["nombre"][1:].lower() if p["nombre"].isupper() else p["nombre"],
            "sector": p.get("sector", ""),
            "url": p.get("url", ""),
            "cercania": cercania,
            "tienes": [nombres[c] for c in tiene],
            "faltan": [nombres[c] for c in comps if c not in ids_usuario],
            "_orden": cercania + 20 * len(tiene) + (30 if en_sus_areas else 0),
        })
    lista.sort(key=lambda x: -x["_orden"])
    for x in lista:
        del x["_orden"]
    return lista[:maximo]
