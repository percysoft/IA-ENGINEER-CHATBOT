"""Políticas de ElectroHogar: UNA sola fuente para las FAQs y las guías en PDF (RAG).

La POLÍTICA DE LA TIENDA es el documento `pdfs/politicas_tienda_electrodomesticos_2.pdf` (Lima, en soles).
Aquí no se reescribe: se indexa tal cual para el RAG, y de él salen las FAQs (respuestas fijas). Las cifras
de envío viven en `data/tarifas_envio.json`; el resto de cifras de este archivo se copian de ese PDF y las
pruebas comprueban que coinciden con su texto, así que FAQs y documento no pueden contradecirse.

Lo que el PDF NO dice (medios de contacto, horarios, facturación) no se inventa: las FAQs lo reconocen.

    python -m ingesta.politicas        # regenera pdfs/ (solo las guías) y data/faq.json
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

RAIZ = Path(__file__).resolve().parent.parent
CARPETA_PDFS = RAIZ / "pdfs"
RUTA_FAQ = RAIZ / "data" / "faq.json"
RUTA_TARIFAS = RAIZ / "data" / "tarifas_envio.json"

PDF_POLITICAS = "politicas_tienda_electrodomesticos_2.pdf"          # la política real, aportada por el equipo
# Documentos que generé antes con políticas inventadas: se eliminan para que no contradigan al PDF.
DOCUMENTOS_ANTIGUOS = ("Politica_Envios_y_Entregas.pdf", "Politica_Pagos_y_Facturacion.pdf",
                       "Politica_Devoluciones_y_Desistimiento.pdf", "Politica_Garantia_y_Servicio_Tecnico.pdf")

_TARIFAS = json.loads(RUTA_TARIFAS.read_text(encoding="utf-8"))
_BASES = [t["base"] for t in _TARIFAS["tramos"]]

POLITICA: dict[str, Any] = {
    # envío (data/tarifas_envio.json)
    "base_min": min(_BASES), "base_max": max(_BASES),
    "manejo_pesado": _TARIFAS["manejo_por_equipo_pesado"],
    "por_nivel": _TARIFAS["por_nivel_de_escalera_por_equipo_pesado"],
    "max_niveles": _TARIFAS["max_niveles_cotizables"],
    "peso_pesado_kg": _TARIFAS["peso_minimo_pesado_kg"],
    "n_distritos": sum(len(t["distritos"]) for t in _TARIFAS["tramos"]),
    "plazo_entrega": _TARIFAS["plazo_entrega"],
    # devoluciones, reembolsos y reclamos (PDF, páginas 4 a 6)
    "cambio_opinion_dias": 7,
    "recojo_cambio_opinion": 20,
    "reembolso_dias_habiles": 5,
    "reclamo_dias_habiles": 15,
}
P = POLITICA
S = _TARIFAS["simbolo"]
AVISO_DEMO = ("ElectroHogar es una tienda de demostración creada para un proyecto académico: "
              "no se realizan cobros ni envíos reales.")

# ---------------------------------------------------------------------------
# Guías generadas (no son política de la tienda: explican la etiqueta y orientan la compra)
# ---------------------------------------------------------------------------
DOCUMENTOS: list[dict[str, Any]] = [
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
                "misma categoría, que recomiende el que menos consume, el más silencioso o el más "
                "barato, o que cotice el envío a tu distrito de Lima. Para decidir entre aparatos de distinto tamaño, compara siempre la clase "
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
             "¿cómo puedo pagar?", "¿qué formas de pago aceptan?", "métodos de pago", "¿aceptan tarjeta?",
             "¿puedo pagar en efectivo?", "¿se puede pagar con transferencia?", "formas de pago disponibles",
             "¿se paga contra entrega?", "¿puedo pagar con tarjeta de débito?", "¿tienen financiamiento o cuotas?",
             "¿se puede pagar a plazos?", "formas de pagar", "¿qué medios de pago manejan?", "¿cobran contra entrega?",
             "¿puedo pagar cuando me lo traigan?", "¿aceptan visa?"],
         "respuesta": "Puedes pagar con tarjeta de crédito o débito, efectivo o transferencia. Los precios del "
                      "catálogo están en dólares (USD). Los datos de tu tarjeta nunca se guardan: si los escribes "
                      "en el chat, se enmascaran. Sobre pagos en cuotas no tengo información en las políticas."},
        {"id": "FAQ-002", "categoria": "envios", "critico": True,
         "pregunta": "¿Cuánto cuesta el envío?",
         "variaciones": [
             "¿hacen envíos a domicilio?", "¿entregan a domicilio?", "¿tienen delivery?", "envío a casa",
             "política de envíos", "¿hay costo de envío?", "¿el envío es gratis?", "¿cuánto cuesta el flete?",
             "¿cuánto cobran por enviar a mi casa?", "¿cuánto cobran por llevarlo a mi casa?", "¿el flete es gratuito?",
             "tarifas de envío por distrito", "¿cuánto cuesta enviar a mi distrito?", "¿hacen envíos?"],
         "respuesta": f"El envío se cobra por distrito: la base va de {S} {P['base_min']} a {S} {P['base_max']} y se "
                      f"paga una vez por pedido y dirección. Cada equipo pesado suma {S} {P['manejo_pesado']} de manejo y "
                      f"{S} {P['por_nivel']} por cada nivel que se suba por escalera (hasta {P['max_niveles']} niveles); "
                      "los productos ligeros pagan solo la base. Dime el modelo y tu distrito y te cotizo."},
        {"id": "FAQ-003", "categoria": "garantia", "critico": True,
         "pregunta": "¿Cuánto dura la garantía de un producto?",
         "variaciones": [
             "¿qué garantía tienen?", "¿los productos tienen garantía?", "años de garantía", "¿cuánto dura la garantía?",
             "¿qué cubre la garantía?", "si se daña, ¿tiene garantía?", "¿quién responde si falla un producto?",
             "política de garantía", "¿cuál es la garantía de un electrodoméstico?", "¿tiene garantía lo que compro?",
             "¿qué tiempo de garantía ofrecen?", "¿incluyen garantía los electrodomésticos?"],
         "respuesta": "La duración y las condiciones de la garantía se consultan en la ficha o el certificado del modelo "
                      "exacto: dime el modelo y te muestro lo que declara su ficha. Si el dato no figura, Atención al "
                      "Cliente lo verifica con el proveedor. Puedes reportar una falla aunque la ficha no indique un plazo."},
        {"id": "FAQ-004", "categoria": "devoluciones", "critico": True,
         "pregunta": "¿Puedo devolver un producto si cambié de opinión?",
         "variaciones": [
             "¿aceptan devoluciones?", "quiero devolver un producto", "política de devoluciones",
             "¿cuántos días tengo para devolver?", "me arrepentí de la compra",
             "¿puedo cancelar mi compra después de recibirla?", "¿cómo devuelvo mi pedido?",
             "no me gustó el producto, ¿puedo devolverlo?", "¿hay devolución si ya lo abrí?",
             "¿puedo devolver lo que compré?", "¿cómo hago una devolución?", "quiero devolverlo, ¿es posible?",
             "¿cuál es el plazo para devolver?", "me arrepentí, ¿puedo cancelar la compra?", "¿puedo devolver si elegí mal?",
             "¿y si el equipo no entra en mi cocina?"],
         "respuesta": f"Sí: tienes {P['cambio_opinion_dias']} días calendario desde la entrega (el día siguiente a la "
                      "entrega cuenta como día 1). Aceptamos la caja abierta para revisar el equipo, siempre que esté sin "
                      "uso, sin instalar y con embalaje original, manuales y accesorios completos. Contacta a Atención "
                      "al Cliente con tu número de pedido o comprobante."},
        {"id": "FAQ-005", "categoria": "reembolsos", "critico": True,
         "pregunta": "¿Cuánto tarda el reembolso?",
         "variaciones": [
             "¿cuándo me devuelven el dinero?", "plazo del reembolso", "¿en cuántos días reembolsan?",
             "quiero que me devuelvan mi dinero", "¿cómo me devuelven el pago?",
             "¿cuánto demora la devolución del dinero?", "reembolso de mi compra", "¿me reembolsan en la misma tarjeta?",
             "¿cuándo me devuelven la plata?", "¿en cuánto tiempo me reembolsan el dinero?", "¿cuánto tarda en volver mi dinero?"],
         "respuesta": f"Una vez aprobada la devolución o aceptada la cancelación, emitimos el reembolso al medio de pago "
                      f"original en un máximo de {P['reembolso_dias_habiles']} días hábiles. La fecha en que se refleja el "
                      "abono depende de la entidad de pago."},
        {"id": "FAQ-006", "categoria": "tienda", "critico": False,
         "pregunta": "¿Cómo contacto a Atención al Cliente y cuál es su horario?",
         "variaciones": [
             "¿a qué hora atienden?", "horario de atención", "¿cómo me comunico con ustedes?", "correo de contacto",
             "¿tienen atención al cliente?", "¿cuál es su email?", "¿qué días atienden?", "quiero hablar con un asesor",
             "datos de contacto", "¿a qué correo les escribo?", "¿a qué hora cierran?", "¿atienden los fines de semana?",
             "¿cuál es su número de contacto?"],
         "respuesta": "Para devoluciones, recojos, fallas o cambios, contacta a Atención al Cliente con tu número de "
                      "pedido o comprobante. Los canales y horarios de atención los publica la tienda: yo no tengo "
                      "ese dato en las políticas y prefiero no inventarlo."},
        {"id": "FAQ-007", "categoria": "instalacion", "critico": True,
         "pregunta": "¿Incluyen la instalación del aparato?",
         "variaciones": [
             "¿instalan los aires acondicionados?", "¿la entrega incluye instalación?", "¿quién instala mi lavadora?",
             "¿hacen instalación a domicilio?", "¿ofrecen servicio de instalación?", "¿instalan el calentador de agua?",
             "necesito que me instalen el aparato", "¿cuánto cuesta la instalación?", "¿instalan el aire?",
             "¿viene instalado?", "¿hacen la instalación en mi casa?", "¿quién conecta la lavadora?"],
         "respuesta": "La entrega no incluye instalación: se contrata por separado. Indica el modelo y el distrito para "
                      "que la tienda confirme la disponibilidad de un técnico y el precio; el servicio se agenda después "
                      "de que aceptes la cotización."},
        {"id": "FAQ-008", "categoria": "servicio_tecnico", "critico": True,
         "pregunta": "Mi producto llegó dañado, equivocado o falla, ¿qué hago?",
         "variaciones": [
             "mi lavadora no funciona", "mi producto llegó dañado", "¿dónde lo reparan?", "¿tienen servicio técnico?",
             "necesito reparar mi electrodoméstico", "el aparato dejó de funcionar", "¿cómo reporto una falla?",
             "llegó roto", "¿hay repuestos?", "tengo un problema con mi compra", "mi frigorífico dejó de enfriar",
             "el aparato hace un ruido extraño", "se rompió a los pocos días", "¿a quién aviso si algo falla?",
             "me llegó el modelo equivocado", "llegó incompleto"],
         "respuesta": "Contacta a Atención al Cliente con tu número de pedido o comprobante y cuenta lo ocurrido (una foto "
                      "ayuda). Si llegó dañado, incompleto o equivocado, la tienda coordina el recojo sin costo y completa "
                      "el pedido, reemplaza el equipo o reembolsa lo que corresponda. Si deja de funcionar con el uso, repórtalo "
                      f"aunque hayan pasado los {P['cambio_opinion_dias']} días o ya no tengas la caja: se evalúa sin costo."},
        {"id": "FAQ-009", "categoria": "etiqueta_energetica", "critico": False,
         "pregunta": "¿Qué significa la clase de eficiencia energética?",
         "variaciones": [
             "¿qué significa la clase A en un electrodoméstico?", "cómo leer la etiqueta energética",
             "¿qué es la etiqueta energética?", "explícame las clases energéticas",
             "¿qué diferencia hay entre clase A y clase D?", "¿qué es la eficiencia energética?",
             "¿la clase A es la mejor?", "¿cómo se lee la ficha técnica?", "¿qué quiere decir clase energética A?",
             "etiqueta de eficiencia energética", "¿qué diferencia hay entre clase A y clase B?"],
         "respuesta": "La clase energética va de A (la más eficiente) a G (la menos eficiente) en "
                      "lavadoras, lavavajillas, frigoríficos, televisores y bombillas. Los aires "
                      "acondicionados usan una escala de A+++ a D. Ojo: la clase tiene en cuenta el "
                      "tamaño, así que un aparato pequeño puede gastar menos kWh con una clase peor. "
                      "Pídeme que compare modelos y te muestro consumo, ruido y clase juntos."},
        {"id": "FAQ-010", "categoria": "pedidos", "critico": True,
         "pregunta": "¿Cómo veo el estado de mi pedido o lo cancelo?",
         "variaciones": [
             "¿cómo sigo mi pedido?", "¿dónde está mi pedido?", "quiero saber el estado de mi pedido",
             "¿cómo cancelo mi pedido?", "seguimiento de pedido", "¿puedo cancelar una compra?", "consultar mi pedido",
             "¿cómo hago seguimiento de mi compra?", "¿cómo veo mi pedido?", "quiero cancelar mi pedido",
             "¿cómo está mi compra?", "¿puedo cancelar antes de la entrega?", "¿y si ya salió a reparto?"],
         "respuesta": "Dime el número de tu pedido (formato PED-XXXXXXXX) y te muestro su estado. Si aún no despachamos "
                      "el pedido, puedes cancelarlo sin costo y reembolsamos todo lo pagado; si ya salió a reparto, "
                      "contacta a Atención al Cliente para coordinar el retorno bajo la política de cambio de opinión."},
        {"id": "FAQ-011", "categoria": "reclamos", "critico": True,
         "pregunta": "¿Cómo presento una queja o un reclamo?",
         "variaciones": [
             "¿cómo presento una queja?", "¿cómo presento un reclamo?", "libro de reclamaciones",
             "¿dónde está el libro de reclamaciones?", "quiero poner una queja", "tengo un reclamo",
             "¿cuál es la diferencia entre queja y reclamo?", "¿en cuánto tiempo responden un reclamo?",
             "¿puedo acudir al Indecopi?", "me trataron mal, ¿puedo quejarme?", "¿me ayudas a redactar mi reclamo?"],
         "respuesta": "Abre el Libro de Reclamaciones de la tienda, elige queja (disconformidad con la atención) o reclamo "
                      "(sobre el producto o el servicio), cuenta qué pasó y qué solicitas; es gratuito y debes guardar la "
                      f"constancia. La tienda responde por escrito en un máximo de {P['reclamo_dias_habiles']} días hábiles "
                      "improrrogables; si no te satisface o vence el plazo, puedes acudir al Indecopi. Si me cuentas lo "
                      "sucedido, te ayudo a redactar el texto, pero el registro se completa al enviar el formulario."},
        {"id": "FAQ-012", "categoria": "tienda", "critico": False,
         "pregunta": "¿Los datos y precios de los productos son reales?",
         "variaciones": [
             "¿de dónde sacan las especificaciones?", "¿las fichas técnicas son oficiales?", "¿esta tienda es real?",
             "¿puedo comprar de verdad aquí?", "¿los precios son reales?", "¿de dónde es la información de los productos?",
             "¿qué es EPREL?", "¿se cobra de verdad?", "¿las fichas técnicas son de verdad?", "¿esto es una tienda real?",
             "¿puedo hacer una compra real aquí?", "¿las tarifas de envío son reales?"],
         "respuesta": "Las especificaciones salen de las fichas oficiales de etiquetado energético de la UE (base de datos "
                      "EPREL). " + AVISO_DEMO + " Los precios y el stock son de demostración, y las tarifas de envío y "
                      "recojo (en soles) son montos propuestos para esta tienda ficticia."},
        {"id": "FAQ-013", "categoria": "entrega", "critico": True,
         "pregunta": "¿Cuándo llegará mi pedido?",
         "variaciones": [
             "¿en cuánto tiempo llega mi pedido?", "¿cuánto demora la entrega?", "¿cuántos días tarda en llegar?",
             "plazo de entrega", "tiempo de entrega de mi compra", "¿cuántos días tarda mi compra en llegar a casa?",
             "¿en cuántos días me llega lo que compre?", "¿cuándo me entregan?", "¿cuántos días hábiles demora el envío?",
             "¿cuándo recibo mi pedido?"],
         "respuesta": f"Entregamos en {P['plazo_entrega']}. El primer día del plazo es el primer día hábil posterior a la "
                      "confirmación del pago; contamos de lunes a viernes, excepto feriados, y la tienda confirma la fecha "
                      "por el correo registrado en el pedido."},
        {"id": "FAQ-014", "categoria": "envios", "critico": True,
         "pregunta": "¿Qué es un equipo pesado y cuánto cuesta su manejo?",
         "variaciones": [
             "¿qué es un equipo pesado?", "¿qué equipos se consideran pesados?", "¿por qué cobran manejo?",
             "¿cuánto cuesta el manejo de un equipo pesado?", "recargo por equipo pesado",
             "¿cuánto cobran por subir un equipo por escalera?", "¿cuánto cuesta la subida por escaleras?",
             "¿mi lavadora es un equipo pesado?", "¿desde cuántos kilos es pesado?"],
         "respuesta": "Siempre son pesadas las refrigeradoras, lavadoras, lavasecas, secadoras de ropa, congeladoras y "
                      f"cocinas de pie; las demás categorías, desde {P['peso_pesado_kg']} kg de peso con caja y accesorios. "
                      f"Cada unidad pesada suma {S} {P['manejo_pesado']} de manejo y {S} {P['por_nivel']} por cada nivel de "
                      f"escalera (hasta {P['max_niveles']}). Si el peso de un modelo aún no está verificado, Atención al "
                      "Cliente confirma el costo."},
        {"id": "FAQ-015", "categoria": "devoluciones", "critico": True,
         "pregunta": "¿Cuánto cuesta devolver una compra por cambio de opinión?",
         "variaciones": [
             "¿cuánto cuesta devolver una compra?", "¿quién paga la devolución?", "¿cuánto cobran por el recojo?",
             "¿cuánto cuesta el recojo a domicilio?", "¿me cobran por devolver?", "¿quién paga el envío de la devolución?",
             "costo de devolución por cambio de opinión", "¿cuánto me cuesta devolver un equipo?"],
         "respuesta": f"Por cambio de opinión, el recojo a domicilio cuesta {S} {P['recojo_cambio_opinion']} por visita. Se "
                      "reembolsa el precio pagado por los productos devueltos; el envío original ya realizado queda a cargo "
                      "del cliente. Si la tienda entregó el modelo equivocado o llegó dañado, el recojo no tiene costo."},
        {"id": "FAQ-016", "categoria": "devoluciones", "critico": True,
         "pregunta": "¿Puedo cambiar mi compra por otro modelo?",
         "variaciones": [
             "¿puedo cambiar por otro modelo?", "prefiero otro modelo", "¿puedo cambiar mi lavadora por otra?",
             "quiero cambiar mi equipo por uno distinto", "¿cómo cambio el producto por otro?",
             "me equivoqué de modelo, ¿qué hago?", "¿hacen cambios de producto?", "¿puedo cambiar mi compra por otro modelo?"],
         "respuesta": "Si recibiste lo que pediste y prefieres otro modelo, tramita primero la devolución por cambio de "
                      "opinión y compra el nuevo modelo al precio vigente, según disponibilidad; en esa compra se aplica la "
                      "tarifa de envío al domicilio elegido. Si la tienda entregó el modelo equivocado, se coordina el "
                      "cambio correcto sin costo de recojo ni de nueva entrega."},
        {"id": "FAQ-017", "categoria": "envios", "critico": True,
         "pregunta": "¿A qué distritos reparten? ¿Llegan a Callao o provincias?",
         "variaciones": [
             "¿reparten a Callao?", "¿envían a provincias?", "¿hacen envíos a todo el país?", "¿llegan a Arequipa?",
             "¿qué distritos cubren?", "¿cuál es la cobertura de reparto?", "¿reparten en todo Lima?",
             "¿hacen envíos fuera de Lima?", "¿entregan en el Callao?"],
         "respuesta": f"Repartimos en los {P['n_distritos']} distritos de la provincia de Lima, despachando desde San Isidro. "
                      "Callao y otras provincias quedan fuera de cobertura."},
    ]


TEMAS_CRITICOS = [
    "paga", "pago", "tarjeta", "efectivo", "financi", "cuota", "credito", "interes",
    "envio", "entrega", "despacho", "domicilio", "pedido", "garantia", "devolv", "reembolso",
    "servicio tecnico", "soporte", "repar", "instal", "reclam", "queja", "indecopi", "recojo",
    "cambio de opinion", "fraude", "abogado", "demanda",
]


def construir_faq() -> dict[str, Any]:
    return {
        "tienda": "ElectroHogar",
        "config": {"umbral_faq": 0.55, "umbral_contexto": 0.25, "margen": 0.03, "top_k": 3},
        "temas_criticos": TEMAS_CRITICOS,
        "faqs": _faqs(),
    }


# ---------------------------------------------------------------------------
# PDF de las guías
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
    historia.append(Paragraph(_escapar(AVISO_DEMO), nota))
    pdf.build(historia)
    return ruta


def generar_todo() -> dict[str, Any]:
    """Regenera las guías y el banco de FAQs. NO toca el PDF de políticas de la tienda."""
    if not (CARPETA_PDFS / PDF_POLITICAS).is_file():
        raise FileNotFoundError(f"Falta {PDF_POLITICAS} en pdfs/: es la política de la tienda y la fuente de las FAQs.")
    for nombre in (*DOCUMENTOS_ANTIGUOS, *(d["archivo"] for d in DOCUMENTOS)):
        (CARPETA_PDFS / nombre).unlink(missing_ok=True)
    pdfs = [generar_pdf(d).name for d in DOCUMENTOS]
    faq = construir_faq()
    RUTA_FAQ.write_text(json.dumps(faq, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"guias": pdfs, "politicas_de_la_tienda": PDF_POLITICAS, "faqs": len(faq["faqs"])}


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8")
    print(generar_todo())
