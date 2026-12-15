# PrimerPaso

**Tu primer CV, conversando.**
Hackathon Samsung Innovation Campus Chile 2026 · Línea 1: Acceso al primer empleo.

Muchos jóvenes creen que no tienen experiencia, aunque hayan atendido el almacén familiar, repartido pedidos, cuidado a sus hermanos o vendido por Instagram. No saben contarlo en un CV, y su postulación queda vacía o no pasa los filtros automáticos (ATS). Las pymes, por su parte, no tienen cómo ver esas habilidades reales.

En PrimerPaso el joven **conversa por voz con Paso**, un personaje animado que le pregunta por su vida diaria y descubre sus habilidades sin que tenga que nombrarlas. Con eso arma su primer **CV en formato Harvard compatible con ATS**, practica una **entrevista con feedback** y obtiene un **Pasaporte de habilidades** anónimo que las pymes pueden ver por QR.

> ChatGPT le responde a quien sabe preguntar. Paso le pregunta a quien cree que no tiene nada que contar.

![Conversación con Paso](docs/capturas/2_conversacion.png)

---

## Contenido

- [Qué hace](#qué-hace)
- [Capturas](#capturas)
- [Cómo funciona la IA](#cómo-funciona-la-ia)
- [Arquitectura](#arquitectura)
- [Instalación y ejecución](#instalación-y-ejecución)
- [Variables de entorno](#variables-de-entorno)
- [API](#api)
- [Privacidad y datos](#privacidad-y-datos)
- [Datos y fuentes](#datos-y-fuentes)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Despliegue](#despliegue)
- [Limitaciones conocidas](#limitaciones-conocidas)
- [Próximos pasos](#próximos-pasos)

---

## Qué hace

### Para el joven: un onboarding en 5 pasos

| Paso | Qué pasa |
|---|---|
| **1. Conversa con Paso** | Pantalla completa con el personaje y subtítulos en vivo. Se conversa por voz en tiempo real o escribiendo. Paso no hace un formulario: pregunta por la vida diaria. Un contador muestra las habilidades que va detectando. |
| **2. Lo que Paso descubrió** | Habilidades técnicas y transversales, cada una con la frase del joven que la respalda; áreas laborales con su porcentaje de calce; borrador del CV; **perfiles ChileValora más cercanos** y **cursos gratuitos** para lo que falta. |
| **3. Tu CV** | Elige un área, agrega sus datos de contacto (la IA nunca los ve) y descarga un **PDF en formato Harvard compatible con ATS**. Puede editar el texto antes de descargar. |
| **4. Entrevista de práctica** | Una entrevistadora virtual hace 4 preguntas basadas en su CV y el área. Al final entrega puntaje, fortalezas, mejoras y respuestas sugeridas. |
| **5. Pasaporte de habilidades** | Link y QR anónimos (`/p/{id}`, "Candidato #XXXX") con habilidades, evidencia, áreas, avisos compatibles, perfiles ChileValora y plan de cursos. |

**Mi panel (`/mi`)**: el joven ve su recorrido, sus habilidades, su pasaporte, su CV, su entrevista y las **pymes que quieren contactarlo**, con la información de cada pyme y su mensaje. Decide si acepta o no.

La sesión se guarda: si se recarga la página, se retoma donde quedó.

### Para la pyme (`/pyme`)

La pyme elige uno de sus avisos y ve a los candidatos **anónimos ordenados por calce**, con lo que cumplen, lo que les falta y una frase real de su conversación como evidencia. Puede solicitar contacto con un mensaje opcional; el joven decide si acepta y la pyme ve la respuesta en su panel.

---

## Capturas

| | |
|---|---|
| ![Inicio](docs/capturas/1_inicio.png) **Inicio:** Paso a pantalla completa | ![Lo que Paso descubrió](docs/capturas/3_descubierto.png) **Siguientes pasos:** ChileValora y cursos |
| ![CV](docs/capturas/4_cv.png) **Tu CV** con vista previa Harvard | ![CV en PDF](docs/capturas/5_cv_pdf.png) **PDF** compatible con ATS |
| ![Entrevista](docs/capturas/6_entrevista.png) **Entrevista** de práctica | ![Pasaporte](docs/capturas/7_pasaporte.png) **Pasaporte** de habilidades |
| ![Mi panel](docs/capturas/8_mi_panel.png) **Mi panel** del candidato | ![Vista pyme](docs/capturas/9_pyme.png) **Vista pyme** |

---

## Cómo funciona la IA

```
Voz del joven ──► OpenAI Realtime (gpt-realtime-mini, WebRTC) ──► Paso responde con voz
      │
      └─► gpt-4o-transcribe ──► texto de cada frase
                                    │
                                    ▼
             1. Privacidad: se omiten frases con datos sensibles (edad, estado civil,
                dirección, renta...) y se ocultan RUT, teléfono, correo y enlaces
                                    │
                                    ▼
             2. Extracción del perfil (gpt-5.4-mini): experiencias, logros,
                frases de evidencia y habilidades. Regla: no inventar nada
                                    │
                                    ▼
             3. Match de habilidades en dos pasos
                a) Embeddings locales (Hugging Face) proponen las 3 competencias
                   más parecidas de un catálogo de 45
                b) gpt-5.4-mini valida cuáles demuestra de verdad la frase
                                    │
                                    ▼
             4. Calce por área = demanda cubierta / demanda total de los avisos
                                    │
                                    ▼
             Panel en vivo ─► CV ─► Entrevista ─► Pasaporte ─► Pymes
```

| Componente | Qué hace | Tecnología |
|---|---|---|
| Voz en tiempo real | Paso y la entrevistadora conversan por voz | OpenAI Realtime `gpt-realtime-mini` (WebRTC, clave temporal emitida por el servidor) |
| Transcripción | Subtítulos y texto para extraer el perfil | `gpt-4o-transcribe` con pista de vocabulario chileno, reducción de ruido y detección semántica de turnos |
| Extracción, validación, CV y evaluación | Perfil, match de habilidades, CV y feedback de la entrevista | `gpt-5.4-mini` |
| Match de habilidades | Propone competencias parecidas a cada frase | Hugging Face `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`, en el servidor |
| Privacidad | Oculta datos personales y omite datos sensibles | Expresiones regulares; NER opcional `mrm8488/bert-spanish-cased-finetuned-ner` |
| Auditoría de frases | Separa frases útiles de ruido y datos sensibles | Patrones; zero-shot BETO opcional `Recognai/bert-base-spanish-wwm-cased-xnli` |
| CV en PDF | CV Harvard con texto seleccionable | fpdf2 |
| Persistencia | Sesiones, pasaportes y solicitudes de contacto | SQLite (un solo archivo) |

**Por qué dos pasos en el match:** con solo embeddings, frases como "reparto a domicilio" se confundían con "cuidado de niños" o "uso de planillas" con "ventas". Los embeddings proponen candidatas rápido y barato; el modelo de lenguaje confirma solo las que la frase demuestra.

**CV Harvard compatible con ATS:** una columna, texto real (sin imágenes ni tablas), títulos estándar (Perfil, Educación, Experiencia, Habilidades), organización en negrita, cargo en cursiva, fechas a la derecha y viñetas con verbos de acción. El redactor solo usa información del perfil: no inventa empresas, fechas ni cifras.

---

## Arquitectura

- **Backend:** FastAPI (`api.py`) sirve la API y los archivos estáticos.
- **Frontend:** HTML, CSS y JavaScript sin framework (`static/`). Mascota animada en 3D con Three.js y respaldo en canvas.
- **Voz:** el navegador se conecta directo a OpenAI por WebRTC con una clave temporal; la clave real nunca sale del servidor.
- **Base de datos:** SQLite usado como colecciones de documentos JSON (`core/db.py`).
- **Respaldo sin voz:** si no hay micrófono o permiso, todo el flujo funciona escribiendo y el personaje responde con la voz del navegador.

---

## Instalación y ejecución

Requisitos: Python 3.10 o superior, una clave de OpenAI y Chrome o Edge (para el micrófono).

```bash
git clone <url-del-repositorio>
cd primerpaso
python -m venv .venv
# Windows: .venv\Scripts\activate    |    Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # pega tu OPENAI_API_KEY en .env
python api.py                 # abre http://127.0.0.1:8000
```

- La primera ejecución descarga el modelo de embeddings (unos 470 MB).
- Páginas: `/` (onboarding), `/mi` (panel del candidato), `/pyme` (vista pyme), `/p/{id}` (pasaporte público).
- Para la demo se puede saltar a una pantalla con `/#s1` … `/#s5`.
- **Versión de respaldo** con Gradio y sin personaje: `python app.py` → http://127.0.0.1:7860.
- **Costo aproximado:** la voz en tiempo real cuesta unos centavos de dólar por minuto; la llamada se corta sola a los 12 minutos.

---

## Variables de entorno

| Variable | Por defecto | Para qué |
|---|---|---|
| `OPENAI_API_KEY` | (obligatoria) | Clave de OpenAI |
| `OPENAI_MODEL` | `gpt-5.4-mini` | Extractor, validación del match, CV, evaluador y modo texto |
| `OPENAI_REALTIME_MODEL` | `gpt-realtime-mini` | Voz en tiempo real |
| `OPENAI_REALTIME_TRANSCRIBE` | `gpt-4o-transcribe` | Transcripción durante la llamada |
| `OPENAI_TRANSCRIBE_MODEL` | `gpt-4o-transcribe` | Transcripción de respaldo (`/api/voz`) |
| `VOZ_PASO` / `VOZ_ENTREVISTA` | `marin` / `cedar` | Voces de los personajes |
| `VAD_EAGERNESS` | `low` | Qué tan rápido responde Paso al terminar de hablar (`low`, `medium`, `high`) |
| `VALIDAR_CON_IA` | `1` | `0` = match solo con embeddings |
| `EMBEDDINGS_MODEL` | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Modelo de embeddings |
| `UMBRAL_EVIDENCIA`, `UMBRAL_SECUNDARIO`, `MARGEN_EVIDENCIA`, `UMBRAL_REQUISITO` | ver `core/skills.py` | Ajuste fino del match |
| `ENABLE_NER` | `0` | `1` = también oculta nombres de personas con NER |
| `ENABLE_BETO` | `0` | `1` = usa el clasificador zero-shot BETO en `/api/filtro` |
| `DB_PATH` | `data/primerpaso.db` | Archivo de la base SQLite |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Dirección del servidor (`HOST=0.0.0.0` para exponerlo) |

---

## API

| Método | Ruta | Para qué |
|---|---|---|
| POST | `/api/sesion` | Crea una sesión |
| GET | `/api/sesion/{id}` | Retoma una sesión guardada |
| POST | `/api/realtime/token` | Clave temporal para la voz (`modo`: `orientador` o `entrevista`) |
| POST | `/api/transcripcion` | Recibe cada frase de la llamada y actualiza el perfil |
| POST | `/api/mensaje` | Conversación por texto con Paso |
| POST | `/api/voz` | Transcripción suelta de un audio |
| POST | `/api/cv` | Genera el CV para un área |
| POST | `/api/pdf` | Descarga el CV en PDF (datos de contacto solo aquí) |
| POST | `/api/entrevista/iniciar` · `/responder` · `/feedback` | Entrevista por texto y evaluación |
| POST | `/api/pasaporte` | Crea el pasaporte de la sesión |
| GET | `/api/pasaporte/{id}` · `/qr.svg` | Pasaporte público y su QR |
| GET | `/api/pyme/avisos` · `/api/pyme/candidatos?aviso=` | Avisos y candidatos ordenados por calce |
| POST | `/api/pyme/contacto` | Solicitud de contacto de una pyme (mensaje opcional) |
| GET / POST | `/api/contactos?sesion=` · `/api/contactos/{id}/responder` | Solicitudes que ve el joven y su respuesta |
| POST | `/api/filtro` | Auditoría de una transcripción: frases útiles y descartadas |
| GET | `/api/db/resumen` | Cantidad de documentos en cada colección |

---

## Privacidad y datos

- **Paso nunca pide datos personales.** Nombre, comuna, teléfono y correo se escriben solo en el paso del CV y se usan **únicamente para armar el PDF**: no se envían a la IA ni se guardan.
- **Datos que no van en un CV en Chile** (edad, estado civil, hijos, religión o política, dirección exacta, pretensión de renta): la frase completa se reemplaza por `[dato personal omitido]` antes de procesarla (`core/filtro_cv.py`). Así se protege al joven de la discriminación.
- Antes de procesar cualquier texto se ocultan **RUT, teléfonos, correos y enlaces** (`core/privacy.py`). Con `ENABLE_NER=1` también se ocultan nombres de personas.
- **Qué se guarda** (`data/primerpaso.db`):
  - `sesiones`: la conversación ya anonimizada, el perfil, las habilidades, las áreas, el CV y la entrevista.
  - `pasaportes`: los pasaportes anónimos, para que los links y QR sigan funcionando.
  - `contactos`: las solicitudes de las pymes, su mensaje y la respuesta del joven.
- Las pymes nunca ven el identificador de sesión ni datos de contacto.
- **Límite honesto:** en la llamada por voz el audio va directo a OpenAI para responder en tiempo real. Paso tiene instrucciones de no pedir ni repetir datos personales, y el filtro los borra antes de extraer el perfil.
- Para borrar todo: detén el servidor y elimina `data/primerpaso.db`.

---

## Datos y fuentes

- `data/competencias.csv`: catálogo de 45 competencias técnicas y transversales, inspirado en las habilidades transversales de **ESCO** y en los perfiles ocupacionales de **ChileValora**.
- `data/avisos.csv` y `data/avisos_detalle.json`: **23 avisos y pymes ficticios** en 7 áreas, escritos a partir de requisitos típicos de portales de empleo chilenos. No hay empresas ni personas reales; la interfaz los marca como ejemplo.
- `data/pasaportes_demo.json`: 10 perfiles **ficticios** para la vista pyme, marcados como "Perfil de demostración".
- `data/chilevalora.json`: 20 perfiles ocupacionales **oficiales y vigentes** del [registro público de ChileValora](https://certificacion.chilevalora.gob.cl/ChileValora-publica/perfilesList.html), verificados el 15 de diciembre de 2026. La relación entre cada perfil y nuestras competencias la definió el equipo.
- `data/cursos.json`: 30 cursos gratuitos en español para 21 competencias (Capacítate para el empleo, OPS/OMS, Cisco NetAcad, Coursera en modo oyente, Microsoft, Duolingo y otros), verificados el 15 de diciembre de 2026.
- `data/tarjetas.json`: situaciones de vida que usa la versión Gradio.

---

## Estructura del proyecto

```
api.py                     Backend FastAPI (versión principal)
app.py, core/ui.py         Versión de respaldo en Gradio
core/
  agents.py                Prompts: Paso (voz y texto), extractor, validador, redactor de CV, entrevistador, evaluador
  realtime.py              Claves temporales para la voz en tiempo real
  llm.py                   Cliente de OpenAI
  skills.py                Embeddings: candidatas, mapa de habilidades, demanda y calce por área
  privacy.py               Anonimización (regex + NER opcional)
  filtro_cv.py             Filtro de datos sensibles y auditoría de frases (BETO opcional)
  cv.py                    CV en Markdown y PDF Harvard
  pasaporte.py             Pasaportes, calce por aviso y candidatos
  recursos.py              Perfiles ChileValora cercanos y cursos para lo que falta
  db.py                    Base SQLite (colecciones de documentos JSON)
static/
  index.html, onboarding.css   Onboarding de 5 pasos
  mi.html, mi.css              Panel del candidato
  pyme.html                    Vista pyme
  pasaporte.html, pasaporte.css  Pasaporte público
  tokens.css, estilos.css      Sistema visual compartido
  mascota.js, mascota3d.js     Personajes animados
data/                      Catálogo, avisos, perfiles demo, ChileValora y cursos
docs/                      Diseño, contratos entre piezas y capturas
```

---

## Despliegue

1. Configura las variables de entorno en el servidor (`OPENAI_API_KEY` como secreto, nunca en el repositorio).
2. Usa `HOST=0.0.0.0` y el `PORT` que indique la plataforma.
3. **Sirve la app con HTTPS:** el navegador solo permite usar el micrófono en `https` o en `localhost`.
4. Guarda `data/primerpaso.db` en un disco persistente (o cambia `DB_PATH`), para que los pasaportes y sus QR no se pierdan al reiniciar.
5. El QR usa la dirección pública del servidor, así que funciona desde cualquier celular.

---

## Limitaciones conocidas

- Los avisos, las pymes y 10 de los perfiles son ficticios, para la demostración.
- Las solicitudes de contacto quedan registradas y visibles para ambos lados, pero todavía no se envían correos ni notificaciones.
- En la llamada por voz el audio pasa por OpenAI.
- Al imprimir un pasaporte con muchas habilidades salen 3 páginas.

---

## Próximos pasos

- Conectar con avisos reales (por ejemplo, la Bolsa Nacional de Empleo) para que el calce use la demanda real.
- Notificar al joven por correo o WhatsApp cuando una pyme quiere contactarlo.
- Un camino hacia la certificación de competencias de ChileValora.
- Llevar a Paso a WhatsApp con notas de voz, para llegar a jóvenes sin computador.
- Alianzas con OMIL municipales y liceos técnico-profesionales.
