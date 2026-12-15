"""Vistas HTML: mapa de habilidades, calce por área y retroalimentación."""
from html import escape

COLORES = {"Técnica": ("#1d4ed8", "#dbeafe"), "Transversal": ("#047857", "#d1fae5")}


def mapa_habilidades(competencias: dict) -> str:
    if not competencias:
        return "<p style='color:#6b7280'>Tus habilidades aparecerán aquí mientras conversamos ✨</p>"
    bloques = []
    for tipo, titulo in (("Técnica", "Técnicas"), ("Transversal", "Transversales")):
        items = sorted((c for c in competencias.values() if c["tipo"] == tipo), key=lambda c: -c["fuerza"])
        if not items:
            continue
        texto, fondo = COLORES[tipo]
        chips = "".join(
            f"<span title='{escape(' / '.join(c['evidencias'][:3]))}' style='display:inline-block;margin:3px;"
            f"padding:4px 10px;border-radius:999px;background:{fondo};color:{texto};font-weight:600;"
            f"font-size:{13 + min(c['fuerza'], 4) * 1.5}px'>{escape(c['nombre'])}"
            f"{' ×' + str(c['fuerza']) if c['fuerza'] > 1 else ''}</span>"
            for c in items
        )
        bloques.append(f"<div style='margin-bottom:8px'><b>{titulo}</b><br>{chips}</div>")
    total = len(competencias)
    return (
        f"<div><p style='margin:0 0 6px'>🎉 Descubrimos <b>{total}</b> habilidad{'es' if total != 1 else ''}. "
        f"Pasa el mouse para ver de dónde salió cada una.</p>{''.join(bloques)}</div>"
    )


def mapa_areas(areas: list[dict], limite: int = 7) -> str:
    if not areas or all(a["calce"] == 0 for a in areas):
        return "<p style='color:#6b7280'>Cuando detectemos habilidades, te mostraremos hacia dónde apuntar 🎯</p>"
    filas = []
    for a in areas[:limite]:
        color = "#16a34a" if a["calce"] >= 50 else "#f59e0b" if a["calce"] >= 25 else "#9ca3af"
        faltan = f"<div style='font-size:12px;color:#6b7280'>Te falta: {escape(', '.join(a['faltan']))}</div>" if a["faltan"] else ""
        filas.append(
            f"<div style='margin:6px 0'><div style='display:flex;justify-content:space-between'>"
            f"<span><b>{escape(a['area'])}</b></span><span>{a['calce']}%</span></div>"
            f"<div style='background:#e5e7eb;border-radius:6px;height:10px'>"
            f"<div style='width:{a['calce']}%;background:{color};height:10px;border-radius:6px'></div></div>{faltan}</div>"
        )
    return (
        "<div><p style='margin:0 0 4px;font-size:12px;color:#6b7280'>% de lo que piden los avisos del área "
        "que ya cubres (avisos ficticios de ejemplo)</p>" + "".join(filas) + "</div>"
    )


def feedback_cv(consejos: list[str], area: dict | None) -> str:
    partes = []
    if area:
        partes.append(f"### 🎯 Calce con {area['area']}: {area['calce']}%")
        if area["tienes"]:
            partes.append(f"**Ya tienes:** {', '.join(area['tienes'])}")
        if area["faltan"]:
            partes.append(f"**Para subir tu calce, trabaja en:** {', '.join(area['faltan'])}")
    if consejos:
        partes.append("### 💡 Consejos para tu CV")
        partes += [f"- {c}" for c in consejos]
    return "\n\n".join(partes) if partes else ""


def feedback_entrevista(ev: dict) -> str:
    if not ev:
        return "No pude generar la retroalimentación. Intenta de nuevo."
    try:
        puntaje = max(1, min(5, int(ev.get("puntaje", 3))))
    except (TypeError, ValueError):
        puntaje = 3
    partes = [f"## {'⭐' * puntaje}{'☆' * (5 - puntaje)}  ({puntaje}/5)", ev.get("resumen", "")]
    if ev.get("fortalezas"):
        partes.append("### ✅ Lo que hiciste bien\n" + "\n".join(f"- {f}" for f in ev["fortalezas"]))
    if ev.get("mejoras"):
        partes.append("### 🔧 Para la próxima\n" + "\n".join(f"- {m}" for m in ev["mejoras"]))
    for i, p in enumerate(ev.get("preguntas", []), 1):
        if not isinstance(p, dict):
            continue
        partes.append(
            f"#### Pregunta {i}: {p.get('pregunta', '')}\n{p.get('comentario', '')}\n\n"
            f"> 💬 **Respuesta sugerida:** {p.get('respuesta_sugerida', '')}"
        )
    return "\n\n".join(x for x in partes if x)
