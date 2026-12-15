"""Mapa de habilidades y calce con áreas laborales usando embeddings (Hugging Face).

- Cada evidencia que cuenta la persona ("resolvía reclamos por atrasos") se compara con el
  catálogo de competencias (data/competencias.csv) por similitud coseno.
- Cada requisito de los avisos (data/avisos.csv) se mapea al mismo catálogo; así se obtiene
  qué competencias pide cada área y con qué frecuencia (la "demanda").
- El calce de un área = demanda cubierta por las competencias de la persona / demanda total.
"""
import csv
import os
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
UMBRAL_EVIDENCIA = float(os.getenv("UMBRAL_EVIDENCIA", "0.25"))
UMBRAL_SECUNDARIO = float(os.getenv("UMBRAL_SECUNDARIO", "0.50"))
UMBRAL_REQUISITO = float(os.getenv("UMBRAL_REQUISITO", "0.30"))
MARGEN = float(os.getenv("MARGEN_EVIDENCIA", "0.05"))


@lru_cache(maxsize=1)
def modelo():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        os.getenv(
            "EMBEDDINGS_MODEL",
            "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        )
    )


def _codificar(textos: list[str]):
    # Los modelos E5 esperan el prefijo "query: " en tareas de similitud.
    if "e5" in os.getenv("EMBEDDINGS_MODEL", "").lower():
        textos = [f"query: {t}" for t in textos]
    return modelo().encode(textos, convert_to_tensor=True, normalize_embeddings=True)


def _leer_csv(nombre: str) -> list[dict]:
    with open(DATA / nombre, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


@lru_cache(maxsize=1)
def catalogo():
    filas = _leer_csv("competencias.csv")
    textos = [f"{c['nombre']}: {c['descripcion']}" for c in filas]
    emb = _codificar(textos)
    return filas, emb


def _mas_parecidas(textos: list[str], k: int) -> list[list[tuple[dict, float]]]:
    from sentence_transformers import util

    filas, emb = catalogo()
    consultas = _codificar(textos)
    sims = util.cos_sim(consultas, emb)
    resultado = []
    for fila in sims:
        valores, indices = fila.topk(k)
        resultado.append([(filas[j], float(v)) for v, j in zip(valores.tolist(), indices.tolist())])
    return resultado


def mapear_evidencias(evidencias: list[str]) -> dict:
    """Devuelve {id_competencia: {nombre, tipo, fuerza, evidencias[]}}."""
    evidencias = [e.strip() for e in dict.fromkeys(evidencias) if e and e.strip()]
    competencias: dict = {}
    if not evidencias:
        return competencias
    for evidencia, candidatas in zip(evidencias, _mas_parecidas(evidencias, k=3)):
        mejor = candidatas[0][1]
        for posicion, (comp, sim) in enumerate(candidatas):
            # La mejor coincidencia cuenta desde UMBRAL_EVIDENCIA. Las demás (una frase puede demostrar
            # varias competencias) deben ser claramente parecidas y casi tan cercanas como la mejor.
            if posicion == 0:
                if sim < UMBRAL_EVIDENCIA:
                    break
            elif sim < UMBRAL_SECUNDARIO or sim < mejor - MARGEN:
                continue
            d = competencias.setdefault(
                comp["id"],
                {"id": comp["id"], "nombre": comp["nombre"], "tipo": comp["tipo"], "fuerza": 0, "evidencias": []},
            )
            d["fuerza"] += 1
            d["evidencias"].append(evidencia)
    return competencias


def candidatas(evidencias: list[str], k: int = 3) -> list[dict]:
    """Paso 1 del match: los embeddings proponen las k competencias más parecidas a cada frase."""
    evidencias = [e.strip() for e in dict.fromkeys(evidencias) if e and e.strip()]
    if not evidencias:
        return []
    return [
        {"evidencia": ev, "candidatas": [{"id": c["id"], "nombre": c["nombre"], "similitud": round(s, 2)} for c, s in cands if s >= 0.2]}
        for ev, cands in zip(evidencias, _mas_parecidas(evidencias, k=k))
    ]


def mapear_con_validacion(evidencias: list[str], validar) -> dict:
    """Match en dos pasos: embeddings proponen candidatas y la IA (validar) confirma cuáles se demuestran.

    validar(lista_de_candidatas) -> {indice_de_frase: [ids_confirmados]}. Si falla, se usa solo embeddings.
    """
    propuestas = candidatas(evidencias)
    if not propuestas:
        return {}
    try:
        confirmadas = validar(propuestas)
    except Exception as ex:  # noqa: BLE001
        print(f"[match] validación con IA falló, uso solo embeddings: {ex}")
        return mapear_evidencias(evidencias)
    filas, _ = catalogo()
    por_id = {c["id"]: c for c in filas}
    competencias: dict = {}
    for i, p in enumerate(propuestas):
        permitidas = {c["id"] for c in p["candidatas"]}
        for cid in confirmadas.get(i, []):
            if cid not in permitidas:  # la IA solo puede elegir entre las candidatas
                continue
            c = por_id[cid]
            d = competencias.setdefault(
                cid, {"id": cid, "nombre": c["nombre"], "tipo": c["tipo"], "fuerza": 0, "evidencias": []}
            )
            d["fuerza"] += 1
            d["evidencias"].append(p["evidencia"])
    return competencias


@lru_cache(maxsize=1)
def demanda_por_area() -> tuple[dict, dict]:
    """({area: {id_competencia: veces_pedida}}, {area: n_avisos})."""
    avisos = _leer_csv("avisos.csv")
    requisitos, areas, n_avisos = [], [], {}
    for a in avisos:
        n_avisos[a["area"]] = n_avisos.get(a["area"], 0) + 1
        for r in a["requisitos"].split("|"):
            if r.strip():
                requisitos.append(r.strip())
                areas.append(a["area"])
    demanda: dict = {area: {} for area in n_avisos}
    for area, candidatas in zip(areas, _mas_parecidas(requisitos, k=1)):
        comp, sim = candidatas[0]
        if sim >= UMBRAL_REQUISITO:
            demanda[area][comp["id"]] = demanda[area].get(comp["id"], 0) + 1
    return demanda, n_avisos


def calce_areas(ids_usuario) -> list[dict]:
    filas, _ = catalogo()
    nombres = {c["id"]: c["nombre"] for c in filas}
    demanda, n_avisos = demanda_por_area()
    ids_usuario = set(ids_usuario)
    resultado = []
    for area, d in demanda.items():
        total = sum(d.values())
        cubierta = sum(v for k, v in d.items() if k in ids_usuario)
        ordenadas = [k for k, _ in sorted(d.items(), key=lambda x: -x[1])]
        resultado.append({
            "area": area,
            "calce": round(100 * cubierta / total) if total else 0,
            "tienes": [nombres[k] for k in ordenadas if k in ids_usuario],
            "faltan": [nombres[k] for k in ordenadas if k not in ids_usuario][:3],
            "piden": [nombres[k] for k in ordenadas][:6],
            "avisos": n_avisos[area],
        })
    return sorted(resultado, key=lambda x: -x["calce"])


def evidencias_de_perfil(perfil: dict) -> list[str]:
    textos = []
    for exp in perfil.get("experiencias", []):
        textos += exp.get("habilidades", []) + exp.get("evidencias", [])
    for r in perfil.get("rasgos", []):
        # Rasgo implícito: la frase literal de la persona + la habilidad inferida, en un solo texto,
        # para que la evidencia que se muestra sea lo que dijo (y no solo la etiqueta).
        if isinstance(r, dict) and isinstance(r.get("habilidad"), str):
            ev = r.get("evidencia") if isinstance(r.get("evidencia"), str) else ""
            textos.append(f"{ev.strip()} ({r['habilidad'].strip()})" if ev.strip() else r["habilidad"])
    return [t for t in textos if isinstance(t, str)]


@lru_cache(maxsize=1)
def competencias_por_aviso() -> list[dict]:
    """[{id, area, cargo, empresa, requisitos[], competencias[ids]}]; id = índice de fila del CSV."""
    avisos = _leer_csv("avisos.csv")
    requisitos = [[r.strip() for r in a["requisitos"].split("|") if r.strip()] for a in avisos]
    planos = [r for rs in requisitos for r in rs]
    mapeo = iter(_mas_parecidas(planos, k=1)) if planos else iter([])
    resultado = []
    for i, (a, rs) in enumerate(zip(avisos, requisitos)):
        ids = []
        for _ in rs:
            comp, sim = next(mapeo)[0]
            if sim >= UMBRAL_REQUISITO and comp["id"] not in ids:
                ids.append(comp["id"])
        resultado.append({
            "id": i, "area": a["area"], "cargo": a["cargo"], "empresa": a["empresa"],
            "requisitos": rs, "competencias": ids,
        })
    return resultado
