"""Anonimiza el texto ANTES de enviarlo al modelo de lenguaje.

1. Expresiones regulares para correo, RUT, teléfono chileno y enlaces.
2. (Opcional, ENABLE_NER=1) un modelo NER en español de Hugging Face para ocultar nombres de personas.
3. Frases con datos que no van en un CV en Chile (edad, estado civil, hijos, religión, dirección,
   pretensión de renta) se omiten completas (core/filtro_cv.py, desde el notebook Cv.ipynb del equipo).
"""
import os
import re
from functools import lru_cache

PATRONES = [
    # Acotado para que un texto largo sin espacios no congele el servidor (backtracking).
    ("[CORREO]", re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@[\w-]{1,63}(?:\.[\w-]{1,63})+")),
    ("[ENLACE]", re.compile(r"https?://\S+|www\.\S+")),
    ("[RUT]", re.compile(r"(?<![\d.])\d{1,2}\.?\d{3}\.?\d{3}-[\dkK](?!\w)")),
    ("[TELÉFONO]", re.compile(r"(?<!\d)(?:\+?56[\s-]?)?9[\s.-]?\d{4}[\s.-]?\d{4}(?!\d)")),
]


@lru_cache(maxsize=1)
def _ner():
    if os.getenv("ENABLE_NER", "0") != "1":
        return None
    from transformers import pipeline

    return pipeline(
        "ner",
        model=os.getenv("NER_MODEL", "mrm8488/bert-spanish-cased-finetuned-ner"),
        aggregation_strategy="simple",
    )


def anonimizar(texto: str) -> tuple[str, int]:
    """Devuelve (texto_anonimizado, cantidad_de_datos_ocultados)."""
    from core import filtro_cv

    texto, motivos = filtro_cv.omitir_sensibles(texto)
    ocultos = len(motivos)
    for etiqueta, patron in PATRONES:
        texto, n = patron.subn(etiqueta, texto)
        ocultos += n

    ner = _ner()
    if ner is not None:
        personas = [e for e in ner(texto) if e.get("entity_group") == "PER"]
        for e in sorted(personas, key=lambda e: e["start"], reverse=True):
            texto = texto[: e["start"]] + "[NOMBRE]" + texto[e["end"]:]
            ocultos += 1
    return texto, ocultos
