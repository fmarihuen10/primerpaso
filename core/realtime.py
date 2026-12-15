"""Crea sesiones de voz en tiempo real (OpenAI Realtime API).

El servidor pide una clave TEMPORAL (dura ~1 minuto para conectarse) y se la entrega al navegador,
que se conecta directo a OpenAI por WebRTC. La clave real (OPENAI_API_KEY) nunca sale del servidor.
"""
import os

import httpx


PISTA_VOCABULARIO = (
    "Conversación en español de Chile con una persona joven que busca su primer empleo. "
    "Puede usar modismos: ya po, cachai, pololo, pega, al tiro, harto, bacán, fome, pa'. "
    "Lugares y marcas: feria, almacén, minimarket, Pedidos Ya, Uber Eats, Rappi, Instagram, "
    "Marketplace, WhatsApp, Excel, Canva, liceo, CFT, INACAP, Duoc UC, OMIL, SENCE."
)


def crear_sesion(instrucciones: str, voz: str) -> dict:
    cuerpo = {
        "session": {
            "type": "realtime",
            "model": os.getenv("OPENAI_REALTIME_MODEL", "gpt-realtime-mini"),
            "instructions": instrucciones,
            "audio": {
                "input": {
                    # gpt-4o-transcribe fue el más preciso y rápido con español de Chile en nuestras pruebas.
                    "transcription": {
                        "model": os.getenv("OPENAI_REALTIME_TRANSCRIBE", "gpt-4o-transcribe"),
                        "language": "es",
                        "prompt": PISTA_VOCABULARIO,
                    },
                    # Reduce ruido de ambiente para micrófono de notebook o audífonos.
                    "noise_reduction": {"type": "near_field"},
                    # Detecta cuándo la persona terminó la idea (no solo silencio) para no cortarla.
                    "turn_detection": {"type": "semantic_vad", "eagerness": os.getenv("VAD_EAGERNESS", "low")},
                },
                "output": {"voice": voz},
            },
        }
    }
    r = httpx.post(
        "https://api.openai.com/v1/realtime/client_secrets",
        headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
        json=cuerpo,
        timeout=20,
    )
    r.raise_for_status()
    datos = r.json()
    return {"value": datos["value"], "expires_at": datos.get("expires_at")}
