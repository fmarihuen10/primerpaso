"""Pasaporte de habilidades (anónimo, compartible por QR) y vista pyme (candidatos por aviso).

Los pasaportes reales se guardan en la base de datos (core/db.py, colección "pasaportes") y se
mantienen en memoria como caché. Además se cargan 10 perfiles ficticios de
data/pasaportes_demo.json para que la vista pyme tenga candidatos desde el inicio (esos no se guardan).
"""
import json
import random
import string
import threading
from datetime import date
from functools import lru_cache

from core import db, skills

PASAPORTES: dict[str, dict] = {}
_DEMO_CARGADO = threading.Event()
_LOCK = threading.Lock()
ALFABETO = string.ascii_uppercase + string.digits


# ---------------------------------------------------------------- creación

def _nuevo_id() -> str:
    while True:
        pid = "".join(random.choices(ALFABETO, k=6))
        if pid not in PASAPORTES:
            return pid


def _experiencias(perfil: dict) -> list[str]:
    nombres = [(x.get("cargo_cv") or x.get("situacion") or "").strip() for x in perfil.get("experiencias", [])]
    return list(dict.fromkeys(n for n in nombres if n))


def _ordenar(competencias) -> list[dict]:
    return sorted(competencias, key=lambda c: (-c["fuerza"], c["nombre"]))


def _unir(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " y " + items[-1]


def resumen(experiencias: list[str], competencias: list[dict]) -> str:
    """Frase determinista (sin IA ni datos personales) a partir de experiencias y top 3 competencias."""
    top = [c["nombre"].lower() for c in _ordenar(competencias)[:3]]
    if experiencias:
        exp = _unir([e[0].lower() + e[1:] for e in experiencias[:2]])
        frase = f"Joven con experiencia como {exp}"
        return frase + (f", donde demostró {_unir(top)}." if top else ".")
    return f"Joven que ha demostrado {_unir(top)} en su vida diaria." if top else "Joven en búsqueda de su primer empleo."


def _armar(pid: str, experiencias: list[str], competencias: list[dict], ficticio: bool, creado: str) -> dict:
    comps = _ordenar(competencias)
    return {
        "id": pid,
        "alias": f"Candidato #{pid[:4]}",
        "creado": creado,
        "ficticio": ficticio,
        "resumen": resumen(experiencias, comps),
        "experiencias": experiencias,
        "competencias": comps,
        "areas": [{"area": a["area"], "calce": a["calce"]} for a in skills.calce_areas(c["id"] for c in comps)],
    }


def crear_desde_sesion(e: dict) -> dict:
    """Crea y guarda un pasaporte con las competencias de la sesión. ValueError si no tiene."""
    if not e.get("competencias"):
        raise ValueError("La sesión no tiene competencias.")
    cargar_demo()  # asegura que los ids ya guardados estén en memoria antes de crear uno nuevo
    comps = [
        {"id": c["id"], "nombre": c["nombre"], "tipo": c["tipo"], "fuerza": c["fuerza"], "evidencias": sorted(c["evidencias"], key=len, reverse=True)}
        for c in e["competencias"].values()
    ]
    with _LOCK:
        pid = _nuevo_id()
        p = _armar(pid, _experiencias(e.get("perfil", {})), comps, False, date.today().isoformat())
        PASAPORTES[pid] = p
    try:
        db.guardar("pasaportes", pid, p)
    except Exception as ex:  # noqa: BLE001
        print(f"[db] no pude guardar el pasaporte {pid}: {ex}")
    return p


def obtener(pid: str) -> dict | None:
    cargar_demo()
    return PASAPORTES.get(pid.upper())


# ---------------------------------------------------------------- demo

def cargar_demo() -> None:
    """Carga (una sola vez) los perfiles ficticios; las áreas se calculan con skills.calce_areas."""
    if _DEMO_CARGADO.is_set():
        return
    with _LOCK:
        if _DEMO_CARGADO.is_set():
            return
        filas, _ = skills.catalogo()
        por_id = {c["id"]: c for c in filas}
        with open(skills.DATA / "pasaportes_demo.json", encoding="utf-8") as f:
            demos = json.load(f)
        for d in demos:
            comps = [
                {"id": c["id"], "nombre": por_id[c["id"]]["nombre"], "tipo": por_id[c["id"]]["tipo"],
                 "fuerza": len(c["evidencias"]), "evidencias": c["evidencias"]}
                for c in d["competencias"] if c["id"] in por_id
            ]
            PASAPORTES[d["id"]] = _armar(d["id"], d["experiencias"], comps, True, d.get("creado", "2026-12-15"))
        try:  # pasaportes reales guardados antes de reiniciar el servidor
            for p in db.todos("pasaportes"):
                PASAPORTES[p["id"]] = p
        except Exception as ex:  # noqa: BLE001
            print(f"[db] no pude cargar pasaportes: {ex}")
        _DEMO_CARGADO.set()


# ---------------------------------------------------------------- vista pyme

_CAMPOS_AVISO = ("id", "area", "cargo", "empresa", "requisitos")


@lru_cache(maxsize=1)
def _detalles() -> dict:
    """Detalle FICTICIO de la pyme de cada aviso (data/avisos_detalle.json, clave = id del aviso)."""
    try:
        with open(skills.DATA / "avisos_detalle.json", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def aviso_publico(a: dict) -> dict:
    """Aviso con los datos de la pyme (rubro, tamaño, comuna, jornada, horario, modalidad, descripción...)."""
    return {**{k: a[k] for k in _CAMPOS_AVISO}, "detalle": _detalles().get(str(a["id"]), {}), "ficticio": True}


def avisos() -> list[dict]:
    return [aviso_publico(a) for a in skills.competencias_por_aviso()]


def _aviso(aviso_id: int) -> dict | None:
    lista = skills.competencias_por_aviso()
    return lista[aviso_id] if 0 <= aviso_id < len(lista) else None


def calce_aviso(p: dict, aviso: dict) -> dict:
    """Candidato: % de competencias pedidas por el aviso que el pasaporte tiene + evidencia destacada."""
    filas, _ = skills.catalogo()
    nombres = {c["id"]: c["nombre"] for c in filas}
    suyas = {c["id"]: c for c in p["competencias"]}
    pide = aviso["competencias"]
    cumple = [cid for cid in pide if cid in suyas]
    destacada = _ordenar([suyas[cid] for cid in cumple])
    return {
        "id": p["id"],
        "alias": p["alias"],
        "calce": round(100 * len(cumple) / len(pide)) if pide else 0,
        "cumple": [nombres[cid] for cid in cumple],
        "faltan": [nombres[cid] for cid in pide if cid not in suyas],
        "evidencia": destacada[0]["evidencias"][0] if destacada and destacada[0]["evidencias"] else "",
        "ficticio": p["ficticio"],
        "url": f"/p/{p['id']}",
        "_fuerza": sum(c["fuerza"] for c in destacada),
    }


def candidatos(aviso_id: int) -> dict | None:
    """{aviso, candidatos[]} ordenados por calce desc (desempate: más evidencia). None si no existe el aviso."""
    cargar_demo()
    aviso = _aviso(aviso_id)
    if aviso is None:
        return None
    lista = [calce_aviso(p, aviso) for p in list(PASAPORTES.values())]
    lista.sort(key=lambda c: (-c["calce"], -c["_fuerza"], c["ficticio"], c["id"]))
    for c in lista:
        del c["_fuerza"]
    publico = aviso_publico(aviso)
    return {"aviso": publico, "candidatos": lista}
