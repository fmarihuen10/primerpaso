"""Caso de demostración: datos fijos para recorrer el flujo completo sin micrófono ni llamadas a la IA.

Todo es ficticio. Se usa desde el botón "Demo" de la interfaz (POST /api/demo).
"""
from core import cv

AREA = "Retail y ventas"
AVISO_DEMO = 0  # "Vendedor/a part-time" en una tienda de ropa (ficticia)

# La demo no usa la validación con IA: solo se muestran las competencias que el caso realmente demuestra.
COMPETENCIAS = {
    "Manejo de caja y dinero", "Atención al cliente", "Ventas", "Control de inventario y stock",
    "Planillas de cálculo (Excel / Google Sheets)", "Marketing en redes sociales", "Creación de contenido digital",
    "Responsabilidad y compromiso", "Honestidad y confiabilidad", "Gestión del tiempo", "Enseñar y explicar",
}

TRANSCRIPCION = [
    {"role": "assistant", "content": "¡Hola! Soy Paso. Vamos a descubrir todo lo que ya sabes hacer. ¿Cómo es un día normal para ti?"},
    {"role": "user", "content": "Todos los días me levanto a las 8 y voy a la panadería de mi tío. Jamás he faltado en 5 años."},
    {"role": "assistant", "content": "¡Cinco años sin faltar, eso es responsabilidad pura! ¿Qué haces en la panadería?"},
    {"role": "user", "content": "Atiendo la caja y a los clientes, y en la mañana hay fila, pasan como 80 personas. Mi tío me deja las llaves para abrir el local."},
    {"role": "assistant", "content": "Manejar caja y abrir el local es mucha confianza. ¿Usas alguna app o sistema para cobrar?"},
    {"role": "user", "content": "Sí, cobro con la máquina de tarjetas y anoto el stock del pan en una planilla de Excel."},
    {"role": "assistant", "content": "¡Bacán! ¿Y fuera de la panadería, qué otra cosa haces?"},
    {"role": "user", "content": "Vendo stickers que diseño en Canva por Instagram, ya vendí más de 200. También le enseñé a mi hermana a usar Canva."},
    {"role": "assistant", "content": "Eso es emprendimiento y redes sociales. ¿Qué estudias o estudiaste?"},
    {"role": "user", "content": "Terminé cuarto medio en un liceo técnico, especialidad Administración, el 2024."},
    {"role": "assistant", "content": "¿Y en qué te gustaría trabajar?"},
    {"role": "user", "content": "Me gustaría trabajar en ventas o atención al cliente, en una tienda."},
    {"role": "assistant", "content": "¡Felicitaciones! Ya tengo lo necesario: tu CV está listo para revisar en «Tu CV»."},
]

PERFIL = {
    "experiencias": [
        {
            "situacion": "atiende la caja en la panadería de su tío",
            "cargo_cv": "Cajera y atención de clientes",
            "periodo": "2021 – actualidad",
            "logros": [
                "Atendí a unas 80 personas por mañana en caja",
                "Abrí el local de forma autónoma con llaves a cargo",
                "Registré el stock diario de pan en una planilla de Excel",
            ],
            "evidencias": [
                "atiendo la caja y a los clientes",
                "en la mañana pasan como 80 personas",
                "mi tío me deja las llaves para abrir el local",
                "cobro con la máquina de tarjetas",
                "anoto el stock del pan en una planilla de Excel",
            ],
            "habilidades": ["atención al cliente", "manejo de caja", "control de stock (Excel)"],
        },
        {
            "situacion": "vende stickers que diseña en Canva por Instagram",
            "cargo_cv": "Emprendedora en diseño y venta de stickers",
            "periodo": "2023 – actualidad",
            "logros": ["Vendí más de 200 stickers por Instagram", "Diseñé los productos en Canva"],
            "evidencias": ["vendo stickers que diseño en Canva por Instagram", "ya vendí más de 200"],
            "habilidades": ["ventas por redes sociales (Instagram)", "diseño gráfico básico (Canva)"],
        },
    ],
    "rasgos": [
        {"habilidad": "puntualidad", "evidencia": "todos los días me levanto a las 8"},
        {"habilidad": "responsabilidad y constancia", "evidencia": "jamás he faltado en 5 años"},
        {"habilidad": "honestidad y confiabilidad", "evidencia": "me deja las llaves para abrir"},
        {"habilidad": "enseñar", "evidencia": "le enseñé a mi hermana a usar Canva"},
    ],
    "educacion": [{"titulo": "Técnico de nivel medio en Administración", "institucion": "Liceo técnico", "estado": "completo"}],
    "intereses": ["ventas", "atención al cliente", "tiendas"],
}

CV = {
    "resumen": "Joven con cinco años de experiencia en atención de clientes y manejo de caja, puntual y de confianza, con ventas propias por redes sociales.",
    "experiencia": [
        {"cargo": "Cajera y atención de clientes", "contexto": "Negocio familiar (panadería)", "lugar": "", "periodo": "2021 – actualidad",
         "vinetas": ["Atendí a unas 80 personas por mañana en caja",
                     "Cobré con efectivo y máquina de tarjetas",
                     "Abrí el local de forma autónoma con llaves a cargo",
                     "Registré el stock diario en una planilla de Excel"]},
        {"cargo": "Emprendedora en diseño y venta de stickers", "contexto": "Trabajo independiente", "lugar": "", "periodo": "2023 – actualidad",
         "vinetas": ["Vendí más de 200 productos por Instagram", "Diseñé los productos en Canva"]},
    ],
    "educacion": [{"titulo": "Técnico de nivel medio en Administración", "institucion": "Liceo técnico", "lugar": "", "estado": "Egresada, 2024"}],
    "habilidades_tecnicas": ["Manejo de caja", "Excel básico", "Canva", "Ventas por Instagram"],
    "habilidades_transversales": ["Atención al cliente", "Responsabilidad", "Puntualidad", "Confiabilidad"],
    "feedback": [],
}

ENTREVISTA = [
    {"role": "assistant", "content": "Hola, soy Tomás. Cuéntame brevemente sobre ti y por qué te interesa ser vendedora part-time en nuestra tienda."},
    {"role": "user", "content": "Llevo cinco años atendiendo la caja en la panadería de mi tío y me gusta tratar con gente. Quiero aprender a vender en una tienda."},
    {"role": "assistant", "content": "Entiendo. Cuéntame de una vez que tuviste que atender una fila larga."},
    {"role": "user", "content": "En las mañanas pasan como 80 personas. Me organizo con el vuelto listo y saludo a cada cliente para que la fila avance rápido."},
    {"role": "assistant", "content": "¿Qué harías si un cliente quiere devolver una prenda sin boleta?"},
    {"role": "user", "content": "Le explicaría con calma la política de la tienda y buscaría con mi jefe si hay otra forma de ayudarlo."},
    {"role": "assistant", "content": "Gracias por tus respuestas. Puedes presionar «Ver mi feedback»."},
]

FEEDBACK = {
    "puntaje": 4,
    "resumen": "Respondiste con ejemplos reales y concretos de tu experiencia en caja. Te falta conectar más tus logros con las metas de venta del cargo.",
    "fortalezas": ["Usaste una cifra real (80 personas por mañana)", "Mostraste calma frente a un cliente difícil", "Explicaste tu motivación con claridad"],
    "mejoras": ["Menciona tus 200 ventas por Instagram cuando hablen de metas", "Cierra cada respuesta con el resultado que lograste"],
    "preguntas": [
        {"pregunta": "Cuéntame de una vez que tuviste que atender una fila larga.",
         "comentario": "Buen ejemplo con cifra; faltó el resultado.",
         "respuesta_sugerida": "En la panadería pasan unas 80 personas cada mañana. Preparo el vuelto antes y saludo a cada cliente, así la fila avanza rápido y nadie se va sin comprar."},
    ],
}


def cv_markdown() -> str:
    return cv.cuerpo_markdown(CV)
