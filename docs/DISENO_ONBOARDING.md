# PrimerPaso: diseño del onboarding

Tokens en `static/tokens.css` (enlazar antes de la hoja propia). Este documento manda sobre `estilos.css` en lo visual; la lógica JS existente se conserva.

## 1. Idea

**Sujeto:** una persona joven en Chile que cree que no tiene nada que poner en un CV. **Trabajo de la interfaz:** que hable sin presión y luego vea, con evidencia, que sí tiene experiencia.

**Concepto: "de noche a día".** La conversación ocurre en un escenario azul noche, íntimo, donde Paso es la única fuente de luz y sus palabras aparecen como subtítulos grandes. Cuando la persona dice "listo", se levanta el telón: la pantalla pasa a papel claro y aparece todo lo que Paso anotó. Lo que se habló en la penumbra se vuelve un documento a la luz. Las pantallas de trabajo (revisión, CV, pasaporte) son claras y sobrias; las de conversación (Paso, entrevista) son de noche.

## 2. Plan de diseño

### Paleta (núcleo)

| Nombre | Hex | Rol |
|---|---|---|
| Noche | `#12214A` | Escenario de conversación. Azul profundo, no negro. |
| Papel | `#F4F6F9` | Fondo de pantallas de trabajo. Frío, no crema. |
| Tinta | `#14213D` | Texto principal. |
| Cobalto | `#2F5FE0` | Paso y la acción primaria (mismo azul que el cuerpo 3D de la mascota). |
| Verde evidencia | `#087A54` | Evidencia, verificado, entrevistadora (mismo verde que su variante 3D). |
| Ámbar | `#F2C14E` | Solo para "habilidad nueva" y el foco sobre noche. Nunca decorativo. |

Escenario de entrevista: `--c-noche-ent #0E2A2C` (noche verdosa), para que se note que habla otro personaje.

### Tipografía

- **Bricolage Grotesque** (500–800, eje óptico): títulos, subtítulos en vivo, botones, cifras de calce. Tiene carácter joven sin ser infantil; con `opsz` alto se ve editorial en los subtítulos grandes.
- **Atkinson Hyperlegible** (400/700): cuerpo, inputs, evidencias, texto del CV. Diseñada para máxima legibilidad; coherente con un producto que tiene que funcionar para cualquiera, en celular, con baja luz.
- Mono del sistema solo en el link del pasaporte y la franja MRZ de `pasaporte.html` (es un recurso real del documento, no adorno).
- Escala 1.25 sobre 17px (`--t-xs` a `--t-3xl`). Subtítulo del bot `--t-subtitulo` (22–34px). Línea máxima `--medida` 64ch. Cifras con `font-variant-numeric: tabular-nums`.

### Layout

- Conversación y entrevista: escenario a pantalla completa, todo **centrado** en una columna de `--s-ancho-escenario` (720px).
- Pantallas claras: contenido **alineado a la izquierda**, máximo `--s-ancho` (1120px), con una barra de acciones fija abajo que siempre dice cuál es el siguiente paso.
- Nada de grillas de tarjetas iguales. Se separa con espacio y, cuando hace falta, una sola línea `--c-linea`. Superficies blancas solo para lo que es "un objeto": la hoja del CV y la credencial del pasaporte.

### Principios

1. **Una pantalla, una tarea.** Cada pantalla tiene un título que es una frase y un único botón primario.
2. **Paso es la estrella.** En las pantallas de noche no hay nada más compitiendo: ni paneles, ni menú, ni contadores grandes.
3. **Todo lo descubierto trae su prueba.** Cada habilidad muestra la frase de la persona que la respalda. Eso es lo que genera confianza (y lo que ve la pyme).
4. **Privacidad visible, sin alarma.** Una línea corta y concreta en el lugar donde importa (inicio y datos de contacto), no un banner.
5. **Volver siempre es posible.** "Seguir conversando" está a un toque desde la revisión.

### Movimiento: un momento orquestado

**El telón** (pantalla 1 a 2, al tocar "Listo, ver lo que descubrimos"):
1. 0ms: el escenario de noche se desliza hacia arriba y se desvanece (`--m-lento`, `--e-salida`), dejando ver el papel.
2. 200ms: entra el título de la pantalla 2 (fade, sin desplazamiento).
3. 320ms en adelante: los chips de habilidades aparecen uno a uno, `--m-escalon` (60ms) entre cada uno, máximo 12 escalonados; el resto aparece junto.
4. Al terminar los chips: las barras de calce se llenan desde 0 (`--m-barra`).

Usar `document.startViewTransition` si existe; si no, clases CSS. Con `prefers-reduced-motion` todo aparece de inmediato.

Fuera de eso, solo movimiento que responde a algo: subtítulo nuevo (fade 280ms), chip nuevo en el contador (destello ámbar), estados de la mascota (los maneja `mascota3d.js`), barras que cambian de valor. Nada de entradas fade-and-slide en cada sección.

### Wireframes

**1. Conversación (escritorio)**
```
+--------------------------------------------------------------+
| PrimerPaso                 ━━ ── ── ── ──      Soy pyme      |  <- barra transparente sobre noche
|                                                 4 habilidades|  <- contador discreto
|                                                              |
|                         ( MASCOTA )                          |
|                          260 x 260                           |
|                      • Te estoy escuchando                   |  <- estado, pequeño
|                                                              |
|          "¿Y en el almacén de tu tía, qué hacías            |  <- subtítulo del bot, grande
|           cuando llegaba mucha gente?"                       |
|                      Atendía la caja y reponía...            |  <- lo último que dijo la persona, menor
|                                                              |
|                  [ (mic) Hablar con Paso ]                   |
|          [ Prefiero escribir...                    ] [>]     |
|            Ver toda la conversación                          |
|                                                              |
|          [ Listo, ver lo que descubrimos ]  <- aparece luego |
|   Sin nombre, sin RUT, sin teléfono. No guardamos nada.      |
+--------------------------------------------------------------+
```

**1. Conversación (móvil, 360px)**
```
+------------------------+
| PrimerPaso   ━ ─ ─ ─ ─ |
|          4 habilidades |
|      ( MASCOTA 170 )   |
|   • Te estoy escuchando|
| "¿Y en el almacén..."  |
|  Atendía la caja...    |
|                        |
|[(mic) Hablar con Paso ]|  <- ancho completo, abajo, al alcance del pulgar
|[Prefiero escribir.. ][>]|
| [Listo, ver lo que...] |
+------------------------+
```

**2. Lo que Paso descubrió**
```
+--------------------------------------------------------------+
| PrimerPaso                 ━━ ━━ ── ── ──      Soy pyme      |
|                                                              |
| Esto es lo que Paso descubrió                                |
| 7 habilidades, sacadas de lo que contaste.                   |
|                                                              |
| Tus habilidades                     | Hacia dónde apuntar    |
| Técnicas                            | Atención al cliente 82 |
| (Manejo de caja) (Inventario)       | ████████████░░         |
|   "Cuadraba la caja al cierre..."   | Bodega y logística  64 |
| Transversales                       | ████████░░░░░░         |
| (Responsabilidad) (Trato con...)    |                        |
|                                     | Tu CV en borrador      |
|                                     | Cajera, almacén fam.   |
|                                     | - Atendía 40 clientes..|
|--------------------------------------------------------------|
| [Seguir conversando]                      [Armar mi CV]      |  <- barra fija
+--------------------------------------------------------------+
```
Móvil: una columna en este orden: habilidades, hacia dónde apuntar, borrador. Barra fija con los dos botones 50/50.

**3. Tu CV**
```
| Tu CV, listo para enviar                                     |
| ¿A qué área postulas?        |  +------------------------+   |
| (o) Atención al cliente  82% |  |  HOJA DEL CV (blanca)  |   |
| ( ) Bodega y logística   64% |  |                        |   |
| Tus datos de contacto        |  |                        |   |
| [Nombre] [Comuna]            |  +------------------------+   |
| [Teléfono] [Correo]          |  Editar texto   Descargar PDF |
| Solo van en tu PDF. La IA    |                               |
| nunca los ve.                |                               |
| [Generar mi CV]              |                               |
|--------------------------------------------------------------|
| [Volver a lo descubierto]            [Practicar entrevista]  |
```
Móvil: formulario, luego la hoja, luego acciones.

**4. Entrevista**: mismo escenario que la pantalla 1 con `--c-noche-ent` y la mascota variante "entrevista". Al tocar "Terminar", los controles se reemplazan por el bloque de feedback (sobre papel, debajo del escenario, con scroll automático).

**5. Tu pasaporte**
```
| Tu Pasaporte de habilidades                                  |
| Compártelo con una pyme. Verán lo que sabes hacer, no tu     |
| nombre.                                                      |
|  +-------------------------------------------------------+  |
|  | (credencial noche)  [QR]  Tu link                     |  |
|  |                           [primerpaso.cl/p/x8k2] [Copiar]| |
|  |                           Ver mi pasaporte             |  |
|  +-------------------------------------------------------+  |
|  Anónimo: sin nombre ni contacto.                            |
|--------------------------------------------------------------|
| [Volver a mi CV]                                             |
```

## 3. Revisión del plan contra el brief

- **Primer borrador:** mantener IBM Plex + cobalto + paneles en tarjetas blancas con ícono en cada título. Eso es el kit de tarjetas SaaS (todo cortado en tarjetas iguales, misma sombra, mismo radio) y es justo lo que el usuario pidió dejar atrás. **Revisado:** sin tarjetas por sección; solo la hoja del CV y la credencial son objetos con superficie y sombra. Radios por jerarquía (0 escenario, 20 credencial, 12 botones, píldora chips).
- **Escenario oscuro con un acento brillante** es un cliché (fondo casi negro + verde ácido). **Revisado:** la noche es azul `#12214A`, no negro; el único "brillo" es la mascota misma (cobalto, igual que en 3D). El ámbar está restringido a una sola señal.
- **Mono para datos pequeños y etiquetas en mayúsculas** (lo que tenía la versión anterior: "PASO 01 · CONVERSACIÓN", contadores en mono). **Revisado:** fuera las etiquetas sobre títulos y las mayúsculas; cifras en Bricolage con números tabulares. Mono solo donde imita un documento real (MRZ).
- **Título con una palabra destacada en color** ("Conversemos." en cobalto). **Revisado:** los títulos son frases planas; el énfasis lo da el tamaño.
- **Stepper 01/02/03 en la barra.** El onboarding sí es una secuencia, así que se mantiene, pero como 5 segmentos finos con texto "Paso 2 de 5" para lector de pantalla y tooltip. El juego de palabras con "Paso" queda en el texto, no en adornos.
- **Lo que se mantuvo a propósito:** cobalto y verde, porque son los colores reales de las dos mascotas 3D; cambiarlos rompería la coherencia del personaje.

## 4. Pantallas: contenido y textos

Barra superior en todas: logo "PrimerPaso" (sin subtítulo), indicador de progreso al centro, link "Soy pyme" a la derecha (oculto en las pantallas 1 y 4 en móvil para no distraer). En noche la barra es transparente con texto `--c-en-noche`; en día, `--c-papel` con línea inferior.

Progreso, 5 pasos: **Conversa, Lo descubierto, Tu CV, Entrevista, Pasaporte**. Los pasos ya visitados son clicables; los futuros no (excepto que se haya generado el panel). `aria-current="step"` en el actual.

### 1. Conversa con Paso (`data-tema="noche"`)
- Estado inicial (bajo la mascota, sin subtítulos aún): **"Hola, soy Paso. Cuéntame qué has hecho, aunque creas que no cuenta."**
- Botón primario: **Hablar con Paso** (con ícono de micrófono). En llamada: **Colgar**.
- Input: placeholder **"Prefiero escribir"**; botón enviar con `aria-label="Enviar"`.
- Sugerencias (solo antes del primer mensaje, si existen): botones fantasma con ejemplos ("Ayudo en el negocio de mi familia", "Cuido a mis hermanos", "He hecho repartos").
- Estados: "Conectando…", "Te estoy escuchando", "Paso está pensando", "Paso está hablando".
- Contador discreto arriba a la derecha: **"4 habilidades"**. Destello ámbar cuando sube. No es link a un panel (ya no hay panel abajo); al tocarlo abre la pantalla 2 si ya está disponible.
- Link: **Ver toda la conversación** (abre la transcripción completa en un panel deslizable desde abajo; `Esc` cierra).
- Al haber al menos una experiencia (`#listo.ver`): botón **Listo, ver lo que descubrimos** (secundario claro sobre noche, ancho de la columna).
- Pie: **"Sin nombre, sin RUT, sin teléfono. No guardamos nada."** Si `ocultos > 0`: **"Ocultamos 2 datos personales antes de procesarlos."**

### 2. Lo que Paso descubrió
- Título: **Esto es lo que Paso descubrió**
- Bajada: **"{n} habilidades, sacadas de lo que contaste."** (singular si n = 1)
- Sección **Tus habilidades**: dos grupos, "Técnicas" y "Transversales" (texto normal en negrita, no etiquetas en mayúscula). Cada chip, al tocarlo, despliega debajo la evidencia como cita: borde izquierdo verde, texto en itálica de Atkinson.
- Sección **Hacia dónde apuntar**: cada área con nombre, % a la derecha y barra. Debajo, en `--t-xs`, la razón si existe.
- Sección **Tu CV en borrador**: experiencias con cargo y logros, educación, intereses.
- Barra fija: **Seguir conversando** (secundario, vuelve a la 1 sin perder nada) y **Armar mi CV** (primario).
- Vacío (si alguien llega sin panel): **"Todavía no hay nada que mostrar. Conversa un rato con Paso y vuelve aquí."** + botón **Conversar con Paso**.

### 3. Tu CV
- Título: **Tu CV, listo para enviar**
- Campo área: **¿A qué área postulas?** Lista de opciones con nombre y % (puede seguir siendo el `<select id="area">`; si se hace como radios, sincronizar su valor con `#area`).
- **Tus datos de contacto**: Nombre, Comuna, Teléfono, Correo (labels visibles, no solo placeholder). Nota: **"Solo van en tu PDF. La IA nunca los ve."**
- Primario: **Generar mi CV**. Cargando: **"Generando tu CV…"**. Después: **Volver a generar**.
- Hoja: estado vacío **"Tu CV aparecerá aquí."**
- Acciones bajo la hoja: **Editar texto** (despliega `#cuerpo`), **Descargar PDF**.
- Barra fija: **Volver a lo descubierto** / **Practicar entrevista**.

### 4. Practica tu entrevista (`data-tema="noche"`, variante entrevista)
- Estado inicial: **"Te haré preguntas como en una entrevista real, según tu CV. Tómate tu tiempo."**
- Primario: **Empezar entrevista**. En llamada: **Terminar**.
- Input: **"Prefiero escribir mi respuesta"**.
- Tras terminar (o tras 2+ respuestas): **Ver mi feedback**. El feedback aparece en papel debajo, título **Cómo te fue**.
- Barra/acciones: **Saltar al pasaporte** (link discreto, siempre visible) y, tras el feedback, **Crear mi pasaporte** (primario).

### 5. Tu Pasaporte de habilidades
- Título: **Tu Pasaporte de habilidades**
- Bajada: **"Compártelo con una pyme. Verán lo que sabes hacer, no tu nombre."**
- Primario (antes de crearlo): **Crear mi pasaporte**. Después: credencial noche con QR (fondo blanco, `--r-s`), link en mono con **Copiar** y **Ver mi pasaporte** (abre en pestaña nueva).
- Línea: **"Anónimo: sin nombre ni contacto."**
- Momento final: la mascota no se vuelve a montar; basta un título de cierre **"Diste tu primer paso."** en `--t-3xl` sobre la credencial.
- Acciones: **Volver a mi CV**, **Descargar PDF** (repite la acción del CV por si no lo hizo).

### Toasts (mismo verbo que el botón)
- "Copiaste el link." / "Tu CV está listo." / "Tu Pasaporte de habilidades está listo." / "PDF descargado."
- Errores, específicos y con salida: "No pudimos usar el micrófono. Revisa el permiso del navegador o escribe tu mensaje." / "No se pudo generar el CV. Revisa tu conexión y vuelve a intentar."

## 5. Componentes

**Escenario** (`.escenario`, `data-tema="noche"`): `min-height: 100dvh` menos la barra; fondo `--c-noche` (o `--c-noche-ent`); un halo radial detrás de la mascota que cambia de color según `data-estado` (escuchando: verde luz al 30%; hablando: cobalto luz al 35%; pensando: blanco al 12%). Sin textura guilloche. Columna central de 720px; en móvil los controles quedan pegados abajo con `padding-bottom: env(safe-area-inset-bottom)`.

**Mascota**: contenedor `#avatar-paso` / `#avatar-ent` centrado, 260px escritorio y 170px bajo 600px (lo calcula `crearMascota`). Nunca recortarla ni ponerle borde. El contenedor debe tener tamaño real al montar (no `display:none` en el padre al momento de `crearMascota`; si la pantalla está oculta, usar `visibility:hidden` o montar al entrar).

**Subtítulos** (`.chat` con `.burbuja.assistant`, `.burbuja.user`, `.burbuja.pendiente`, generados por JS): por defecto se muestran solo los **dos últimos turnos**; los anteriores se ocultan con CSS (`.burbuja:not(:nth-last-child(-n+2))` con opacidad 0 y altura 0) o se ven en "Ver toda la conversación". Bot: `--f-display` 500, `--t-subtitulo`, `--c-en-noche`, centrado, sin fondo de globo. Persona: `--f-texto`, `--t-subtitulo-usuario`, `--c-en-noche-2`, centrado, precedido de "Tú:" visualmente oculto para lectores. Pendiente: opacidad .6. `aria-live="polite"` en el contenedor. En la transcripción completa sí se usan globos (bot a la izquierda en `--c-noche-2`, persona a la derecha en cobalto).

**Chips de habilidad**: píldora `--r-pill`, `--t-s`, padding 6px 12px. Técnica: fondo `--c-cobalto-suave`, texto `--c-cobalto`. Transversal: `--c-verde-suave`, `--c-verde`. Fuerza como 1–3 puntos pequeños al final, no estrellas. Nuevo: animación `--e-rebote` + anillo ámbar 1s. Son `<button aria-expanded>` cuando tienen evidencia.

**Evidencia**: bloque bajo el chip, borde izquierdo 2px `--c-verde`, texto itálica, `--c-tinta-2`, entre comillas curvas “ ”.

**Barras de calce**: alto 8px, `--r-pill`, fondo `--c-linea`. Relleno según nivel: `--c-calce-alto` (70%+), `--c-calce-medio` (40–69%), `--c-calce-bajo`. `role="progressbar"` con `aria-valuenow`. Cifra a la derecha en Bricolage 600, tabular.

**Botones** (Bricolage 600, `--t-m`, `--r-m`, alto mínimo 48px):
- Primario: `--c-cobalto`, texto blanco; hover `--c-cobalto-hover`.
- Secundario: fondo transparente, borde `--c-linea-2`, texto `--c-tinta`.
- Sobre noche: primario blanco con texto `--c-noche`; secundario con borde `--c-en-noche-linea`.
- Micrófono: el primario del escenario, píldora, 56px de alto, ícono + texto. En llamada cambia a "Colgar" con fondo blanco.
- Verde (`--c-verde`) solo para "Crear mi pasaporte".
- Sin "→" en el texto. Íconos solo donde aclaran (micrófono, enviar, descargar, copiar, abrir afuera).
- Deshabilitado: opacidad .5, `cursor: not-allowed`. Cargando: spinner de 14px antes del texto.

**Inputs**: alto 48px, `--r-m`, borde `--c-linea-2`, fondo `--c-superficie`; foco: borde `--c-cobalto` + `--sh-foco`. Labels visibles en `--t-s` 700. Sobre noche: fondo `--c-noche-2`, borde `--c-en-noche-linea`, texto `--c-en-noche`, placeholder `--c-en-noche-2`. Error: borde `--c-error` y mensaje debajo.

**Indicador de progreso**: 5 segmentos de 28px x 4px, `--r-pill`, separados 6px. Hecho: cobalto (o `--c-cobalto-luz` sobre noche). Actual: cobalto con ancho 44px. Futuro: `--c-linea` (o `--c-en-noche-linea`). Cada segmento es un `<button>` con `aria-label="Paso 2 de 5: Lo descubierto"`. En escritorio, a la derecha de los segmentos, el nombre del paso actual en `--t-s`.

**Barra de acciones fija** (pantallas claras): pegada abajo, fondo `--c-papel` al 92% con blur, línea superior `--c-linea`, `--sh-flotante` solo al hacer scroll. Secundario a la izquierda, primario a la derecha.

**Toasts**: abajo al centro (sobre la barra fija si existe), fondo `--c-tinta`, texto blanco, `--r-m`, `--sh-flotante`, punto de 8px verde (ok) o `#FFB4A8` (error). `role="status"`. 4 segundos.

## 6. Accesibilidad mínima

- Contrastes en `tokens.css` comentados; todo texto ≥ 4.5:1. `--c-tinta-3` solo sobre blanco.
- `:focus-visible` cobalto 3px; sobre noche, ámbar (lo hace `[data-tema="noche"]`).
- Objetivos táctiles ≥ 44px. Botones principales al alcance del pulgar en móvil.
- `prefers-reduced-motion`: sin telón, sin escalonado, barras sin animación (base en tokens).
- Al cambiar de pantalla: mover foco al `h1` de la nueva pantalla (`tabindex="-1"`) y actualizar `document.title`.
- Subtítulos con `aria-live="polite"`; el estado de la mascota con `role="status"`.
- Todo funciona sin micrófono (texto como respaldo siempre visible).

## 7. Restricciones para implementar

- Enlazar `tokens.css` antes de la hoja propia; quitar el `<link>` a IBM Plex.
- **No cambiar IDs que usa el JS:** `#avatar-paso #estado-paso #btn-llamar #btn-colgar #chat-paso #txt-paso #env-paso #contador-hab #listo #hab-1 #areas-1 #borrador #privacidad #area #nombre #comuna #telefono #correo #btn-cv #feedback-cv #previa #btn-pdf #cuerpo #avatar-ent #estado-ent #btn-entrevista #btn-colgar-ent #chat-ent #txt-ent #env-ent #btn-feedback #feedback-ent #btn-pasaporte #pasaporte-res #pasaporte-qr #pasaporte-link #btn-copiar #pasaporte-abrir`. `pintarPanel` escribe `#hab-2`/`#areas-2`: si ya no existen, proteger con `if`.
- Navegación con `data-ir` y la función `ir(n)`: ampliar a 5 pantallas (`s1`…`s5`). `ir()` ya cuelga las llamadas al salir; mantenerlo.
- Clases generadas por JS (`.burbuja.*`, `.chip.Tecnica/.Transversal`, `.barra > div.alto/.medio/.bajo`, `.listo.ver`, `.pasaporte-res.ver`, `.cargando`, `.toast.ok`) deben seguir teniendo estilo.
- Impresión del CV (PDF) no cambia.
- `pyme.html` y `pasaporte.html`: solo cambian tokens (papel, tinta, tipografía, radios); la credencial usa `--c-noche` en la cabecera.
