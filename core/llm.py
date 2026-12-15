"""Cliente mínimo de OpenAI: respuestas en JSON, texto libre y transcripción de voz."""
import json
import os

from openai import OpenAI

_client = None


def _cliente() -> OpenAI:
    global _client
    if _client is None:
        if not os.getenv("OPENAI_API_KEY"):
            raise RuntimeError(
                "Falta OPENAI_API_KEY. Copia .env.example a .env y pega tu clave."
            )
        _client = OpenAI()
    return _client


def _modelo() -> str:
    return os.getenv("OPENAI_MODEL", "gpt-5.4-mini")


def chat_json(mensajes: list[dict]) -> dict:
    """Pide al modelo un objeto JSON. Si la respuesta no es JSON válido, devuelve {}."""
    resp = _cliente().chat.completions.create(
        model=_modelo(),
        messages=mensajes,
        response_format={"type": "json_object"},
    )
    texto = resp.choices[0].message.content or "{}"
    try:
        datos = json.loads(texto)
    except json.JSONDecodeError:
        return {}
    return datos if isinstance(datos, dict) else {}


def chat_texto(mensajes: list[dict]) -> str:
    resp = _cliente().chat.completions.create(model=_modelo(), messages=mensajes)
    return (resp.choices[0].message.content or "").strip()


def transcribir(ruta_audio: str) -> str:
    """Transcribe un audio grabado desde el micrófono (opcional en la app)."""
    with open(ruta_audio, "rb") as f:
        resp = _cliente().audio.transcriptions.create(
            model=os.getenv("OPENAI_TRANSCRIBE_MODEL", "gpt-4o-transcribe"),
            file=f,
            language="es",
        )
    return (resp.text or "").strip()


def hablar(texto: str, voz: str) -> bytes:
    """Lee un texto con la MISMA voz de OpenAI que usa la llamada en tiempo real (modo texto)."""
    resp = _cliente().audio.speech.create(
        model=os.getenv("OPENAI_TTS_MODEL", "gpt-4o-mini-tts"),
        voice=voz,
        input=texto,
        instructions="Habla en español de Chile, con tono cálido, cercano y natural. Mantén siempre la misma voz.",
        response_format="mp3",
    )
    return resp.content
