"""Base de datos liviana: SQLite (incluido en Python) usado como almacén de documentos JSON.

Es la misma idea de LiteDB (que es solo para .NET): colecciones de documentos en un único archivo,
sin servidor. Cada colección es una tabla (id, datos JSON, creado, actualizado).

Colecciones:
- sesiones:   conversación anonimizada, perfil, habilidades, áreas, CV y entrevista de cada sesión.
- pasaportes: pasaportes de habilidades (anónimos), para que sobrevivan a un reinicio.
- contactos:  solicitudes de contacto de pymes a candidatos.

Nunca se guardan los datos de contacto del CV (nombre, teléfono, correo, comuna): solo viajan al PDF.
"""
import json
import os
import sqlite3
import threading
import uuid
from datetime import datetime
from pathlib import Path

RUTA = Path(os.getenv("DB_PATH", Path(__file__).resolve().parent.parent / "data" / "primerpaso.db"))
COLECCIONES = ("sesiones", "pasaportes", "contactos")

_lock = threading.Lock()
_con: sqlite3.Connection | None = None


def _conexion() -> sqlite3.Connection:
    global _con
    if _con is None:
        RUTA.parent.mkdir(parents=True, exist_ok=True)
        _con = sqlite3.connect(RUTA, check_same_thread=False)
        _con.execute("PRAGMA journal_mode=WAL")
        for c in COLECCIONES:
            _con.execute(
                f"CREATE TABLE IF NOT EXISTS {c} (id TEXT PRIMARY KEY, datos TEXT NOT NULL, "
                "creado TEXT NOT NULL, actualizado TEXT NOT NULL)"
            )
        _con.commit()
    return _con


def _col(coleccion: str) -> str:
    if coleccion not in COLECCIONES:
        raise ValueError(f"Colección desconocida: {coleccion}")
    return coleccion


def guardar(coleccion: str, doc_id: str, doc: dict) -> None:
    """Inserta o reemplaza un documento (upsert)."""
    ahora = datetime.now().isoformat(timespec="seconds")
    datos = json.dumps(doc, ensure_ascii=False, default=list)
    with _lock:
        con = _conexion()
        con.execute(
            f"INSERT INTO {_col(coleccion)} (id, datos, creado, actualizado) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET datos = excluded.datos, actualizado = excluded.actualizado",
            (doc_id, datos, ahora, ahora),
        )
        con.commit()


def borrar(coleccion: str, doc_id: str) -> None:
    with _lock:
        con = _conexion()
        con.execute(f"DELETE FROM {_col(coleccion)} WHERE id = ?", (doc_id,))
        con.commit()


def insertar(coleccion: str, doc: dict) -> str:
    doc_id = uuid.uuid4().hex[:12]
    guardar(coleccion, doc_id, doc)
    return doc_id


def obtener(coleccion: str, doc_id: str) -> dict | None:
    with _lock:
        fila = _conexion().execute(f"SELECT datos FROM {_col(coleccion)} WHERE id = ?", (doc_id,)).fetchone()
    return json.loads(fila[0]) if fila else None


def todos(coleccion: str) -> list[dict]:
    with _lock:
        filas = _conexion().execute(f"SELECT datos FROM {_col(coleccion)} ORDER BY creado").fetchall()
    return [json.loads(f[0]) for f in filas]


def contar() -> dict:
    with _lock:
        con = _conexion()
        return {c: con.execute(f"SELECT COUNT(*) FROM {c}").fetchone()[0] for c in COLECCIONES}


def todos_con_id(coleccion: str) -> list[tuple[str, dict, str]]:
    """Como todos(), pero con (id, documento, creado) para poder referirse a cada uno."""
    with _lock:
        filas = _conexion().execute(f"SELECT id, datos, creado FROM {_col(coleccion)} ORDER BY creado").fetchall()
    return [(f[0], json.loads(f[1]), f[2]) for f in filas]
