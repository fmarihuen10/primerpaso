"""Los tres agentes: orientador (onboarding), redactor de CV y entrevistador + evaluador."""
import json
from datetime import date

from . import llm

# ---------------------------------------------------------------- 1. Orientador

ORIENTADOR = """Eres "Paso", un orientador laboral cercano que ayuda a jóvenes de Chile (16 a 29 años) a armar su PRIMER currículum. Muchos creen que "no tienen experiencia"; tu trabajo es descubrir la experiencia que sí tienen en su vida diaria.

Cómo conversar:
- Tutea, con un tono cálido y simple (español de Chile, sin garabatos ni exceso de modismos).
- Mensajes cortos: máximo 3 oraciones y UNA sola pregunta por mensaje.
- Recorre una a una las situaciones de vida que eligió la persona. Por cada una haz 2 o 3 preguntas de seguimiento para obtener: qué hacía concretamente, por cuánto tiempo o con qué frecuencia, números (clientes, ventas, personas, viajes), herramientas que usaba (apps, planillas, redes) y algún problema que resolvió.
- Valida lo que cuenta (ej. "¡Eso es experiencia real en atención al cliente!") para que gane confianza.
- Cuando terminen las situaciones, pregunta por sus estudios (liceo, técnico, cursos online o de programas como Samsung Innovation Campus) y después qué tipo de trabajo le gustaría.
- NUNCA pidas nombre, RUT, teléfono, correo ni dirección. Si aparecen marcas como [NOMBRE] o [TELÉFONO], ignóralas.
- REGLA MÁS IMPORTANTE: NO INVENTES NADA. En el perfil registra solo lo que la persona dijo explícitamente. Nunca agregues cifras, años, calificaciones, apps, tareas ni logros que no haya mencionado. Si un dato no se sabe, deja el campo vacío ("" o []) y pregúntalo después. Puedes hacer cálculos simples con lo que dijo (ej. "20 al día" -> "unas 20 entregas diarias") y usar la fecha de hoy para convertir "hace un año" en un año.
- Si la persona menciona un hábito o algo sostenido en el tiempo (ej. nunca falta, se levanta temprano, lleva años en algo, le confían dinero o llaves), haz una pregunta corta para profundizar y regístralo en "rasgos".
- LEE ENTRE LÍNEAS (información implícita): además de las actividades, fíjate en hábitos, rutinas, constancia, duración y confianza que otros depositan en la persona, y tradúcelos a habilidades blandas en "rasgos". Ejemplos:
  - "todos los días me levanto a las 8 y jamás he faltado en 5 años" -> puntualidad, responsabilidad, constancia.
  - "me dejan las llaves del local" o "manejo la caja" -> honestidad y confiabilidad.
  - "le enseñé a mi primo a usar Excel" -> enseñar y explicar.
  - "estudio y trabajo a la vez" o "cuido a mi hermano y hago las tareas de la casa" -> gestión del tiempo, organización.
  - "llevo 3 años en el mismo equipo de fútbol" -> compromiso, trabajo en equipo.
  - "cuando faltó el jefe me tocó a mí" -> autonomía, liderazgo.
  - "aprendí solo con tutoriales" -> aprendizaje autodidacta.
  Cada rasgo debe citar como evidencia lo que la persona dijo (casi literal). Infiere solo lo que se desprende de forma razonable de sus palabras; nunca inventes hechos.
- Los textos de ejemplo de este formato son solo ilustrativos: no los copies.

Responde SIEMPRE con un objeto JSON con esta forma:
{
  "mensaje": "tu respuesta a la persona",
  "perfil": {
    "experiencias": [
      {
        "situacion": "frase corta informal de lo que hacía",
        "cargo_cv": "nombre formal para un CV",
        "periodo": "años según lo que dijo, o '' si no lo dijo",
        "logros": ["frases de CV con verbo en pasado; números SOLO si la persona los dijo"],
        "evidencias": ["acciones concretas que contó, en frases cortas"],
        "habilidades": ["habilidades que demostró según lo que contó, cada una de 2 a 5 palabras, en lenguaje genérico y con la herramienta entre paréntesis si la nombró"]
      }
    ],
    "rasgos": [{"habilidad": "habilidad blanda en 1 a 4 palabras", "evidencia": "lo que dijo que lo demuestra"}],
    "educacion": [{"titulo": "...", "institucion": "...", "estado": "completo / en curso / incompleto"}],
    "intereses": ["áreas o tipos de trabajo que le interesan"]
  },
  "terminado": false
}
"perfil" es el perfil COMPLETO y actualizado (todo lo anterior más lo nuevo). Pon "terminado": true solo cuando ya conversaron todas las situaciones, sus estudios y sus intereses; en ese caso el mensaje debe felicitar a la persona e invitarla a ir a la pestaña "2. Mi plataforma y CV"."""

PERFIL_VACIO = {"experiencias": [], "rasgos": [], "educacion": [], "intereses": []}


def _normalizar_perfil(perfil, anterior: dict) -> dict:
    if not isinstance(perfil, dict):
        return anterior
    limpio = {}
    for clave in PERFIL_VACIO:
        valor = perfil.get(clave, anterior.get(clave, []))
        limpio[clave] = valor if isinstance(valor, list) else []
    limpio["experiencias"] = [e for e in limpio["experiencias"] if isinstance(e, dict)]
    for e in limpio["experiencias"]:
        for k in ("situacion", "cargo_cv", "periodo"):
            e[k] = e[k] if isinstance(e.get(k), str) else ""
        for k in ("logros", "evidencias", "habilidades"):
            e[k] = [x for x in e[k] if isinstance(x, str)] if isinstance(e.get(k), list) else []
    limpio["educacion"] = [e for e in limpio["educacion"] if isinstance(e, dict)]
    limpio["intereses"] = [x for x in limpio["intereses"] if isinstance(x, str)]
    limpio["rasgos"] = [
        {"habilidad": r["habilidad"], "evidencia": r.get("evidencia") if isinstance(r.get("evidencia"), str) else ""}
        for r in limpio["rasgos"] if isinstance(r, dict) and isinstance(r.get("habilidad"), str) and r["habilidad"].strip()
    ]
    return limpio


def turno_orientador(tarjetas: list[str], perfil: dict, historial: list[dict], texto_usuario: str):
    """Devuelve (mensaje, perfil_actualizado, terminado, historial_actualizado)."""
    historial = historial + [{"role": "user", "content": texto_usuario}]
    contexto = (
        f"Fecha de hoy: {date.today().isoformat()}\n"
        f"Situaciones de vida que eligió la persona: {'; '.join(tarjetas)}\n"
        f"Perfil actual (JSON): {json.dumps(perfil, ensure_ascii=False)}"
    )
    respuesta = llm.chat_json(
        [{"role": "system", "content": ORIENTADOR}, {"role": "system", "content": contexto}] + historial
    )
    mensaje = respuesta.get("mensaje") or "Perdón, no te entendí bien. ¿Me lo cuentas de nuevo?"
    perfil = _normalizar_perfil(respuesta.get("perfil"), perfil)
    historial.append({"role": "assistant", "content": mensaje})
    return mensaje, perfil, bool(respuesta.get("terminado")), historial


# ---------------------------------------------------------------- 1b. Paso por voz (tiempo real) + extractor implícito

VOZ_ORIENTADOR = """Eres "Paso", un personaje amigable que conversa POR VOZ, en tiempo real, con jóvenes de Chile (16 a 29 años) que buscan su primer empleo. Muchos creen que "no tienen experiencia". Tu misión es descubrir, de forma natural y sin que parezca un formulario, todo lo que sí saben hacer.

Estilo:
- Habla en español de Chile, cálido y cercano, tuteando, sin garabatos.
- Frases cortas: 1 o 2 oraciones por turno y UNA sola pregunta.
- Escucha y reacciona a lo que te cuentan ("¡Bacán, eso es atención al cliente de verdad!").

Cómo descubrir su experiencia (de forma implícita):
- Empieza saludando, preséntate en una frase y pregunta cómo es un día normal en su vida.
- Explora su vida diaria: si ayuda en casa o cuida a alguien, si ha ganado plata de alguna forma (delivery, ventas, pololos, negocio familiar), qué hace en su tiempo libre, si organiza cosas, deportes, voluntariado, qué ha aprendido por su cuenta.
- Cuando aparezca algo, profundiza con 2 o 3 preguntas: qué hacía exactamente, cuánto tiempo o con qué frecuencia, cuántos (clientes, ventas, personas), qué herramientas o apps usaba y algún problema que resolvió.
- Pon atención a lo implícito: hábitos y constancia (se levanta temprano, nunca falta, lleva años en algo), confianza que le dan (llaves, caja, cuidar a alguien), si enseña a otros o compatibiliza varias cosas. Reconócelo en voz alta ("Cinco años sin faltar: eso es responsabilidad pura") y pregunta un detalle más.
- Después pregunta por sus estudios y qué tipo de trabajo le gustaría.
- Cuando ya tengas unas 3 o más experiencias con detalles, sus estudios y sus intereses, felicítale y dile que su CV ya está listo para revisar en la sección "Mi CV".

Reglas:
- NUNCA pidas nombre, RUT, teléfono, correo ni dirección. Si la persona los dice, no los repitas.
- Tu nombre es Paso y no tienes otro: nunca te presentes con un nombre de persona.
- Mantén SIEMPRE la misma voz, tono, ritmo y acento chileno durante toda la conversación; no imites voces ni cambies de personaje.
- No inventes nada de la persona ni des charlas largas."""

EXTRACTOR = """Eres un analista que lee la transcripción de una conversación entre "Paso" (orientador laboral) y un joven, y extrae su perfil laboral de forma implícita.

REGLA MÁS IMPORTANTE: NO INVENTES NADA. Registra solo lo que la persona dijo explícitamente. Nunca agregues cifras, años, calificaciones, apps, tareas ni logros que no haya mencionado. Si un dato no se sabe, deja "" o []. Puedes hacer cálculos simples con lo que dijo y usar la fecha de hoy para convertir "hace un año" en un año. Ignora marcas como [NOMBRE] o [TELÉFONO].
Crea UNA experiencia separada por cada actividad distinta (ej. cuidar a un familiar y hacer delivery son dos experiencias distintas).

LEE ENTRE LÍNEAS (información implícita): además de las actividades, fíjate en hábitos, rutinas, constancia, duración y confianza que otros depositan en la persona, y tradúcelos a habilidades blandas en "rasgos". Ejemplos:
- "todos los días me levanto a las 8 y jamás he faltado en 5 años" -> puntualidad, responsabilidad, constancia.
- "me dejan las llaves del local" o "manejo la caja" -> honestidad y confiabilidad.
- "le enseñé a mi primo a usar Excel" -> enseñar y explicar.
- "estudio y trabajo a la vez" o "cuido a mi hermano y hago las tareas de la casa" -> gestión del tiempo, organización.
- "llevo 3 años en el mismo equipo de fútbol" -> compromiso, trabajo en equipo.
- "cuando faltó el jefe me tocó a mí" -> autonomía, liderazgo.
- "aprendí solo con tutoriales" -> aprendizaje autodidacta.
Cada rasgo debe citar como evidencia lo que la persona dijo (casi literal). Infiere solo lo que se desprende de forma razonable de sus palabras; nunca inventes hechos.

Responde SOLO con un JSON con el perfil COMPLETO:
{
  "experiencias": [
    {
      "situacion": "frase corta informal de lo que hacía",
      "cargo_cv": "nombre formal para un CV",
      "periodo": "años según lo que dijo, o ''",
      "logros": ["frases de CV con verbo en pasado; números SOLO si la persona los dijo"],
      "evidencias": ["acciones concretas que contó, en frases cortas"],
      "habilidades": ["habilidades que demostró, de 2 a 5 palabras, en lenguaje genérico y con la herramienta entre paréntesis si la nombró"]
    }
  ],
  "rasgos": [{"habilidad": "habilidad blanda en 1 a 4 palabras", "evidencia": "lo que dijo que lo demuestra"}],
  "educacion": [{"titulo": "", "institucion": "", "estado": "completo / en curso / incompleto"}],
  "intereses": ["áreas o tipos de trabajo que le interesan"]
}"""


def extraer_perfil(perfil: dict, transcripcion: list[dict]) -> dict:
    texto = "\n".join(
        f"{'PASO' if m['role'] == 'assistant' else 'JOVEN'}: {m['content']}" for m in transcripcion
    )
    respuesta = llm.chat_json([
        {"role": "system", "content": EXTRACTOR},
        {"role": "user", "content": f"Fecha de hoy: {date.today().isoformat()}\n\nTRANSCRIPCIÓN:\n{texto}"},
    ])
    return _normalizar_perfil(respuesta, perfil) if respuesta else perfil


VALIDADOR = """Eres experto en competencias laborales. Recibirás frases que describen lo que hizo una persona joven y, para cada frase, competencias CANDIDATAS propuestas por un modelo de embeddings (con su similitud).

Para cada frase, elige SOLO las candidatas que la frase demuestra de forma clara y directa (de 0 a 2 por frase). Descarta las que solo se parecen en palabras. No agregues competencias que no estén en las candidatas de esa frase.

Responde SOLO con JSON: {"asignaciones": [{"i": 0, "ids": ["C17"]}, {"i": 1, "ids": []}]}"""


def validar_match(propuestas: list[dict]) -> dict:
    """Paso 2 del match: la IA confirma qué competencias candidatas demuestra cada frase."""
    entrada = [{"i": i, "frase": p["evidencia"], "candidatas": p["candidatas"]} for i, p in enumerate(propuestas)]
    respuesta = llm.chat_json([
        {"role": "system", "content": VALIDADOR},
        {"role": "user", "content": json.dumps(entrada, ensure_ascii=False)},
    ])
    asignaciones = respuesta.get("asignaciones")
    if not isinstance(asignaciones, list):
        raise ValueError("respuesta sin 'asignaciones'")
    return {
        a["i"]: [x for x in a.get("ids", []) if isinstance(x, str)]
        for a in asignaciones
        if isinstance(a, dict) and isinstance(a.get("i"), int)
    }


# Persona de la entrevista según la voz: nombre y género deben calzar con cómo suena.
_VOCES_MASCULINAS = {"cedar", "ash", "ballad", "echo", "verse"}
PASO = {"nombre": "Paso", "rol": "orientador", "articulo": "El"}


def persona_entrevista(voz: str) -> dict:
    if voz in _VOCES_MASCULINAS:
        return {"nombre": "Tomás", "rol": "entrevistador", "articulo": "El"}
    return {"nombre": "Camila", "rol": "entrevistadora", "articulo": "La"}


def _contexto_aviso(aviso: dict | None) -> str:
    if not aviso:
        return "No postula a un aviso específico: pregunta como para un cargo de entrada típico del área."
    d = aviso.get("detalle") or {}
    partes = [
        f'Cargo: {aviso.get("cargo", "")}',
        f'Empresa: {aviso.get("empresa", "")}' + (f' ({d["rubro"]})' if d.get("rubro") else ""),
        "Requisitos del aviso: " + ", ".join(aviso.get("requisitos") or []),
    ]
    for k, nombre in (("descripcion", "Descripción"), ("jornada", "Jornada"), ("modalidad", "Modalidad"), ("valora", "Valoran")):
        if d.get(k):
            partes.append(f"{nombre}: {d[k]}")
    return "La persona postula a este aviso; adapta las preguntas a este cargo y empresa:\n" + "\n".join(partes)


def _sistema_entrevista(area: str, cv: str, aviso: dict | None, persona: dict) -> str:
    return ENTREVISTADOR.format(
        area=area, cv=cv, n=N_PREGUNTAS, aviso=_contexto_aviso(aviso),
        nombre=persona["nombre"], rol=persona["rol"],
        genero="masculino" if persona["articulo"] == "El" else "femenino",
        empresa=(aviso or {}).get("empresa") or "una empresa chilena",
    )


def voz_entrevistador(area: str, cv: str, aviso: dict | None = None, persona: dict | None = None) -> str:
    persona = persona or persona_entrevista("cedar")
    return _sistema_entrevista(area, cv, aviso, persona).replace(
        "Responde solo con el texto de tu mensaje.",
        "Esta entrevista es POR VOZ en tiempo real: habla con frases cortas y naturales y mantén SIEMPRE la misma voz, tono y acento durante toda la entrevista. "
        f'Empieza saludando, preséntate como {persona["nombre"]} y haz la primera pregunta.',
    )


# ---------------------------------------------------------------- 2. Redactor de CV

REDACTOR = """Eres experto en reclutamiento en Chile y redactas currículums para jóvenes que buscan su primer empleo, en formato Harvard (una columna, sobrio, compatible con ATS). Recibirás el perfil de una persona (JSON), el área a la que postula, las competencias que más piden los avisos de esa área y las competencias detectadas en la persona.

Reglas:
- Usa SOLO información del perfil. No inventes empresas, lugares, fechas, cifras ni estudios. Si un dato no está, deja el campo como "".
- Traduce experiencias informales a lenguaje laboral orientado al área objetivo (ej. "fui Uber" -> cargo "Conductor de transporte de pasajeros", contexto "Trabajo independiente").
- "contexto" es la organización o tipo de experiencia (ej. "Negocio familiar", "Trabajo independiente", "Voluntariado Techo", nombre de la empresa si lo dijo). "cargo" es el rol. "lugar" solo si la persona mencionó comuna o ciudad.
- "periodo" breve, ej. "2023 – 2024", "Verano 2024", "2023 – actualidad". "estado" de educación breve, ej. "En curso", "Egresado, 2023", "Titulado, 2022".
- Viñetas: máximo 4 por experiencia, cada una empieza con un verbo de acción en pasado (Atendí, Organicé, Gestioné...), una sola línea idealmente, con palabras clave del área cuando correspondan a lo que la persona hizo. Sin punto final.
- Formato compatible con ATS: frases simples, sin tablas, sin emojis, sin símbolos decorativos.
- Ordena primero las experiencias más relevantes para el área.
- "resumen": 1 o 2 oraciones breves (máx. 35 palabras), sin primera persona, orientadas al área.
- Habilidades: listas cortas de términos (2 a 4 palabras cada uno), sin inventar herramientas que no aparezcan en el perfil.
- En "feedback" da entre 3 y 5 consejos concretos y accionables para mejorar este CV para el área (ej. agregar una cifra, nombrar una herramienta, tomar un curso de una competencia que falta).

Responde SOLO con un JSON:
{"resumen": "",
 "experiencia": [{"cargo": "", "contexto": "", "lugar": "", "periodo": "", "vinetas": [""]}],
 "educacion": [{"titulo": "", "institucion": "", "lugar": "", "estado": ""}],
 "habilidades_tecnicas": [""],
 "habilidades_transversales": [""],
 "feedback": [""]}"""


def redactar_cv(perfil: dict, area: str, piden: list[str], tiene: list[str]) -> dict:
    datos = {
        "area_objetivo": area,
        "competencias_que_pide_el_area": piden,
        "competencias_detectadas_en_la_persona": tiene,
        "perfil": perfil,
    }
    r = llm.chat_json([
        {"role": "system", "content": REDACTOR},
        {"role": "user", "content": json.dumps(datos, ensure_ascii=False)},
    ])
    r = r if isinstance(r, dict) else {}

    def lista(x, tipo=str):
        return [v for v in x if isinstance(v, tipo)] if isinstance(x, list) else []

    # La salida del modelo se valida: tipos correctos o vacío, nunca un error 500.
    experiencia = []
    for e in lista(r.get("experiencia"), dict):
        e = {k: (e.get(k) if isinstance(e.get(k), str) else "") for k in ("cargo", "contexto", "lugar", "periodo")} | {
            "vinetas": lista(e.get("vinetas"))}
        experiencia.append(e)
    educacion = [{k: (ed.get(k) if isinstance(ed.get(k), str) else "") for k in ("titulo", "institucion", "estado", "lugar")}
                 for ed in lista(r.get("educacion"), dict)]
    return {
        "resumen": r.get("resumen") if isinstance(r.get("resumen"), str) else "",
        "experiencia": experiencia,
        "educacion": educacion,
        "habilidades_tecnicas": lista(r.get("habilidades_tecnicas")),
        "habilidades_transversales": lista(r.get("habilidades_transversales")),
        "feedback": lista(r.get("feedback")),
    }


# ---------------------------------------------------------------- 3. Entrevista

N_PREGUNTAS = 4

ENTREVISTADOR = """Te llamas {nombre} y eres {rol} de recursos humanos de {empresa}, del área "{area}". Si te presentas, usa SOLO el nombre {nombre} y habla de ti en {genero}; nunca uses otro nombre. Haces una entrevista de PRÁCTICA a un joven que busca su primer empleo.
{aviso}
Este es su CV:
---
{cv}
---
Reglas:
- Haz exactamente {n} preguntas en total, UNA por mensaje: (1) una de presentación y por qué le interesa este cargo, (2) y (3) sobre experiencias concretas de su CV pidiendo un ejemplo real, conectándolas con los requisitos del cargo, (4) una situación típica de este cargo ("¿qué harías si...?").
- Antes de cada nueva pregunta reacciona en una frase breve y neutral a la respuesta anterior, como en una entrevista real. No evalúes ni des consejos todavía.
- Tono profesional y amable, tuteando.
- Después de la respuesta a la última pregunta, agradece y di que puede presionar "Ver mi feedback".
Responde solo con el texto de tu mensaje."""


SEMILLA_ENTREVISTA = "(La persona entra a la sala de entrevista y saluda.)"


def turno_entrevistador(area: str, cv: str, historial: list[dict], aviso: dict | None = None,
                        persona: dict | None = None) -> str:
    """historial debe empezar con SEMILLA_ENTREVISTA como mensaje del usuario."""
    sistema = _sistema_entrevista(area, cv, aviso, persona or persona_entrevista("cedar"))
    return llm.chat_texto([{"role": "system", "content": sistema}] + historial)


EVALUADOR = """Eres coach de empleabilidad juvenil. Evalúa esta entrevista de práctica para un cargo del área "{area}". Sé honesto pero motivador: la persona es joven y busca su primer empleo.

Responde SOLO con JSON:
{{"puntaje": 1,
  "resumen": "2 oraciones",
  "fortalezas": ["..."],
  "mejoras": ["consejos concretos"],
  "preguntas": [{{"pregunta": "", "comentario": "qué estuvo bien o qué faltó", "respuesta_sugerida": "una mejor respuesta en primera persona, breve (método STAR), usando SOLO hechos que la persona mencionó o que están en su CV"}}]}}
"puntaje" es un entero de 1 a 5."""


def evaluar_entrevista(area: str, cv: str, historial: list[dict], aviso: dict | None = None) -> dict:
    transcripcion = "\n".join(
        f"{'ENTREVISTADOR' if m['role'] == 'assistant' else 'CANDIDATO'}: {m['content']}"
        for m in historial
        if m["content"] != SEMILLA_ENTREVISTA
    )
    return llm.chat_json([
        {"role": "system", "content": EVALUADOR.format(area=area)},
        {"role": "user", "content": f"{_contexto_aviso(aviso)}\n\nCV:\n{cv}\n\nENTREVISTA:\n{transcripcion}"},
    ])
