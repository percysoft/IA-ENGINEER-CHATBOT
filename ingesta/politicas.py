"""Políticas de ElectroHogar: UNA sola fuente para los PDFs (RAG) y el banco de FAQs.

Las cifras viven en `POLITICA`. Los documentos y las respuestas de las FAQs se escriben con
esas cifras, así que no pueden contradecirse. Para cambiar un plazo o un precio se edita
aquí y se regenera todo:

    python -m ingesta.politicas        # escribe pdfs/*.pdf y data/faq.json

ElectroHogar es una tienda de DEMOSTRACIÓN de un proyecto académico: las políticas son
propias del proyecto y se apoyan en el marco europeo de consumo (garantía legal de 2 años
y desistimiento de 14 días; fuente: portal Your Europe, ver fuentes_publicas/).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_PDFS = RAIZ / "pdfs"
RUTA_FAQ = RAIZ / "data" / "faq.json"

POLITICA: dict[str, Any] = {
    "envio_gratis_desde": 300,
    "costo_envio": 15,
    "entrega_pequenos": "2 a 5 días hábiles",
    "entrega_grandes": "3 a 7 días hábiles",
    "desistimiento_dias": 14,
    "reembolso_dias": 14,
    "garantia_legal_anios": 2,
    "horario": "lunes a sábado, de 9:00 a 18:00",
    "email": "contacto@electrohogar.example",
    "moneda": "dólares estadounidenses (USD)",
}
P = POLITICA
AVISO_DEMO = ("ElectroHogar es una tienda de demostración creada para un proyecto académico: "
              "no se realizan cobros ni envíos reales.")

# ---------------------------------------------------------------------------
# Documentos (se convierten en PDF para el RAG)
# ---------------------------------------------------------------------------
DOCUMENTOS: list[dict[str, Any]] = [
    {
        "archivo": "Politica_Envios_y_Entregas.pdf",
        "titulo": "Política de envíos y entregas",
        "secciones": [
            ("Cobertura y costo", [
                "ElectroHogar entrega a domicilio dentro de su zona de cobertura. Al confirmar el "
                "pedido se valida la dirección de entrega.",
                f"El envío es gratuito en compras desde ${P['envio_gratis_desde']}. En compras "
                f"menores, el costo del envío es de ${P['costo_envio']}.",
            ]),
            ("Plazos de entrega", [
                f"Productos pequeños (teléfonos, tabletas y bombillas): {P['entrega_pequenos']}.",
                f"Grandes electrodomésticos (lavadoras, lavasecadoras, lavavajillas, frigoríficos, "
                f"aires acondicionados, calentadores de agua y televisores): {P['entrega_grandes']}.",
                "Los plazos empiezan a contar cuando el pedido está pagado o confirmado contra entrega.",
            ]),
            ("Qué incluye la entrega", [
                "La entrega es hasta la puerta del domicilio. El transportista no instala ni conecta el "
                "aparato. Revisa el embalaje al recibirlo y anota cualquier daño visible en el "
                "albarán.",
                "Si un pedido se pierde durante el transporte, ElectroHogar responde: lo sustituye o "
                "reembolsa el importe, porque el vendedor es responsable del producto hasta que llega "
                "a tu puerta.",
            ]),
            ("Seguimiento", [
                "Puedes consultar el estado de tu pedido en el chat indicando su número "
                "(formato PED-XXXXXXXX).",
            ]),
        ],
    },
    {
        "archivo": "Politica_Pagos_y_Facturacion.pdf",
        "titulo": "Política de pagos y facturación",
        "secciones": [
            ("Medios de pago", [
                "Aceptamos tarjeta de crédito o débito, efectivo contra entrega y transferencia "
                "bancaria.",
                f"Todos los precios están expresados en {P['moneda']}. No ofrecemos financiamiento "
                "en cuotas.",
            ]),
            ("Seguridad de los datos de pago", [
                "Los datos de tarjeta nunca se guardan. Si escribes un número de tarjeta o un código "
                "de seguridad en el chat, el sistema lo enmascara antes de procesar el mensaje. "
                "No compartas claves ni contraseñas con el asistente.",
            ]),
            ("Un pedido no se cobra dos veces", [
                "Cada pedido reservado se cobra una sola vez. Un pedido cancelado no se puede cobrar.",
            ]),
            ("Comprobante", [
                "Con cada compra se emite un comprobante digital enviado por correo electrónico. "
                f"Para una factura con datos fiscales, escribe a {P['email']}.",
            ]),
            ("Aviso", [AVISO_DEMO]),
        ],
    },
    {
        "archivo": "Politica_Devoluciones_y_Desistimiento.pdf",
        "titulo": "Política de devoluciones y desistimiento",
        "secciones": [
            ("Derecho de desistimiento", [
                f"Puedes desistir de tu compra online en un plazo de {P['desistimiento_dias']} días "
                "naturales desde que recibes el producto, sin necesidad de dar explicaciones.",
                f"Para ejercerlo, avísanos por escrito a {P['email']} dentro de ese plazo indicando "
                "el número de pedido.",
            ]),
            ("Condiciones de la devolución", [
                "El producto debe devolverse completo, con sus accesorios, manuales y en su "
                "embalaje original.",
                "Puedes probarlo para comprobar cómo funciona, pero si lo usaste más de lo necesario "
                "para eso, ElectroHogar puede descontar la pérdida de valor del producto.",
                "El costo del envío de la devolución lo asume el cliente, salvo que el producto sea "
                "defectuoso o no sea el que pediste.",
            ]),
            ("Reembolso", [
                f"El reembolso se hace en un máximo de {P['reembolso_dias']} días desde que "
                "recibimos el producto devuelto, por el mismo medio de pago que usaste.",
            ]),
            ("Producto defectuoso o distinto al pedido", [
                "Si el producto llega con un defecto o no coincide con lo que pediste, no es un "
                "desistimiento: se trata como un caso de garantía. Consulta la política de garantía.",
            ]),
        ],
    },
    {
        "archivo": "Politica_Garantia_y_Servicio_Tecnico.pdf",
        "titulo": "Política de garantía y servicio técnico",
        "secciones": [
            ("Garantía legal", [
                f"Todos los productos tienen una garantía legal de {P['garantia_legal_anios']} años. "
                "El plazo empieza a contar desde el día en que recibes el producto, tanto si lo "
                "compraste en tienda como si te lo entregaron a domicilio. Conserva siempre el "
                "comprobante de compra y el albarán de entrega.",
                "La garantía legal es un contrato con el vendedor (ElectroHogar), no con el "
                "fabricante. Si el producto presenta una falta de conformidad, nos corresponde "
                "repararlo o sustituirlo sin costo para ti.",
                "Si la reparación o la sustitución no son posibles, puedes pedir una rebaja del "
                "precio o la devolución del dinero. Si un producto sustituido o reparado vuelve a "
                "fallar, también tienes derecho a una nueva solución.",
            ]),
            ("Software y actualizaciones", [
                "Si el producto incluye software (televisores, teléfonos, tabletas), el software está "
                "incluido en la garantía. Las actualizaciones necesarias para que siga siendo "
                "utilizable y seguro también deben estar disponibles. Si el problema viene de un "
                "software que instalaste tú después de la compra, la responsabilidad es de quien "
                "te vendió ese software.",
            ]),
            ("Garantía comercial del fabricante", [
                "Algunos fabricantes ofrecen una garantía adicional. Esa garantía comercial se suma a "
                "la legal y no la sustituye. Las fichas técnicas oficiales (EPREL) indican, cuando "
                "el fabricante la declara, la duración mínima de su garantía.",
            ]),
            ("Cómo gestionar un caso de garantía", [
                f"Escribe a {P['email']} con tu número de pedido, una descripción del fallo y, si "
                "puedes, fotos o un video. Atendemos de "
                f"{P['horario']}. Te indicaremos si corresponde reparación, sustitución o reembolso.",
            ]),
            ("Instalación y servicio técnico", [
                "La instalación de aires acondicionados y calentadores de agua debe hacerla un "
                "técnico habilitado. ElectroHogar puede coordinarla y te informa el costo antes de "
                "que confirmes. La conexión de lavadoras y lavavajillas a las tomas de agua y "
                "desagüe también debe ser correcta para que la garantía cubra el aparato.",
                "Un defecto causado por una instalación incorrecta o un mal uso no es un defecto "
                "de conformidad del producto.",
            ]),
            ("Repuestos y reparabilidad", [
                "Las fichas EPREL de televisores, teléfonos y tabletas informan cuántos años están "
                "garantizadas las actualizaciones de software y la disponibilidad de repuestos. "
                "Consúltalas en la ficha de cada producto antes de comprar.",
            ]),
        ],
    },
    {
        "archivo": "Guia_Etiqueta_Energetica.pdf",
        "titulo": "Guía para leer la etiqueta energética y la ficha técnica",
        "secciones": [
            ("Qué es la etiqueta energética", [
                "La etiqueta energética europea permite comparar la eficiencia de aparatos distintos "
                "con el mismo criterio. Cada modelo tiene además una ficha de información del "
                "producto, registrada en la base de datos oficial EPREL, que contiene los valores "
                "medidos. ElectroBot usa esas fichas para responder.",
            ]),
            ("La clase de eficiencia energética", [
                "En lavadoras, lavasecadoras, lavavajillas, frigoríficos, televisores y bombillas, la "
                "escala va de A (la más eficiente) a G (la menos eficiente). Los televisores y "
                "monitores tienen dos clases: una para el modo normal (SDR) y otra para alto rango "
                "dinámico (HDR).",
                "Los aires acondicionados siguen usando una escala distinta, que va de A+++ (la más "
                "eficiente) a D. Los calentadores de agua también tienen su propia escala: fíjate "
                "en la clase que declara la ficha de cada modelo.",
                "Teléfonos y tabletas llevan una clase de eficiencia energética que tiene en cuenta "
                "la autonomía de la batería, y además una clase de reparabilidad y una de "
                "resistencia a las caídas.",
                "Importante: la clase compara eficiencia teniendo en cuenta el tamaño. Un frigorífico "
                "pequeño puede gastar menos kWh al año que uno grande y aun así tener una clase "
                "peor. Para elegir, compara la clase y el consumo juntos.",
            ]),
            ("Consumo: kWh por ciclo y kWh al año", [
                "Lavadoras, lavasecadoras y lavavajillas declaran su consumo por ciclo, medido con "
                "el programa eco. El consumo real depende de cómo lo uses. La etiqueta suele "
                "expresarlo por 100 ciclos.",
                "Los frigoríficos declaran el consumo anual en kWh al año. Los televisores declaran "
                "la potencia en modo encendido en vatios (W).",
                "Los calentadores de agua que funcionan con gas declaran su consumo de combustible en "
                "gigajulios (GJ) además de su consumo eléctrico. Un GJ equivale a unos 278 kWh, por "
                "lo que hay que sumarlos para comparar con un calentador eléctrico.",
            ]),
            ("Agua, ruido y centrifugado", [
                "El consumo de agua se indica en litros por ciclo. El ruido se declara en decibelios "
                "(dB): a menos dB, más silencioso. La clase de ruido va de A (la más silenciosa) a D.",
                "En las lavadoras, la clase de eficiencia de centrifugado (A a G) indica cuánta "
                "humedad queda en la ropa: cuanto mejor es la clase, más seca sale y menos "
                "energía hace falta para secarla.",
            ]),
            ("Aires acondicionados: SEER, SCOP y refrigerante", [
                "El SEER mide la eficiencia en refrigeración y el SCOP la eficiencia en calefacción: "
                "cuanto más alto, mejor. La ficha indica también el consumo anual estimado en "
                "kWh y la potencia de diseño en kW.",
                "El refrigerante se declara con su GWP, que mide cuánto contribuye al calentamiento "
                "global si se fuga: cuanto más bajo, menor impacto. Nunca intentes manipular el "
                "circuito del refrigerante; consulta siempre a un profesional.",
            ]),
            ("Teléfonos y tabletas: batería, protección y reparabilidad", [
                "La autonomía se declara en horas por ciclo de carga, y los ciclos de batería indican "
                "cuántas cargas completas aguanta antes de perder capacidad. El índice IP indica la "
                "protección contra polvo y agua: por ejemplo, IP68 protege frente a inmersión.",
                "El índice de reparabilidad es mayor cuanto más fácil es reparar el aparato. La ficha "
                "también declara cuántos años de actualizaciones del sistema operativo están "
                "garantizados.",
            ]),
            ("Bombillas", [
                "Se comparan por los lúmenes (cuánta luz dan), la potencia en vatios, el consumo en "
                "kWh por 1000 horas y la temperatura de color en kelvin: cerca de 2700 K es una luz "
                "cálida y por encima de 4000 K es una luz fría.",
            ]),
        ],
    },
    {
        "archivo": "Guia_Compra_Electrodomesticos.pdf",
        "titulo": "Guía rápida para elegir un electrodoméstico",
        "secciones": [
            ("Antes de comprar", [
                "Mide el espacio donde irá el aparato, incluida la puerta abierta y las conexiones. "
                "Las fichas indican alto, ancho y fondo. Algunos aparatos son de libre instalación "
                "y otros encastrables; un encastrable está pensado para ir dentro de un mueble.",
                "Decide qué es más importante: precio de compra, gasto en electricidad y agua, "
                "ruido o capacidad. El consumo a lo largo de los años puede pesar más que la "
                "diferencia de precio.",
            ]),
            ("Lavadoras y lavasecadoras", [
                "Como referencia orientativa, una lavadora de 7 u 8 kg sirve para una o dos "
                "personas y una de 9 o 10 kg para familias más grandes. Fíjate en el consumo por "
                "ciclo, el agua por ciclo y la velocidad de centrifugado.",
                "Una lavasecadora seca menos ropa de la que lava: la ficha indica ambas capacidades "
                "por separado, y un ciclo de lavado y secado consume bastante más que uno solo "
                "de lavado.",
            ]),
            ("Lavavajillas", [
                "La capacidad se mide en cubiertos. Compara el consumo por ciclo, el agua por ciclo y "
                "los decibelios si la cocina está abierta al salón.",
            ]),
            ("Frigoríficos", [
                "Compara el volumen en litros y el consumo anual a la vez. Los modelos pequeños "
                "gastan menos en términos absolutos, pero conviene mirar la clase energética para "
                "juzgar su eficiencia.",
            ]),
            ("Aires acondicionados", [
                "La potencia necesaria depende de la superficie, el aislamiento y la orientación del "
                "espacio. Un equipo demasiado pequeño no enfría y uno demasiado grande rinde mal; "
                "consulta a un técnico. Mira el SEER, el SCOP y los decibelios de la unidad "
                "interior.",
            ]),
            ("Televisores", [
                "Comprueba el tamaño de la pantalla, la resolución y la frecuencia de refresco. La "
                "potencia en modo encendido te da una idea del consumo.",
            ]),
            ("Cómo puede ayudarte ElectroBot", [
                "Puedes pedirle que busque por categoría, marca, precio máximo o clase energética, "
                "que muestre la ficha técnica de un modelo, que compare dos a cuatro modelos de la "
                "misma categoría o que recomiende el que menos consume, el más silencioso o el más "
                "barato. Para decidir entre aparatos de distinto tamaño, compara siempre la clase "
                "energética además del consumo.",
            ]),
        ],
    },
]

# ---------------------------------------------------------------------------
# FAQs (respuestas fijas, sin LLM)
# ---------------------------------------------------------------------------
def _faqs() -> list[dict[str, Any]]:
    return [
        {"id": "FAQ-001", "categoria": "pagos", "critico": True,
         "pregunta": "¿Cuáles son los métodos de pago disponibles?",
         "variaciones": [
             "¿cómo puedo pagar?", "¿qué formas de pago aceptan?", "métodos de pago",
             "¿aceptan tarjeta?", "¿puedo pagar en efectivo?", "¿se puede pagar con transferencia?",
             "formas de pago disponibles", "¿se paga contra entrega?", "¿puedo pagar con tarjeta de débito?",
             "¿tienen financiamiento o cuotas?", "¿se puede pagar a plazos?"],
         "respuesta": "Aceptamos tarjeta de crédito o débito, efectivo contra entrega y transferencia "
                      f"bancaria. Los precios están en {P['moneda']}. No ofrecemos financiamiento en "
                      "cuotas. Los datos de tu tarjeta nunca se guardan: si los escribes en el chat, "
                      "se enmascaran."},
        {"id": "FAQ-002", "categoria": "envios", "critico": True,
         "pregunta": "¿Hacen envíos a domicilio y cuánto cuesta?",
         "variaciones": [
             "¿entregan a domicilio?", "¿tienen delivery?", "envío a casa", "¿cómo es la entrega?",
             "¿cuánto cuesta el envío?", "¿en cuánto tiempo llega mi pedido?", "¿el envío es gratis?",
             "política de envíos", "¿cuánto demora la entrega?", "¿cuántos días tarda en llegar?",
             "¿hay costo de envío?", "plazo de entrega"],
         "respuesta": f"Sí, entregamos a domicilio. El envío es gratis en compras desde "
                      f"${P['envio_gratis_desde']}; por debajo cuesta ${P['costo_envio']}. El plazo es de "
                      f"{P['entrega_pequenos']} para productos pequeños (teléfonos, tabletas, bombillas) y "
                      f"de {P['entrega_grandes']} para grandes electrodomésticos. La entrega llega hasta "
                      "la puerta: no incluye la instalación."},
        {"id": "FAQ-003", "categoria": "garantia", "critico": True,
         "pregunta": "¿Cuánto dura la garantía de los productos?",
         "variaciones": [
             "¿qué garantía tienen?", "¿los productos tienen garantía?", "años de garantía",
             "¿cuánto dura la garantía?", "¿qué cubre la garantía?", "si se daña, ¿tiene garantía?",
             "garantía legal", "¿quién responde si falla un producto?", "política de garantía",
             "¿cuál es la garantía de un electrodoméstico?"],
         "respuesta": f"Todos los productos tienen una garantía legal de {P['garantia_legal_anios']} años "
                      "desde el día en que los recibes. Si fallan por un defecto, los reparamos o "
                      "sustituimos sin costo; si no es posible, te damos una rebaja o el reembolso. "
                      "El software incluido también está cubierto. La garantía comercial del fabricante, "
                      "si existe, se suma a la legal y no la sustituye. Guarda tu comprobante de compra."},
        {"id": "FAQ-004", "categoria": "devoluciones", "critico": True,
         "pregunta": "¿Puedo devolver un producto o desistir de mi compra?",
         "variaciones": [
             "¿aceptan devoluciones?", "quiero devolver un producto", "política de devoluciones",
             "¿cuántos días tengo para devolver?", "me arrepentí de la compra",
             "¿puedo cancelar mi compra después de recibirla?", "derecho de desistimiento",
             "¿cómo devuelvo mi pedido?", "no me gustó el producto, ¿puedo devolverlo?",
             "¿hay devolución si ya lo abrí?"],
         "respuesta": f"Tienes {P['desistimiento_dias']} días naturales desde que recibes el producto "
                      f"para desistir de la compra, sin dar explicaciones. Avísanos antes a "
                      f"{P['email']} con tu número de pedido. Debe devolverse completo y en su "
                      "embalaje original. El envío de la devolución corre por tu cuenta, salvo que el "
                      "producto sea defectuoso o no sea el que pediste."},
        {"id": "FAQ-005", "categoria": "reembolsos", "critico": True,
         "pregunta": "¿Cuánto tarda el reembolso?",
         "variaciones": [
             "¿cuándo me devuelven el dinero?", "plazo del reembolso", "¿en cuántos días reembolsan?",
             "quiero que me devuelvan mi dinero", "¿cómo me devuelven el pago?",
             "¿cuánto demora la devolución del dinero?", "reembolso de mi compra",
             "¿me reembolsan en la misma tarjeta?"],
         "respuesta": f"Reembolsamos en un máximo de {P['reembolso_dias']} días desde que recibimos el "
                      "producto devuelto, por el mismo medio de pago que usaste. Si lo usaste más de lo "
                      "necesario para probarlo, podemos descontar la pérdida de valor."},
        {"id": "FAQ-006", "categoria": "tienda", "critico": False,
         "pregunta": "¿Cuál es el horario de atención y cómo los contacto?",
         "variaciones": [
             "¿a qué hora atienden?", "horario de atención", "¿cómo me comunico con ustedes?",
             "correo de contacto", "¿tienen atención al cliente?", "¿cuál es su email?",
             "¿qué días atienden?", "quiero hablar con un asesor", "datos de contacto"],
         "respuesta": f"Atendemos de {P['horario']}. Escríbenos a {P['email']}. Por este chat puedo "
                      "ayudarte con productos, pedidos y dudas frecuentes en cualquier momento."},
        {"id": "FAQ-007", "categoria": "instalacion", "critico": True,
         "pregunta": "¿Incluyen la instalación del aparato?",
         "variaciones": [
             "¿instalan los aires acondicionados?", "¿la entrega incluye instalación?",
             "¿quién instala mi lavadora?", "¿hacen instalación a domicilio?",
             "¿ofrecen servicio de instalación?", "¿instalan el calentador de agua?",
             "necesito que me instalen el aparato", "¿cuánto cuesta la instalación?"],
         "respuesta": "La entrega llega hasta la puerta y no incluye instalación. La instalación de aires "
                      "acondicionados y calentadores de agua debe hacerla un técnico habilitado: "
                      "podemos coordinarla y te informamos el costo antes de que confirmes. Las "
                      "lavadoras y lavavajillas requieren conexión correcta a agua y desagüe."},
        {"id": "FAQ-008", "categoria": "servicio_tecnico", "critico": True,
         "pregunta": "Mi producto falla, ¿qué hago? ¿Tienen servicio técnico?",
         "variaciones": [
             "mi lavadora no funciona", "mi producto llegó dañado", "¿dónde lo reparan?",
             "¿tienen servicio técnico?", "necesito reparar mi electrodoméstico", "el aparato dejó de funcionar",
             "¿cómo hago un reclamo de garantía?", "llegó roto", "¿hay repuestos?",
             "tengo un problema con mi compra"],
         "respuesta": f"Escríbenos a {P['email']} con tu número de pedido, una descripción del fallo y, si "
                      "puedes, fotos o un video. Dentro de la garantía legal reparamos o sustituimos "
                      "sin costo. Si llegó dañado, anótalo al recibirlo. La disponibilidad de repuestos "
                      "y de actualizaciones de software está en la ficha técnica de cada modelo."},
        {"id": "FAQ-009", "categoria": "etiqueta_energetica", "critico": False,
         "pregunta": "¿Qué significa la clase de eficiencia energética?",
         "variaciones": [
             "¿qué significa la clase A en un electrodoméstico?", "cómo leer la etiqueta energética",
             "¿qué es la etiqueta energética?", "explícame las clases energéticas",
             "¿qué diferencia hay entre clase A y clase D?", "¿qué es la eficiencia energética?",
             "¿la clase A es la mejor?", "¿cómo se lee la ficha técnica?"],
         "respuesta": "La clase energética va de A (la más eficiente) a G (la menos eficiente) en "
                      "lavadoras, lavavajillas, frigoríficos, televisores y bombillas. Los aires "
                      "acondicionados usan una escala de A+++ a D. Ojo: la clase tiene en cuenta el "
                      "tamaño, así que un aparato pequeño puede gastar menos kWh con una clase peor. "
                      "Pídeme que compare modelos y te muestro consumo, ruido y clase juntos."},
        {"id": "FAQ-010", "categoria": "pedidos", "critico": True,
         "pregunta": "¿Cómo veo el estado de mi pedido o lo cancelo?",
         "variaciones": [
             "¿cómo sigo mi pedido?", "¿dónde está mi pedido?", "quiero saber el estado de mi pedido",
             "¿cómo cancelo mi pedido?", "seguimiento de pedido", "¿puedo cancelar una compra?",
             "consultar mi pedido", "¿cómo hago seguimiento de mi compra?"],
         "respuesta": "Dime el número de tu pedido (formato PED-XXXXXXXX) y te muestro su estado. "
                      "También puedo cancelarlo mientras siga reservado; si ya fue pagado, escríbenos "
                      f"a {P['email']}."},
        {"id": "FAQ-011", "categoria": "facturacion", "critico": True,
         "pregunta": "¿Emiten factura o comprobante de compra?",
         "variaciones": [
             "¿me dan factura?", "necesito factura", "¿emiten comprobante?", "comprobante de pago",
             "¿cómo pido mi factura?", "factura con mis datos fiscales", "boleta de compra",
             "¿envían la factura por correo?"],
         "respuesta": "Con cada compra emitimos un comprobante digital que enviamos por correo. Si "
                      f"necesitas factura con datos fiscales, escribe a {P['email']} con tu número de "
                      "pedido."},
        {"id": "FAQ-012", "categoria": "tienda", "critico": False,
         "pregunta": "¿Los datos y precios de los productos son reales?",
         "variaciones": [
             "¿de dónde sacan las especificaciones?", "¿las fichas técnicas son oficiales?",
             "¿esta tienda es real?", "¿puedo comprar de verdad aquí?", "¿los precios son reales?",
             "¿de dónde es la información de los productos?", "¿qué es EPREL?",
             "¿se cobra de verdad?"],
         "respuesta": "Las especificaciones salen de las fichas oficiales de etiquetado energético de la "
                      "UE (base de datos EPREL). " + AVISO_DEMO + " Los precios y el stock son de "
                      "demostración."},
    ]


TEMAS_CRITICOS = [
    "paga", "pago", "tarjeta", "efectivo", "financi", "cuota", "credito", "interes",
    "envio", "entrega", "domicilio", "pedido", "garantia", "devolv", "reembolso",
    "servicio tecnico", "soporte", "repar", "instal", "factura", "comprobante", "reclam",
    "desist", "fraude", "abogado", "demanda",
]


VARIACIONES_EXTRA: dict[str, list[str]] = {'FAQ-001': ['formas de pagar', '¿qué medios de pago manejan?', '¿cobran contra entrega?', '¿puedo pagar cuando me lo traigan?', '¿aceptan visa?'], 'FAQ-002': ['¿cuánto cobran por llevarlo a mi casa?', '¿hacen envíos a todo el país?', '¿cuántos días tarda mi compra en llegar a casa?', 'tiempo de entrega de mi compra', '¿el flete es gratuito?'], 'FAQ-003': ['¿tiene garantía lo que compro?', '¿qué tiempo de garantía ofrecen?', '¿incluyen garantía los electrodomésticos?'], 'FAQ-004': ['¿puedo devolver lo que compré?', '¿cómo hago una devolución?', 'quiero devolverlo, ¿es posible?', '¿cuál es el plazo para devolver?', 'me arrepentí, ¿puedo cancelar la compra?'], 'FAQ-005': ['¿cuándo me devuelven la plata?', '¿en cuánto tiempo me reembolsan el dinero?', '¿cuánto tarda en volver mi dinero?'], 'FAQ-006': ['¿a qué correo les escribo?', '¿a qué hora cierran?', '¿atienden los fines de semana?', '¿cuál es su número de contacto?'], 'FAQ-007': ['¿instalan el aire?', '¿viene instalado?', '¿hacen la instalación en mi casa?', '¿quién conecta la lavadora?'], 'FAQ-008': ['mi frigorífico dejó de enfriar', 'el aparato hace un ruido extraño', 'se rompió a los pocos días', '¿a dónde reclamo si algo falla?'], 'FAQ-009': ['¿qué quiere decir clase energética A?', 'etiqueta de eficiencia energética', '¿qué diferencia hay entre clase A y clase B?'], 'FAQ-010': ['¿cómo veo mi pedido?', 'quiero cancelar mi pedido', '¿cómo está mi compra?'], 'FAQ-011': ['¿dan factura?', 'necesito un comprobante', '¿emiten facturas a nombre de empresa?'], 'FAQ-012': ['¿las fichas técnicas son de verdad?', '¿esto es una tienda real?', '¿puedo hacer una compra real aquí?']}


def construir_faq() -> dict[str, Any]:
    faqs = _faqs()
    for faq in faqs:
        for frase in VARIACIONES_EXTRA.get(faq["id"], []):
            if frase not in faq["variaciones"]:
                faq["variaciones"].append(frase)
    return {
        "tienda": "ElectroHogar",
        "config": {"umbral_faq": 0.55, "umbral_contexto": 0.25, "margen": 0.03, "top_k": 3},
        "temas_criticos": TEMAS_CRITICOS,
        "faqs": faqs,
    }


# ---------------------------------------------------------------------------
# PDF
# ---------------------------------------------------------------------------
def _escapar(texto: str) -> str:
    return texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def generar_pdf(doc: dict[str, Any], carpeta: Path = CARPETA_PDFS) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / doc["archivo"]
    estilos = getSampleStyleSheet()
    cuerpo = ParagraphStyle("cuerpo", parent=estilos["BodyText"], fontSize=10.5, leading=15, spaceAfter=6)
    nota = ParagraphStyle("nota", parent=cuerpo, fontSize=8.5, textColor="#555555")
    pdf = SimpleDocTemplate(str(ruta), pagesize=A4, title=doc["titulo"], author="ElectroHogar",
                            leftMargin=2.2 * cm, rightMargin=2.2 * cm, topMargin=2 * cm, bottomMargin=2 * cm)
    historia = [Paragraph(_escapar(doc["titulo"]), estilos["Title"]), Spacer(1, 6)]
    for titulo, parrafos in doc["secciones"]:
        historia.append(Paragraph(_escapar(titulo), estilos["Heading2"]))
        historia.extend(Paragraph(_escapar(p), cuerpo) for p in parrafos)
    historia.append(Spacer(1, 10))
    historia.append(Paragraph(_escapar(AVISO_DEMO + " Contacto de ejemplo: " + P["email"]), nota))
    pdf.build(historia)
    return ruta


def generar_todo() -> dict[str, Any]:
    """Borra los PDFs anteriores de pdfs/ y regenera documentos y banco de FAQs."""
    CARPETA_PDFS.mkdir(parents=True, exist_ok=True)
    for viejo in CARPETA_PDFS.glob("*.pdf"):
        viejo.unlink()
    pdfs = [generar_pdf(d).name for d in DOCUMENTOS]
    faq = construir_faq()
    RUTA_FAQ.write_text(json.dumps(faq, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"pdfs": pdfs, "faqs": len(faq["faqs"])}


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    print(generar_todo())
