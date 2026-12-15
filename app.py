"""PrimerPaso: onboarding conversacional para armar el primer CV.

Flujo: 1) Conversación en tiempo real  ->  2) Plataforma con habilidades, áreas y CV  ->  3) Entrevista de práctica + feedback
"""
import json
import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

import gradio as gr  # noqa: E402

from core import agents, cv, privacy, skills, ui  # noqa: E402
from core.llm import transcribir  # noqa: E402

NOMBRE_APP = os.getenv("APP_NAME", "PrimerPaso")
VOZ = os.getenv("ENABLE_VOZ", "0") == "1"  # micrófono opcional; en algunos navegadores el grabador de Gradio se congela
TARJETAS = json.loads((Path(__file__).parent / "data" / "tarjetas.json").read_text(encoding="utf-8"))
OPCIONES_TARJETAS = [f"{t['emoji']} {t['texto']}" for t in TARJETAS]


def estado_inicial() -> dict:
    return {
        "tarjetas": [],
        "historial": [],
        "perfil": json.loads(json.dumps(agents.PERFIL_VACIO)),
        "competencias": {},
        "areas": [],
        "ocultos": 0,
        "cv_listo": False,
        "entrevista": [],
    }


def _aviso_privacidad(estado) -> str:
    n = estado["ocultos"]
    if n:
        return f"🔒 Ocultamos **{n}** dato(s) personal(es) antes de enviarlos a la IA. No guardamos tus respuestas."
    return "🔒 Tus datos de contacto se piden solo al final y nunca se envían a la IA. No guardamos tus respuestas."


def _paneles(estado):
    """Salidas del panel en vivo: habilidades, áreas, borrador de CV, privacidad y selector de área."""
    nombres = [a["area"] for a in estado["areas"]]
    return (
        ui.mapa_habilidades(estado["competencias"]),
        ui.mapa_areas(estado["areas"]),
        cv.borrador_en_vivo(estado["perfil"]),
        _aviso_privacidad(estado),
        gr.update(choices=nombres, value=nombres[0] if nombres else None),
    )


# ---------------------------------------------------------------- Etapa 1: conversación

def comenzar(seleccion, extra, estado):
    tarjetas = list(seleccion or [])
    extra_limpio, ocultos = privacy.anonimizar((extra or "").strip())
    if extra_limpio:
        tarjetas.append(extra_limpio)
    if not tarjetas:
        raise gr.Error("Elige al menos una tarjeta o escribe algo que hayas hecho.")
    estado = estado_inicial()
    estado["tarjetas"], estado["ocultos"] = tarjetas, ocultos
    try:
        mensaje, perfil, _, historial = agents.turno_orientador(
            tarjetas, estado["perfil"], [], "Hola, quiero armar mi primer CV. Ya elegí mis situaciones de vida."
        )
    except Exception as e:  # noqa: BLE001
        raise gr.Error(f"No pude conectar con la IA: {e}")
    estado["perfil"], estado["historial"] = perfil, historial
    return [{"role": "assistant", "content": mensaje}], estado, *_paneles(estado)


def agregar_mensaje(texto, chat):
    if not (texto or "").strip():
        return "", chat
    return "", chat + [{"role": "user", "content": texto.strip()}]


def responder_orientador(chat, estado):
    if not chat or chat[-1]["role"] != "user":
        return chat, estado, *_paneles(estado)
    if not estado["tarjetas"]:
        chat = chat + [{"role": "assistant", "content": "Primero elige tus tarjetas de vida y presiona **Comenzar** 👆"}]
        return chat, estado, *_paneles(estado)

    texto, ocultos = privacy.anonimizar(chat[-1]["content"])
    estado["ocultos"] += ocultos
    try:
        mensaje, perfil, terminado, historial = agents.turno_orientador(
            estado["tarjetas"], estado["perfil"], estado["historial"], texto
        )
    except Exception as e:  # noqa: BLE001
        return chat + [{"role": "assistant", "content": f"⚠️ Error con la IA: {e}"}], estado, *_paneles(estado)

    estado["perfil"], estado["historial"] = perfil, historial
    estado["competencias"] = skills.mapear_evidencias(skills.evidencias_de_perfil(perfil))
    estado["areas"] = skills.calce_areas(estado["competencias"].keys())
    if terminado:
        gr.Info("¡Listo! Revisa tu plataforma y CV en la pestaña 2 👉")
    return chat + [{"role": "assistant", "content": mensaje}], estado, *_paneles(estado)


def voz_a_texto(audio, texto_actual):
    """Transcribe la grabación, la agrega al cuadro de texto y limpia el micrófono para grabar de nuevo."""
    if not audio:
        return texto_actual, None
    print(f"[voz] audio recibido: {audio}")
    try:
        texto = transcribir(audio)
    except Exception as e:  # noqa: BLE001
        print(f"[voz] error: {e}")
        gr.Warning(f"No pude transcribir el audio: {e}")
        return texto_actual, None
    gr.Info("Revisa el texto y presiona Enviar ✅")
    return ((texto_actual or "") + " " + texto).strip(), None


# ---------------------------------------------------------------- Etapa 2: plataforma y CV

def _area(estado, nombre):
    return next((a for a in estado["areas"] if a["area"] == nombre), None)


def generar_cv(area, nombre, comuna, telefono, correo, estado):
    if not estado["perfil"]["experiencias"]:
        raise gr.Error("Primero conversa con Paso en la pestaña 1 para descubrir tu experiencia.")
    if not area:
        raise gr.Error("Elige el área a la que quieres postular.")
    info = _area(estado, area) or {"piden": [], "tienes": [], "faltan": [], "calce": 0, "area": area}
    tiene = [c["nombre"] for c in estado["competencias"].values()]
    try:
        datos = agents.redactar_cv(estado["perfil"], area, info["piden"], tiene)
    except Exception as e:  # noqa: BLE001
        raise gr.Error(f"No pude generar el CV: {e}")
    cuerpo = cv.cuerpo_markdown(datos)
    if not cuerpo:
        raise gr.Error("La IA no devolvió un CV válido. Intenta de nuevo.")
    estado["cv_listo"] = True
    return (
        cuerpo,
        cv.cv_completo(nombre, comuna, telefono, correo, cuerpo),
        ui.feedback_cv(datos.get("feedback", []), info),
        estado,
    )


def vista_previa(nombre, comuna, telefono, correo, cuerpo):
    if not (cuerpo or "").strip():
        return "_Genera tu CV para verlo aquí._"
    return cv.cv_completo(nombre, comuna, telefono, correo, cuerpo)


def descargar_pdf(nombre, comuna, telefono, correo, cuerpo):
    if not (cuerpo or "").strip():
        raise gr.Error("Primero genera tu CV.")
    archivo = (nombre or "mi").strip().replace(" ", "_") or "mi"
    ruta = os.path.join(tempfile.mkdtemp(), f"CV_{archivo}.pdf")
    return cv.markdown_a_pdf(cv.cv_completo(nombre, comuna, telefono, correo, cuerpo), ruta)


# ---------------------------------------------------------------- Etapa 3: entrevista de práctica

def iniciar_entrevista(area, cuerpo, estado):
    if not (cuerpo or "").strip():
        raise gr.Error("Primero genera tu CV en la pestaña 2.")
    historial = [{"role": "user", "content": agents.SEMILLA_ENTREVISTA}]
    try:
        mensaje = agents.turno_entrevistador(area or "general", cuerpo, historial)
    except Exception as e:  # noqa: BLE001
        raise gr.Error(f"No pude iniciar la entrevista: {e}")
    estado["entrevista"] = historial + [{"role": "assistant", "content": mensaje}]
    return [{"role": "assistant", "content": mensaje}], estado, ""


def responder_entrevistador(chat, area, cuerpo, estado):
    if not chat or chat[-1]["role"] != "user":
        return chat, estado
    if not estado["entrevista"]:
        return chat + [{"role": "assistant", "content": "Presiona **Empezar entrevista** primero 👆"}], estado
    texto, ocultos = privacy.anonimizar(chat[-1]["content"])
    estado["ocultos"] += ocultos
    estado["entrevista"].append({"role": "user", "content": texto})
    try:
        mensaje = agents.turno_entrevistador(area or "general", cuerpo, estado["entrevista"])
    except Exception as e:  # noqa: BLE001
        return chat + [{"role": "assistant", "content": f"⚠️ Error con la IA: {e}"}], estado
    estado["entrevista"].append({"role": "assistant", "content": mensaje})
    return chat + [{"role": "assistant", "content": mensaje}], estado


def ver_feedback(area, cuerpo, estado):
    if sum(1 for m in estado["entrevista"] if m["role"] == "user") < 2:
        raise gr.Error("Responde al menos una pregunta antes de pedir feedback.")
    try:
        return ui.feedback_entrevista(agents.evaluar_entrevista(area or "general", cuerpo, estado["entrevista"]))
    except Exception as e:  # noqa: BLE001
        raise gr.Error(f"No pude generar el feedback: {e}")


# ---------------------------------------------------------------- Interfaz

with gr.Blocks(title=NOMBRE_APP, theme=gr.themes.Soft(primary_hue="blue")) as demo:
    estado = gr.State(estado_inicial())

    gr.Markdown(
        f"# 🚀 {NOMBRE_APP}\n"
        "**Tu primer CV, aunque creas que no tienes experiencia.** "
        "Conversa → descubre tus habilidades → arma tu CV → practica tu entrevista."
    )

    with gr.Tabs():
        # ---------------- 1
        with gr.Tab("1. Conversemos"):
            with gr.Row():
                with gr.Column(scale=3):
                    gr.Markdown("### ¿Cuáles de estas cosas has hecho? No tienen que ser trabajos 😉")
                    tarjetas = gr.CheckboxGroup(OPCIONES_TARJETAS, label="Tarjetas de vida", show_label=False)
                    extra = gr.Textbox(label="¿Otra cosa que hayas hecho? (opcional)", placeholder="Ej: ayudaba a mi papá a vender en la feria los domingos")
                    btn_comenzar = gr.Button("Comenzar conversación", variant="primary")
                    chat = gr.Chatbot(type="messages", height=380, label="Paso, tu orientador")
                    with gr.Row():
                        entrada = gr.Textbox(placeholder="Escribe tu respuesta y presiona Enter…", show_label=False, scale=5)
                        btn_enviar = gr.Button("Enviar", scale=1)
                    mic = gr.Audio(
                        sources=["microphone"], type="filepath", label="🎤 o responde con tu voz (opcional)",
                        waveform_options=gr.WaveformOptions(show_recording_waveform=False), visible=VOZ,
                    )
                with gr.Column(scale=2):
                    privacidad = gr.Markdown(_aviso_privacidad(estado_inicial()))
                    gr.Markdown("### 🧩 Tus habilidades (en vivo)")
                    html_habilidades = gr.HTML(ui.mapa_habilidades({}))
                    gr.Markdown("### 🎯 Hacia dónde apuntar")
                    html_areas = gr.HTML(ui.mapa_areas([]))
                    gr.Markdown("### 📄 Tu CV en construcción")
                    borrador = gr.Markdown(cv.borrador_en_vivo(agents.PERFIL_VACIO))

        # ---------------- 2
        with gr.Tab("2. Mi plataforma y CV"):
            with gr.Row():
                with gr.Column(scale=2):
                    gr.Markdown("### 🧩 Mapa de habilidades")
                    html_habilidades_2 = gr.HTML(ui.mapa_habilidades({}))
                    gr.Markdown("### 🎯 Calce por área")
                    html_areas_2 = gr.HTML(ui.mapa_areas([]))
                with gr.Column(scale=3):
                    area = gr.Dropdown(label="¿A qué área quieres postular?", choices=[], interactive=True)
                    gr.Markdown("**Datos de contacto** — solo van en tu CV, la IA nunca los ve.")
                    with gr.Row():
                        nombre = gr.Textbox(label="Nombre")
                        comuna = gr.Textbox(label="Comuna")
                    with gr.Row():
                        telefono = gr.Textbox(label="Teléfono")
                        correo = gr.Textbox(label="Correo")
                    btn_cv = gr.Button("✨ Generar mi CV para esta área", variant="primary")
                    feedback = gr.Markdown()
            with gr.Row():
                cuerpo = gr.Textbox(label="Edita tu CV (Markdown)", lines=18, scale=1)
                with gr.Column(scale=1):
                    gr.Markdown("**Vista previa**")
                    previa = gr.Markdown("_Genera tu CV para verlo aquí._")
            with gr.Row():
                btn_pdf = gr.Button("⬇️ Descargar PDF")
                archivo_pdf = gr.File(label="Tu CV en PDF")

        # ---------------- 3
        with gr.Tab("3. Entrevista de práctica"):
            gr.Markdown(
                f"Una entrevista simulada con {agents.N_PREGUNTAS} preguntas basadas en **tu CV** y el **área que elegiste**. "
                "Responde como si fuera real; al final recibes retroalimentación."
            )
            btn_entrevista = gr.Button("🎙️ Empezar entrevista", variant="primary")
            chat_ent = gr.Chatbot(type="messages", height=380, label="Entrevistador/a")
            with gr.Row():
                entrada_ent = gr.Textbox(placeholder="Tu respuesta…", show_label=False, scale=5)
                btn_enviar_ent = gr.Button("Enviar", scale=1)
            mic_ent = gr.Audio(
                        sources=["microphone"], type="filepath", label="🎤 o responde con tu voz (opcional)",
                        waveform_options=gr.WaveformOptions(show_recording_waveform=False), visible=VOZ,
                    )
            btn_feedback = gr.Button("📋 Ver mi feedback", variant="secondary")
            feedback_ent = gr.Markdown()

    # ---------------- Eventos
    paneles = [html_habilidades, html_areas, borrador, privacidad, area]

    def _espejo(html_h, html_a):
        return html_h, html_a

    btn_comenzar.click(comenzar, [tarjetas, extra, estado], [chat, estado, *paneles]).then(
        _espejo, [html_habilidades, html_areas], [html_habilidades_2, html_areas_2]
    )
    for disparador in (entrada.submit, btn_enviar.click):
        disparador(agregar_mensaje, [entrada, chat], [entrada, chat]).then(
            responder_orientador, [chat, estado], [chat, estado, *paneles]
        ).then(_espejo, [html_habilidades, html_areas], [html_habilidades_2, html_areas_2])
    mic.change(voz_a_texto, [mic, entrada], [entrada, mic])

    contacto = [nombre, comuna, telefono, correo]
    btn_cv.click(generar_cv, [area, *contacto, estado], [cuerpo, previa, feedback, estado])
    for campo in (*contacto, cuerpo):
        campo.change(vista_previa, [*contacto, cuerpo], previa)
    btn_pdf.click(descargar_pdf, [*contacto, cuerpo], archivo_pdf)

    btn_entrevista.click(iniciar_entrevista, [area, cuerpo, estado], [chat_ent, estado, feedback_ent])
    for disparador in (entrada_ent.submit, btn_enviar_ent.click):
        disparador(agregar_mensaje, [entrada_ent, chat_ent], [entrada_ent, chat_ent]).then(
            responder_entrevistador, [chat_ent, area, cuerpo, estado], [chat_ent, estado]
        )
    mic_ent.change(voz_a_texto, [mic_ent, entrada_ent], [entrada_ent, mic_ent])
    btn_feedback.click(ver_feedback, [area, cuerpo, estado], feedback_ent)


if __name__ == "__main__":
    print("Cargando modelo de embeddings y avisos…")
    skills.demanda_por_area()  # precarga para que la primera respuesta sea rápida
    demo.launch()
