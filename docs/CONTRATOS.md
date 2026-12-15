# Contratos entre piezas (frontend, mascota y backend)

Tres agentes trabajan en paralelo. Cada uno SOLO edita sus archivos.

| Agente | Archivos que puede crear/editar |
|---|---|
| Mascota | `static/mascota.js`, `static/mascota-demo.html` |
| Backend | `api.py`, `core/pasaporte.py` (nuevo), `core/skills.py` (solo agregar funciones), `data/pasaportes_demo.json` (nuevo), `requirements.txt` |
| Frontend | `static/index.html`, `static/estilos.css` (nuevo), `static/pasaporte.html` (nuevo), `static/pyme.html` (nuevo) |

Entorno: Windows. Python del proyecto: `.venv/Scripts/python.exe` (ejecutar desde la carpeta del proyecto). Hay un servidor corriendo en el puerto 8000: NO lo detengas ni lo reinicies (el orquestador lo reinicia al final). Node está disponible para `node --check`.

---

## 1. Mascota (`static/mascota.js`)

Script clásico (no módulo) que define `window.Mascota`. Sin dependencias externas, sin internet.

```js
const m = new Mascota(contenedorElement, { variante: "paso" | "entrevista", tamano: 220 });
m.agente = 0..1;      // nivel de voz del personaje (lo setea el front ~60 veces/s mientras habla)
m.usuario = 0..1;     // nivel de voz del usuario (micrófono)
m.simulado = true|false; // true = "hablar" con animación simulada (modo texto, sin audio real)
m.estado("inactivo" | "escuchando" | "pensando" | "hablando" | "celebrando");
m.destruir();         // detiene la animación
```

- El front setea `agente`, `usuario` y `simulado` como propiedades simples; la mascota las lee en su propio `requestAnimationFrame`.
- `estado()` cambia la expresión/animación base; los niveles se superponen encima.
- `"celebrando"` se usa cuando aparecen habilidades nuevas (dura ~1,5 s y vuelve al estado anterior).
- Debe respetar `prefers-reduced-motion`.

## 2. Backend: pasaporte y vista pyme

Nuevos endpoints en `api.py` (registrar `/p/{id}` y `/pyme` ANTES del `app.mount("/", StaticFiles...)`):

| Método y ruta | Entrada | Salida |
|---|---|---|
| `POST /api/pasaporte` | `{"sesion": str}` | `{"id": str, "url": "/p/{id}"}` (400 si la sesión no tiene competencias) |
| `GET /api/pasaporte/{id}` | — | Pasaporte (ver abajo). 404 si no existe |
| `GET /api/pasaporte/{id}/qr.svg` | — | SVG del QR que apunta a `{origen}/p/{id}` (usar el host de la request) |
| `GET /p/{id}` | — | Sirve `static/pasaporte.html` |
| `GET /pyme` | — | Sirve `static/pyme.html` |
| `GET /api/pyme/avisos` | — | `[{"id": int, "area": str, "cargo": str, "empresa": str, "requisitos": [str]}]` |
| `GET /api/pyme/candidatos?aviso={id}` | — | `{"aviso": {...como arriba}, "candidatos": [Candidato]}` ordenados por calce desc |
| `POST /api/pyme/contacto` | `{"pasaporte": str, "aviso": int}` | `{"ok": true, "mensaje": str}` (simulado: el joven decide si comparte su contacto) |

Pasaporte:
```json
{
  "id": "A3F9K2",
  "alias": "Candidato #A3F9",
  "creado": "2026-12-15",
  "ficticio": false,
  "resumen": "1 frase (sin datos personales)",
  "experiencias": ["Repartidor/a en bicicleta (delivery)", "..."],
  "competencias": [{"id": "C09", "nombre": "...", "tipo": "Técnica|Transversal", "fuerza": 2, "evidencias": ["..."]}],
  "areas": [{"area": "...", "calce": 43}]
}
```
Candidato:
```json
{"id": "A3F9K2", "alias": "Candidato #A3F9", "calce": 80, "cumple": ["..."], "faltan": ["..."], "evidencia": "frase destacada", "ficticio": true, "url": "/p/A3F9K2"}
```
- Calce por aviso = % de los requisitos del aviso (mapeados a competencias) que el candidato tiene.
- Pasaportes en memoria + 10 demo de `data/pasaportes_demo.json` (marcados `"ficticio": true`). Sin datos personales.

## 3. Endpoints existentes (no cambian)

`POST /api/sesion`, `/api/realtime/token`, `/api/transcripcion`, `/api/mensaje`, `/api/cv`, `/api/pdf`, `/api/entrevista/iniciar|responder|feedback`. Ver `api.py`.
