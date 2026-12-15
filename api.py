"""PrimerPaso: versión FastAPI (backend) + static/index.html (frontend con personaje por voz).

Ejecutar:  python api.py   ->  http://127.0.0.1:8000

Flujo:
1. Llamada por voz con "Paso" (OpenAI Realtime por WebRTC). Cada frase transcrita llega a
   /api/transcripcion; un extractor arma el perfil de forma implícita y los embeddings actualizan
   el mapa de habilidades y el calce por área en vivo.
2. CV orientado al área + feedback + PDF.
3. Entrevista de práctica por voz con una entrevistadora + feedback.

Si la voz falla, el frontend usa los endpoints de texto (/api/mensaje y /api/entrevista/*).
Persistencia: SQLite liviano (core/db.py) con colecciones sesiones, pasaportes y contactos.
Los datos de contacto del CV nunca se guardan: solo se usan para armar el PDF.
"""
import json
import os
import re
import tempfile
import threading
import uuid
from collections import OrderedDict
from typing import Literal
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

from fastapi import FastAPI, File, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.responses import FileResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field, StrictBool, StrictInt  # noqa: E402
from starlette.background import BackgroundTask  # noqa: E402

from core import agents, cv, db, demo, pasaporte, privacy, realtime, recursos, skills  # noqa: E402
from core.llm import transcribir  # noqa: E402

RAIZ = Path(__file__).parent
MAX_SESIONES = 500
SIN_TARJETAS = ["(Sin tarjetas: descubre su experiencia conversando sobre su vida diaria)"]

app = FastAPI(title="PrimerPaso API")
SESIONES: "OrderedDict[str, dict]" = OrderedDict()


# ---------------------------------------------------------------- utilidades

def _nueva_sesion() -> tuple[str, dict]:
    sid = uuid.uuid4().hex
    SESIONES[sid] = {
        "id": sid,
        "lock": threading.Lock(),
        "transcripcion": [],  # conversación con Paso (voz o texto)
        "historial": [],  # historial del modo texto
        "perfil": json.loads(json.dumps(agents.PERFIL_VACIO)),
        "competencias": {},
        "areas": [],
        "ocultos": 0,
        "area": None,
        "cv": "",
        "entrevista": [],
        "feedback_entrevista": None,
    }
    while len(SESIONES) > MAX_SESIONES:
        SESIONES.popitem(last=False)
    _guardar(SESIONES[sid])
    return sid, SESIONES[sid]


def _sesion(sid: str) -> dict:
    """Sesión en memoria; si no está (p. ej. tras reiniciar el servidor), se recupera de la base de datos."""
    if sid not in SESIONES:
        doc = db.obtener("sesiones", sid)
        if doc is None:
            raise HTTPException(404, "La sesión expiró. Recarga la página para empezar de nuevo.")
        doc["lock"] = threading.Lock()
        SESIONES[sid] = doc
    return SESIONES[sid]


def _guardar(e: dict) -> None:
    """Guarda la sesión (sin el lock) en la base de datos. Un fallo de disco no debe romper la demo."""
    try:
        db.guardar("sesiones", e["id"], {k: v for k, v in e.items() if k != "lock"})
    except Exception as ex:  # noqa: BLE001
        print(f"[db] no pude guardar la sesión: {ex}")


def _actualizar_mapa(e: dict) -> None:
    evidencias = skills.evidencias_de_perfil(e["perfil"])
    if os.getenv("VALIDAR_CON_IA", "1") == "1":
        # Match en dos pasos: embeddings proponen candidatas -> la IA confirma.
        e["competencias"] = skills.mapear_con_validacion(evidencias, agents.validar_match)
    else:
        e["competencias"] = skills.mapear_evidencias(evidencias)
    e["areas"] = skills.calce_areas(e["competencias"].keys())


def _panel(e: dict) -> dict:
    return {
        "habilidades": sorted(e["competencias"].values(), key=lambda c: -c["fuerza"]),
        "areas": e["areas"],
        "perfil": e["perfil"],
        "ocultos": e["ocultos"],
        # Siguientes pasos con datos verificados: cursos gratuitos para lo que falta y perfiles ChileValora.
        "cursos": recursos.cursos_para(e["areas"]),
        "chilevalora": recursos.perfiles_cercanos(e["competencias"].keys(), e["areas"]),
    }


def _ia(funcion, *args):
    try:
        return funcion(*args)
    except HTTPException:
        raise
    except Exception as ex:  # noqa: BLE001
        raise HTTPException(502, f"Error con la IA: {ex}")


# ---------------------------------------------------------------- modelos de entrada

class Sesion(BaseModel):
    sesion: str


TEXTO_MAX, CUERPO_MAX, CAMPO_MAX = 4000, 20000, 120


class Token(BaseModel):
    sesion: str = Field(..., max_length=64)
    modo: Literal["orientador", "entrevista"] = "orientador"
    area: str = Field("", max_length=CAMPO_MAX)
    cuerpo: str = Field("", max_length=CUERPO_MAX)
    aviso: StrictInt | None = None


class Frase(BaseModel):
    sesion: str = Field(..., max_length=64)
    modo: Literal["orientador", "entrevista"] = "orientador"
    rol: Literal["user", "assistant"]
    texto: str = Field(..., max_length=TEXTO_MAX)


class Mensaje(BaseModel):
    sesion: str = Field(..., max_length=64)
    texto: str = Field(..., max_length=TEXTO_MAX)


class PedidoCV(BaseModel):
    sesion: str = Field(..., max_length=64)
    area: str = Field(..., max_length=CAMPO_MAX)


class PedidoPDF(BaseModel):
    nombre: str = Field("", max_length=CAMPO_MAX)
    comuna: str = Field("", max_length=CAMPO_MAX)
    telefono: str = Field("", max_length=CAMPO_MAX)
    correo: str = Field("", max_length=CAMPO_MAX)
    cuerpo: str = Field(..., max_length=CUERPO_MAX)


class InicioEntrevista(BaseModel):
    sesion: str = Field(..., max_length=64)
    area: str = Field(..., max_length=CAMPO_MAX)
    cuerpo: str = Field(..., max_length=CUERPO_MAX)
    aviso: StrictInt | None = None


def _preparar_entrevista(e: dict, area: str, cuerpo: str, aviso_id: int | None) -> None:
    """Fija área, CV anonimizado y (opcional) el aviso al que postula la entrevista."""
    aviso = None
    if aviso_id is not None:
        crudo = pasaporte._aviso(aviso_id)
        if not crudo:
            raise HTTPException(404, "Ese aviso no existe.")
        aviso = pasaporte.aviso_publico(crudo)
        area = aviso["area"]
    e["area"], e["cv"], e["aviso_entrevista"] = _area_valida(area), _cv_anonimo(e, cuerpo), aviso


def _persona_entrevista() -> tuple[str, dict]:
    voz = os.getenv("VOZ_ENTREVISTA", "cedar")
    return voz, agents.persona_entrevista(voz)


def _area_valida(area: str) -> str:
    """El área debe ser una de las del catálogo (evita texto arbitrario en los prompts)."""
    if area not in {a["area"] for a in skills.calce_areas([])}:
        raise HTTPException(400, "Elige un área de la lista.")
    return area


def _cv_anonimo(e: dict, cuerpo: str) -> str:
    """El CV editable puede traer datos personales: se anonimiza antes de guardarlo o enviarlo a la IA."""
    texto, n = privacy.anonimizar(cuerpo.strip())
    e["ocultos"] += n
    return texto


class Contacto(BaseModel):
    pasaporte: str = Field(..., max_length=12)
    aviso: StrictInt
    mensaje: str = Field("", max_length=500)  # mensaje opcional de la pyme al joven


class Respuesta(BaseModel):
    sesion: str = Field(..., max_length=64)
    acepta: StrictBool


# ---------------------------------------------------------------- sesión y voz en tiempo real

@app.post("/api/sesion")
def nueva_sesion():
    sid, e = _nueva_sesion()
    return {"sesion": sid, "panel": _panel(e), "estado": _estado(e)}


def _estado(e: dict) -> dict:
    """Lo necesario para que el frontend restaure la interfaz al recargar (sin datos de contacto)."""
    return {
        "transcripcion": e.get("transcripcion", []),
        "area": e.get("area"),
        "cv": e.get("cv", ""),
        "pasaporte": e.get("pasaporte"),
        "feedback_entrevista": e.get("feedback_entrevista"),
    }


@app.post("/api/demo")
def cargar_demo_completa():
    """Botón Demo: sesión con datos fijos (ficticios) para recorrer todo el flujo sin micrófono ni IA."""
    # Un solo caso demo, ESTABLE: todas las sesiones demo comparten el mismo pasaporte, para que su QR
    # (en presentaciones o en el celular del jurado) siga funcionando aunque alguien vuelva a presionar Demo.
    pasaporte.cargar_demo()
    demos = [k for k, v in pasaporte.PASAPORTES.items() if v.get("caso_demo")]
    for pid in demos[1:]:  # limpia duplicados de versiones anteriores
        pasaporte.PASAPORTES.pop(pid, None)
        try:
            db.borrar("pasaportes", pid)
            for cid, c, _ in db.todos_con_id("contactos"):
                if c.get("pasaporte") == pid:
                    db.borrar("contactos", cid)
        except Exception as ex:  # noqa: BLE001
            print(f"[db] no pude limpiar la demo anterior: {ex}")
    _, e = _nueva_sesion()
    e["transcripcion"] = json.loads(json.dumps(demo.TRANSCRIPCION))
    e["perfil"] = json.loads(json.dumps(demo.PERFIL))
    todas = skills.mapear_evidencias(skills.evidencias_de_perfil(e["perfil"]))
    e["competencias"] = {k: c for k, c in todas.items() if c["nombre"] in demo.COMPETENCIAS}
    e["areas"] = skills.calce_areas(e["competencias"].keys())
    e["ocultos"] = 2
    e["area"], e["cv"] = demo.AREA, demo.cv_markdown()
    e["aviso_entrevista"] = pasaporte.aviso_publico(pasaporte._aviso(demo.AVISO_DEMO))
    e["entrevista"] = [{"role": "user", "content": agents.SEMILLA_ENTREVISTA}] + json.loads(json.dumps(demo.ENTREVISTA))
    e["feedback_entrevista"] = json.loads(json.dumps(demo.FEEDBACK))
    if demos:
        p = pasaporte.PASAPORTES[demos[0]]
    else:
        p = pasaporte.crear_desde_sesion(e)
        p["caso_demo"] = True
        db.guardar("pasaportes", p["id"], p)
    e["pasaporte"], e["pasaportes"] = p["id"], [p["id"]]
    try:  # una pyme ya pidió contacto (vuelve a "pendiente" en cada demo), para mostrar el circuito completo
        mensaje = "Hola, nos gustó tu experiencia en caja. ¿Te interesa conversar esta semana?"
        previos = [(cid, c) for cid, c, _ in db.todos_con_id("contactos")
                   if c.get("pasaporte") == p["id"] and c.get("aviso") == demo.AVISO_DEMO]
        if previos:
            for cid, c in previos:
                db.guardar("contactos", cid, {**c, "estado": "pendiente"})
        else:
            db.insertar("contactos", {"pasaporte": p["id"], "aviso": demo.AVISO_DEMO, "estado": "pendiente", "mensaje": mensaje})
    except Exception as ex:  # noqa: BLE001
        print(f"[db] no pude preparar el contacto de la demo: {ex}")
    _guardar(e)
    return {"sesion": e["id"], "pasaporte": p["id"]}


@app.get("/api/sesion/{sid}")
def retomar_sesion(sid: str):
    """Retoma una sesión guardada (p. ej. al recargar la página). 404 si no existe."""
    e = _sesion(sid)
    return {"sesion": e["id"], "panel": _panel(e), "estado": _estado(e)}


class Lectura(BaseModel):
    sesion: str = Field(..., max_length=64)
    modo: Literal["orientador", "entrevista"] = "orientador"
    texto: str = Field(..., min_length=1, max_length=1500)


@app.post("/api/hablar")
def hablar(datos: Lectura):
    """Voz para el modo texto: misma voz que la llamada, para que el personaje no cambie de voz."""
    _sesion(datos.sesion)
    voz = os.getenv("VOZ_ENTREVISTA", "cedar") if datos.modo == "entrevista" else os.getenv("VOZ_PASO", "marin")
    from core.llm import hablar as tts
    return Response(_ia(tts, datos.texto, voz), media_type="audio/mpeg")


@app.post("/api/realtime/token")
def token_realtime(datos: Token):
    e = _sesion(datos.sesion)
    if datos.modo == "entrevista":
        if not datos.cuerpo.strip():
            raise HTTPException(400, "Primero genera tu CV.")
        _preparar_entrevista(e, datos.area, datos.cuerpo, datos.aviso)
        e["entrevista"] = []
        _guardar(e)
        voz, persona = _persona_entrevista()
        instrucciones = agents.voz_entrevistador(e["area"], e["cv"], e["aviso_entrevista"], persona)
    else:
        instrucciones, persona = agents.VOZ_ORIENTADOR, agents.PASO
        voz = os.getenv("VOZ_PASO", "marin")
    r = _ia(realtime.crear_sesion, instrucciones, voz)
    return {**r, "persona": persona} if isinstance(r, dict) else r


@app.post("/api/transcripcion")
def transcripcion(datos: Frase):
    """Recibe cada frase transcrita de la llamada. Si es del joven, re-extrae el perfil."""
    e = _sesion(datos.sesion)
    texto, ocultos = privacy.anonimizar(datos.texto.strip())
    if not texto:
        return {"panel": _panel(e)}
    rol = "assistant" if datos.rol == "assistant" else "user"
    e["ocultos"] += ocultos if rol == "user" else 0

    if datos.modo == "entrevista":
        e["entrevista"].append({"role": rol, "content": texto})
        _guardar(e)
        return {"ok": True}

    e["transcripcion"].append({"role": rol, "content": texto})
    if rol == "user":
        # Un turno a la vez por sesión: cada extracción usa la transcripción completa más reciente.
        with e["lock"]:
            e["perfil"] = _ia(agents.extraer_perfil, e["perfil"], list(e["transcripcion"]))
            _actualizar_mapa(e)
    _guardar(e)
    return {"panel": _panel(e)}


@app.post("/api/voz")
def voz(audio: UploadFile = File(...)):
    """Transcripción suelta (respaldo si no funciona la llamada en tiempo real)."""
    sufijo = Path(audio.filename or "audio.webm").suffix or ".webm"
    with tempfile.NamedTemporaryFile(suffix=sufijo, delete=False) as tmp:
        tmp.write(audio.file.read())
        ruta = tmp.name
    try:
        return {"texto": _ia(transcribir, ruta)}
    finally:
        os.remove(ruta)


# ---------------------------------------------------------------- respaldo por texto (etapa 1)

@app.post("/api/mensaje")
def mensaje(datos: Mensaje):
    e = _sesion(datos.sesion)
    texto, ocultos = privacy.anonimizar(datos.texto.strip())
    e["ocultos"] += ocultos
    if not e["historial"] and not texto:
        texto = "Hola, quiero armar mi primer CV."
    if not texto:
        raise HTTPException(400, "Escribe una respuesta.")
    with e["lock"]:
        respuesta, perfil, terminado, historial = _ia(
            agents.turno_orientador, SIN_TARJETAS, e["perfil"], e["historial"], texto
        )
        e["perfil"], e["historial"] = perfil, historial
        e["transcripcion"] += [{"role": "user", "content": texto}, {"role": "assistant", "content": respuesta}]
        _actualizar_mapa(e)
    _guardar(e)
    return {"mensaje": respuesta, "terminado": terminado, "panel": _panel(e)}


# ---------------------------------------------------------------- etapa 2: CV

@app.post("/api/cv")
def generar_cv(datos: PedidoCV):
    e = _sesion(datos.sesion)
    if not e["perfil"]["experiencias"]:
        raise HTTPException(400, "Primero conversa con Paso para descubrir tu experiencia.")
    _area_valida(datos.area)
    info = next((a for a in e["areas"] if a["area"] == datos.area), None) or {
        "area": datos.area, "calce": 0, "piden": [], "tienes": [], "faltan": []
    }
    tiene = [c["nombre"] for c in e["competencias"].values()]
    resultado = _ia(agents.redactar_cv, e["perfil"], datos.area, info["piden"], tiene)
    cuerpo = cv.cuerpo_markdown(resultado)
    if not cuerpo:
        raise HTTPException(502, "La IA no devolvió un CV válido. Intenta de nuevo.")
    e["area"], e["cv"] = datos.area, cuerpo
    _guardar(e)
    return {"cuerpo": cuerpo, "feedback": resultado.get("feedback", []), "area": info}


@app.post("/api/pdf")
def pdf(datos: PedidoPDF):
    # Los datos de contacto solo se usan para armar el PDF; nunca se envían a la IA.
    if not datos.cuerpo.strip():
        raise HTTPException(400, "Primero genera tu CV.")
    # El nombre NUNCA forma parte de la ruta en el servidor (solo del nombre de descarga, saneado).
    seguro = re.sub(r"[^\w\-]+", "_", datos.nombre.strip())[:60].strip("_") or "mi"
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        ruta = tmp.name
    cv.markdown_a_pdf(cv.cv_completo(datos.nombre, datos.comuna, datos.telefono, datos.correo, datos.cuerpo), ruta)
    return FileResponse(ruta, media_type="application/pdf", filename=f"CV_{seguro}.pdf",
                        background=BackgroundTask(os.remove, ruta))


# ---------------------------------------------------------------- etapa 3: entrevista (respaldo por texto + feedback)

@app.post("/api/entrevista/iniciar")
def iniciar_entrevista(datos: InicioEntrevista):
    e = _sesion(datos.sesion)
    if not datos.cuerpo.strip():
        raise HTTPException(400, "Primero genera tu CV.")
    _preparar_entrevista(e, datos.area, datos.cuerpo, datos.aviso)
    _, persona = _persona_entrevista()
    historial = [{"role": "user", "content": agents.SEMILLA_ENTREVISTA}]
    respuesta = _ia(agents.turno_entrevistador, e["area"], e["cv"], historial, e["aviso_entrevista"], persona)
    e["entrevista"] = historial + [{"role": "assistant", "content": respuesta}]
    _guardar(e)
    return {"mensaje": respuesta, "persona": persona, "aviso": e["aviso_entrevista"]}


@app.post("/api/entrevista/responder")
def responder_entrevista(datos: Mensaje):
    e = _sesion(datos.sesion)
    if not e["entrevista"]:
        raise HTTPException(400, "Primero empieza la entrevista.")
    texto, ocultos = privacy.anonimizar(datos.texto.strip())
    if not texto:
        raise HTTPException(400, "Escribe tu respuesta.")
    e["ocultos"] += ocultos
    e["entrevista"].append({"role": "user", "content": texto})
    respuesta = _ia(agents.turno_entrevistador, e["area"], e["cv"], e["entrevista"],
                    e.get("aviso_entrevista"), _persona_entrevista()[1])
    e["entrevista"].append({"role": "assistant", "content": respuesta})
    _guardar(e)
    return {"mensaje": respuesta}


@app.post("/api/entrevista/feedback")
def feedback_entrevista(datos: Sesion):
    e = _sesion(datos.sesion)
    respuestas = [m for m in e["entrevista"] if m["role"] == "user" and m["content"] != agents.SEMILLA_ENTREVISTA]
    if not respuestas:
        raise HTTPException(400, "Responde al menos una pregunta antes de pedir feedback.")
    ev = _ia(agents.evaluar_entrevista, e["area"], e["cv"], e["entrevista"], e.get("aviso_entrevista"))
    try:
        ev["puntaje"] = max(1, min(5, int(ev.get("puntaje", 3))))
    except (TypeError, ValueError):
        ev["puntaje"] = 3
    for k in ("fortalezas", "mejoras"):
        ev[k] = [x for x in ev.get(k) if isinstance(x, str)] if isinstance(ev.get(k), list) else []
    ev["preguntas"] = [q for q in ev.get("preguntas") if isinstance(q, dict)] if isinstance(ev.get("preguntas"), list) else []
    ev["resumen"] = ev.get("resumen") if isinstance(ev.get("resumen"), str) else ""
    e["feedback_entrevista"] = ev
    _guardar(e)
    return ev


# ---------------------------------------------------------------- pasaporte de habilidades

def _pasaporte(pid: str) -> dict:
    p = pasaporte.obtener(pid)
    if p is None:
        raise HTTPException(404, "No encontramos ese pasaporte.")
    return p


def _pagina(nombre: str) -> FileResponse:
    ruta = RAIZ / "static" / nombre
    if not ruta.exists():
        raise HTTPException(404, f"La página {nombre} todavía no está disponible.")
    return FileResponse(ruta, media_type="text/html")


@app.post("/api/pasaporte")
def crear_pasaporte(datos: Sesion):
    e = _sesion(datos.sesion)
    try:
        p = pasaporte.crear_desde_sesion(e)
    except ValueError:
        raise HTTPException(400, "Primero conversa con Paso para descubrir tus habilidades.")
    # Vínculo sesión -> pasaporte solo en el servidor: el pasaporte público nunca expone la sesión.
    e["pasaporte"] = p["id"]
    e["pasaportes"] = list(dict.fromkeys((e.get("pasaportes") or []) + [p["id"]]))
    _guardar(e)
    return {"id": p["id"], "url": f"/p/{p['id']}"}


@app.get("/api/pasaporte/{pid}")
def ver_pasaporte(pid: str):
    """Pasaporte público + datos derivados (calculados al vuelo, sin datos personales)."""
    p = dict(_pasaporte(pid))
    ids = [c["id"] for c in p["competencias"]]
    areas = skills.calce_areas(ids)
    p["stats"] = {
        "habilidades": len(ids),
        "tecnicas": sum(c["tipo"] == "Técnica" for c in p["competencias"]),
        "transversales": sum(c["tipo"] != "Técnica" for c in p["competencias"]),
        "evidencias": sum(len(c["evidencias"]) for c in p["competencias"]),
    }
    p["areas_detalle"] = [{k: a[k] for k in ("area", "calce", "tienes", "faltan")} for a in areas[:3]]
    compatibles = []
    for aviso in skills.competencias_por_aviso():
        c = pasaporte.calce_aviso(p, aviso)
        if c["calce"] > 0:
            compatibles.append({**pasaporte.aviso_publico(aviso), "calce": c["calce"]})
    p["avisos_compatibles"] = sorted(compatibles, key=lambda x: -x["calce"])[:3]
    p["chilevalora"] = recursos.perfiles_cercanos(ids, areas)
    p["cursos"] = recursos.cursos_para(areas)
    try:
        p["interes"] = {"solicitudes": sum(1 for c in db.todos("contactos") if c.get("pasaporte") == p["id"])}
    except Exception:  # noqa: BLE001
        p["interes"] = {"solicitudes": 0}
    return p


@app.get("/api/pasaporte/{pid}/qr.svg")
def qr_pasaporte(pid: str, request: Request):
    """QR (SVG, sin PIL) que apunta a la URL absoluta del pasaporte según el host de la request."""
    import qrcode
    from qrcode.image.svg import SvgPathImage

    p = _pasaporte(pid)
    url = f"{str(request.base_url).rstrip('/')}/p/{p['id']}"
    svg = qrcode.make(url, image_factory=SvgPathImage, border=2).to_string(encoding="unicode")
    return Response(svg, media_type="image/svg+xml")


@app.get("/p/{pid}")
def pagina_pasaporte(pid: str):
    return _pagina("pasaporte.html")


# ---------------------------------------------------------------- vista pyme

@app.get("/pyme")
def pagina_pyme():
    return _pagina("pyme.html")


@app.get("/mi")
def pagina_mi_panel():
    """Panel del candidato: perfil, pasaporte, solicitudes de pymes, CV y entrevista."""
    return _pagina("mi.html")


@app.get("/api/pyme/avisos")
def avisos_pyme():
    return pasaporte.avisos()


@app.get("/api/pyme/candidatos")
def candidatos_pyme(aviso: int):
    resultado = pasaporte.candidatos(aviso)
    if resultado is None:
        raise HTTPException(404, "No existe ese aviso.")
    estados = {c["pasaporte"]: c["estado"] for _, c, _ in _contactos() if c.get("aviso") == aviso}
    for c in resultado["candidatos"]:
        c["estado_contacto"] = estados.get(c["id"])  # None | pendiente | aceptado | rechazado
    return resultado


def _contactos() -> list[tuple[str, dict, str]]:
    try:
        return db.todos_con_id("contactos")
    except Exception as ex:  # noqa: BLE001
        print(f"[db] no pude leer contactos: {ex}")
        return []


@app.post("/api/pyme/contacto")
def contacto_pyme(datos: Contacto):
    """Se guarda la solicitud (pendiente). El joven la ve en su app y decide si acepta."""
    p = _pasaporte(datos.pasaporte)
    if pasaporte._aviso(datos.aviso) is None:
        raise HTTPException(404, "No existe ese aviso.")
    previa = next((c for _, c, _ in _contactos() if c.get("pasaporte") == p["id"] and c.get("aviso") == datos.aviso), None)
    if previa is None:
        db.insertar("contactos", {"pasaporte": p["id"], "aviso": datos.aviso, "estado": "pendiente",
                                  "mensaje": privacy.anonimizar(datos.mensaje.strip())[0]})
    return {
        "ok": True,
        "estado": previa["estado"] if previa else "pendiente",
        "mensaje": f"¡Listo! {p['alias']} recibirá tu solicitud y decidirá si comparte su contacto contigo.",
    }


# ---------------------------------------------------------------- solicitudes de contacto (lado del joven)

def _contactos_de(e: dict) -> list[tuple[str, dict, str]]:
    suyos = set(e.get("pasaportes") or ([e["pasaporte"]] if e.get("pasaporte") else []))
    return [(cid, c, creado) for cid, c, creado in _contactos() if c.get("pasaporte") in suyos] if suyos else []


@app.get("/api/contactos")
def contactos_joven(sesion: str):
    e = _sesion(sesion)
    avisos = {a["id"]: a for a in pasaporte.avisos()}
    lista = []
    for cid, c, creado in reversed(_contactos_de(e)):
        a = avisos.get(c.get("aviso"), {})
        lista.append({
            "id": cid,
            "aviso": {k: a.get(k, "") for k in ("id", "cargo", "empresa", "area", "requisitos", "detalle")},
            "mensaje": c.get("mensaje", ""),
            "estado": c.get("estado", "pendiente"),
            "fecha": creado,
        })
    return {"solicitudes": lista, "pendientes": sum(1 for x in lista if x["estado"] == "pendiente")}


@app.post("/api/contactos/{cid}/responder")
def responder_contacto(cid: str, datos: Respuesta):
    e = _sesion(datos.sesion)
    doc = next((c for i, c, _ in _contactos_de(e) if i == cid), None)
    if doc is None:
        raise HTTPException(404, "No encontramos esa solicitud.")
    doc["estado"] = "aceptado" if datos.acepta else "rechazado"
    db.guardar("contactos", cid, doc)
    return {"id": cid, "estado": doc["estado"]}


class TextoFiltro(BaseModel):
    texto: str = Field(..., max_length=20000)


@app.post("/api/filtro")
def filtro(datos: TextoFiltro):
    """Auditoría de una transcripción (pipeline del notebook Cv.ipynb): frases útiles vs desechadas y motivo."""
    from core import filtro_cv

    return filtro_cv.auditar(datos.texto)


@app.get("/api/db/resumen")
def resumen_db():
    """Cuántos documentos hay en cada colección (útil para mostrar la persistencia en la demo)."""
    return db.contar()


# ---------------------------------------------------------------- frontend

@app.on_event("startup")
def precargar():
    skills.demanda_por_area()  # carga el modelo de embeddings antes del primer usuario
    pasaporte.cargar_demo()


app.mount("/", StaticFiles(directory=RAIZ / "static", html=True), name="static")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=os.getenv("HOST", "127.0.0.1"), port=int(os.getenv("PORT", "8000")))
