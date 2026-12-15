"""Filtro de frases para el CV (integrado desde el notebook Cv.ipynb del equipo).

1. Datos que NO deben ir en un CV en Chile (edad, estado civil, hijos, religión, política,
   dirección exacta, pretensión de renta): la frase completa se reemplaza por
   "[dato personal omitido]" antes de procesarla. Se aplica siempre (core/privacy.py lo usa).
2. Auditoría de una transcripción completa (POST /api/filtro): separa frases útiles de las
   desechadas (saludos, muletillas, preguntas del entrevistador, datos sensibles) e indica si
   cada frase útil expresa una habilidad o un interés.
   - Por defecto usa solo patrones (rápido, sin descargar nada).
   - Con ENABLE_BETO=1 agrega el clasificador zero-shot BETO del notebook
     (Recognai/bert-base-spanish-wwm-cased-xnli, ~440 MB, más lento en CPU).
"""
import os
import re
import unicodedata
from functools import lru_cache

OMITIDO = "[dato personal omitido]"

# Datos que un CV en Chile no debe incluir (evita discriminación). Se comparan sin tildes.
PATRONES_SENSIBLES = [
    ("edad", r"\b(tengo\s+\d{2}\s+anos|mi edad es|naci el)\b"),
    ("estado civil", r"\b(soy casad[oa]|soy solter[oa]|soy divorciad[oa]|soy viud[oa]|estoy casad[oa])\b"),
    ("hijos", r"\btengo\s+\d+\s+hij[oa]s?\b"),
    ("religión o política", r"\b(mi religion|soy catolic[oa]|soy evangelic[oa]|soy creyente|partido politico|milito en)\b"),
    ("dirección", r"\b(mi direccion exacta|vivo en la calle|mi direccion es)\b|\b(calle|avenida|pasaje)\s+[a-z ]{2,30}\s\d{2,5}\b"),
    ("renta", r"\b(pretension(?:es)? de renta|sueldo liquido)\b"),
]

# Ruido típico de entrevista (solo para la auditoría, no para el flujo de conversación).
PATRONES_RUIDO = [
    ("saludo", r"^(hola|buenos dias|buenas tardes|buenas noches|muchas gracias|gracias por|un gusto|igualmente|chao|hasta luego|nos vemos)\b"),
    ("muletilla", r"^(si|no|claro|exacto|perfecto|entiendo|ok|vale|bueno|eh+|em+|mmm+|o sea|la verdad es que no)\b[.,!?\s]*$"),
    ("pregunta del entrevistador", r"^(entrevistador|reclutador|rrhh)\s*:|^\s*¿|\?\s*$"),
]

PATRONES_INTERES = [r"\bme\s+gust[ao]\b", r"\bme\s+interes[ao]\b", r"\bquiero\b", r"\bbusco\b", r"\baspiro\s+a\b",
                    r"\bme\s+apasiona\b", r"\bme\s+gustaria\b"]
PATRONES_HABILIDAD = [r"\bsoy\s+capaz\b", r"\bdestaco\b", r"\bdomino\b", r"\bmanejo\b", r"\bcuento\s+con\s+experiencia\b",
                      r"\bse\s+usar\b", r"\bhabilidad(?:es)?\b", r"\bsiempre\s+\w+", r"\bme\s+encargaba\b", r"\bayudaba\b",
                      r"\batendia\b", r"\bcuidaba\b", r"\borganizaba\b"]


def normalizar(texto: str) -> str:
    """Minúsculas, sin tildes y espacios compactos."""
    texto = "".join(c for c in unicodedata.normalize("NFD", texto.lower().strip()) if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", texto)


def segmentar(texto: str) -> list[str]:
    bloques = re.split(r"[\n\r]+|(?<=[.!?])\s+", texto)
    return [re.sub(r"^(candidat[oa]|postulante)\s*:\s*", "", b.strip(), flags=re.I) for b in bloques if b.strip()]


def motivo_sensible(frase: str) -> str:
    norm = normalizar(frase)
    return next((motivo for motivo, p in PATRONES_SENSIBLES if re.search(p, norm)), "")


def omitir_sensibles(texto: str) -> tuple[str, list[str]]:
    """Reemplaza cada frase con datos sensibles por OMITIDO. Devuelve (texto, motivos)."""
    motivos, partes = [], []
    for parte in re.split(r"(?<=[.!?\n])\s+", texto):
        m = motivo_sensible(parte)
        if m:
            motivos.append(m)
            partes.append(OMITIDO)
        else:
            partes.append(parte)
    return " ".join(partes), motivos


@lru_cache(maxsize=1)
def _beto():
    if os.getenv("ENABLE_BETO", "0") != "1":
        return None
    from transformers import pipeline

    return pipeline("zero-shot-classification", model=os.getenv("BETO_MODEL", "Recognai/bert-base-spanish-wwm-cased-xnli"))


def _clasifica(frase: str, etiqueta: str, umbral: float = 0.55) -> bool:
    beto = _beto()
    if beto is None:
        return False
    r = beto(frase, candidate_labels=[etiqueta, "otro dato"], multi_label=False)
    return r["labels"][0] == etiqueta and r["scores"][0] >= umbral


def auditar(texto: str) -> dict:
    """Clasifica cada frase de una transcripción: útil (habilidad / interés) o desechada (con motivo)."""
    utiles, desechadas = [], []
    for frase in segmentar(texto):
        norm = normalizar(frase)
        motivo = motivo_sensible(frase) or next((m for m, p in PATRONES_RUIDO if re.search(p, norm)), "")
        if not motivo and len(norm.split()) < 3:
            motivo = "muy corta"
        if motivo:
            desechadas.append({"frase": OMITIDO if motivo_sensible(frase) else frase, "motivo": motivo})
            continue
        interes = any(re.search(p, norm) for p in PATRONES_INTERES) or _clasifica(frase, "interés u objetivo profesional")
        habilidad = any(re.search(p, norm) for p in PATRONES_HABILIDAD) or _clasifica(frase, "habilidad técnica o blanda")
        utiles.append({"frase": frase, "habilidad": habilidad, "interes": interes})
    return {"utiles": utiles, "desechadas": desechadas, "beto": _beto() is not None}
