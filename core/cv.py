"""Armado del CV: borrador en vivo, versión final en Markdown y exportación a PDF.

Los datos de contacto solo se usan aquí (en el encabezado). Nunca se envían al modelo de lenguaje.
"""
import re

from fpdf import FPDF


def borrador_en_vivo(perfil: dict) -> str:
    """CV en construcción mientras se conversa (sin llamar a la IA)."""
    partes = []
    for e in perfil.get("experiencias", []):
        titulo = e.get("cargo_cv") or e.get("situacion") or "Experiencia"
        periodo = f" · {e['periodo']}" if e.get("periodo") else ""
        partes.append(f"**{titulo}**{periodo}")
        partes += [f"- {l}" for l in e.get("logros", [])]
    if perfil.get("educacion"):
        partes.append("\n**Educación**")
        partes += [f"- {_educacion(ed)}" for ed in perfil["educacion"]]
    if not partes:
        return "_Tu CV aparecerá aquí a medida que conversemos._"
    return "\n".join(partes)


def _educacion(ed: dict) -> str:
    texto = ", ".join(x for x in (ed.get("titulo"), ed.get("institucion")) if x)
    return f"{texto} ({ed['estado']})" if ed.get("estado") else texto


def _linea(izq: str, der: str = "") -> str:
    """Una línea con parte izquierda y, opcional, parte derecha ("izq | der")."""
    izq, der = (izq or "").strip(), (der or "").strip()
    return f"{izq} | {der}" if der else izq


def cuerpo_markdown(cv: dict) -> str:
    """CV en Markdown con convención Harvard (editable a mano):

        ## Sección                      -> título de sección con línea
        ### Organización | Lugar        -> negrita a la izquierda, texto a la derecha
        _Cargo o título_ | Periodo      -> cursiva a la izquierda, texto a la derecha
        - Viñeta                        -> viñeta
        **Etiqueta:** texto             -> línea con etiqueta en negrita
    """
    lineas = []
    if cv.get("resumen"):
        lineas += ["## Perfil", cv["resumen"].strip(), ""]
    if cv.get("educacion"):
        lineas.append("## Educación")
        for ed in cv["educacion"]:
            inst, titulo = (ed.get("institucion") or "").strip(), (ed.get("titulo") or "").strip()
            if inst and titulo:
                lineas.append("### " + _linea(inst, ed.get("lugar", "")))
                lineas.append(_linea(f"_{titulo}_", ed.get("estado", "")))
            else:
                lineas.append("### " + _linea(inst or titulo, ed.get("estado") or ed.get("lugar", "")))
            lineas.append("")
    if cv.get("experiencia"):
        lineas.append("## Experiencia")
        for e in cv["experiencia"]:
            org, cargo = (e.get("contexto") or "").strip(), (e.get("cargo") or "").strip()
            if org and cargo:
                lineas.append("### " + _linea(org, e.get("lugar", "")))
                lineas.append(_linea(f"_{cargo}_", e.get("periodo", "")))
            else:
                lineas.append("### " + _linea(org or cargo or "Experiencia", e.get("periodo") or e.get("lugar", "")))
            lineas += [f"- {v.strip()}" for v in e.get("vinetas", []) if v and v.strip()]
            lineas.append("")
    tecnicas, transversales = cv.get("habilidades_tecnicas", []), cv.get("habilidades_transversales", [])
    if tecnicas or transversales:
        lineas.append("## Habilidades")
        if tecnicas:
            lineas.append(f"**Técnicas:** {', '.join(tecnicas)}")
        if transversales:
            lineas.append(f"**Transversales:** {', '.join(transversales)}")
    return "\n".join(lineas).strip()


def encabezado(nombre: str, comuna: str, telefono: str, correo: str) -> str:
    contacto = " | ".join(x.strip() for x in (comuna, telefono, correo) if x and x.strip())
    return f"# {nombre.strip() or 'Tu nombre'}\n{contacto}\n"


def cv_completo(nombre, comuna, telefono, correo, cuerpo: str) -> str:
    return encabezado(nombre, comuna, telefono, correo) + "\n" + (cuerpo or "")


# ---------------------------------------------------------------- PDF (formato Harvard, compatible con ATS)

_REEMPLAZOS = {"“": '"', "”": '"', "‘": "'", "’": "'", "—": "-", "…": "...", "·": "|", "•": "-"}
_FUENTE = "Times"
_CODIFICACION = "windows-1252"  # incluye ñ, tildes y la raya "–" de los periodos


def _texto(texto: str) -> str:
    for a, b in _REEMPLAZOS.items():
        texto = texto.replace(a, b)
    texto = re.sub(r"\*\*(.+?)\*\*", r"\1", texto)
    texto = texto.encode(_CODIFICACION, "ignore").decode(_CODIFICACION)
    return re.sub(r"[ \t]{2,}", " ", texto).strip()


_latin1 = _texto  # compatibilidad


def _partir(linea: str) -> tuple[str, str]:
    """'Izquierda | Derecha' -> ('Izquierda', 'Derecha')."""
    if " | " in linea:
        izq, der = linea.rsplit(" | ", 1)
        return izq.strip(), der.strip()
    return linea.strip(), ""


def _cursiva(linea: str) -> str | None:
    """Devuelve el texto si la línea es '_texto_' o '*texto*' (antes de un ' | ' opcional)."""
    izq, _ = _partir(linea)
    m = re.fullmatch(r"(?:_(.+)_|\*(?!\*)(.+)\*)", izq)
    return (m.group(1) or m.group(2)) if m else None


def markdown_a_pdf(markdown: str, ruta: str) -> str:
    pdf = FPDF(format="Letter")
    pdf.core_fonts_encoding = _CODIFICACION
    pdf.set_margins(20, 18, 20)
    pdf.set_auto_page_break(True, margin=18)
    pdf.set_text_color(0, 0, 0)
    pdf.set_draw_color(0, 0, 0)
    pdf.set_lang("es-CL")
    pdf.set_creator("PrimerPaso")
    pdf.add_page()
    ancho = pdf.w - pdf.l_margin - pdf.r_margin
    CUERPO, ALTO = 11, 5.2

    def fuente(estilo="", tam=CUERPO):
        pdf.set_font(_FUENTE, estilo, tam)

    def parrafo(texto, estilo="", tam=CUERPO, alto=ALTO, align="L"):
        fuente(estilo, tam)
        pdf.multi_cell(ancho, alto, _texto(texto), align=align, new_x="LMARGIN", new_y="NEXT")

    def izq_der(izq, der, estilo_izq, estilo_der=""):
        """Izquierda (con salto de línea si es larga) y derecha alineada al margen derecho."""
        izq, der = _texto(izq), _texto(der)
        fuente(estilo_der)
        ancho_der = pdf.get_string_width(der) + 2 if der else 0
        y0 = pdf.get_y()
        fuente(estilo_izq)
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(ancho - ancho_der - (3 if der else 0), ALTO, izq, new_x="LMARGIN", new_y="NEXT")
        y1 = pdf.get_y()
        if der:
            fuente(estilo_der)
            pdf.set_xy(pdf.l_margin + ancho - ancho_der, y0)
            pdf.cell(ancho_der, ALTO, der, align="R")
            pdf.set_xy(pdf.l_margin, y1)

    nombre, tras_nombre, primera_seccion = "", False, True
    for bruta in markdown.splitlines():
        linea = bruta.strip()
        if not linea:
            if not tras_nombre:
                pdf.ln(1.2)
            continue
        if linea.startswith("# "):
            nombre = _texto(linea[2:])
            parrafo(nombre, "B", 16, 8, align="C")
            tras_nombre = True
            continue
        if tras_nombre:  # línea de contacto, centrada
            tras_nombre = False
            if not linea.startswith("#"):
                parrafo(linea, "", CUERPO, ALTO, align="C")
                pdf.ln(1)
                continue
        if linea.startswith("## "):
            pdf.ln(1.5 if primera_seccion else 3)
            primera_seccion = False
            parrafo(linea[3:], "B", 12, 6)
            y = pdf.get_y() + 0.3
            pdf.set_line_width(0.25)
            pdf.line(pdf.l_margin, y, pdf.l_margin + ancho, y)
            pdf.ln(1.8)
        elif linea.startswith("### "):
            pdf.ln(0.8)
            izq_der(*_partir(linea[4:]), "B")
        elif (texto := _cursiva(linea)) is not None:
            izq_der(texto, _partir(linea)[1], "I")
        elif linea.startswith(("- ", "* ", "• ")):
            fuente()
            sangria = 5
            pdf.set_x(pdf.l_margin + sangria)
            pdf.cell(4, ALTO, "\u2022")  # viñeta simple (•) en Windows-1252
            pdf.multi_cell(ancho - sangria - 4, ALTO, _texto(linea[2:]), new_x="LMARGIN", new_y="NEXT")
        elif (m := re.match(r"\*\*(.+?)\*\*\s*(.*)", linea)):
            fuente("B")
            pdf.set_x(pdf.l_margin)
            pdf.write(ALTO, _texto(m.group(1)) + " ")
            fuente()
            pdf.write(ALTO, _texto(m.group(2)))
            pdf.ln(ALTO)
        else:
            parrafo(linea)
    if nombre:
        pdf.set_title(f"CV {nombre}")
        pdf.set_author(nombre)
        pdf.set_subject("Currículum vitae")
    else:
        pdf.set_title("Currículum vitae")
    pdf.output(ruta)
    return ruta
