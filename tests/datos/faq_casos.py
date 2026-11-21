"""Casos de evaluación del clasificador de FAQs.

CONJUNTO_A se usó para AJUSTAR las variaciones del banco de FAQs.
CONJUNTO_B se escribió ANTES de ajustar y NO se usó para ajustar.
CONJUNTO_C se escribió al incorporar el PDF de políticas de la tienda (FAQs nuevas), ANTES de ver
resultados, y tampoco se usó para ajustar.

Tras incorporar `politicas_tienda_electrodomesticos_2.pdf` se reetiquetó lo que cambió de significado:
los plazos de entrega pasaron a la FAQ-013, y las preguntas sobre factura/comprobante ya no tienen FAQ
(el PDF no habla de facturación): deben ir al modelo, no responderse con una FAQ equivocada (NO_FAQ_*).
"""
from __future__ import annotations

CONJUNTO_A = [
    ("¿puedo pagar con visa?", "FAQ-001"), ("aceptan pago contra reembolso", "FAQ-001"),
    ("¿cuáles son las formas de pagar?", "FAQ-001"),
    ("¿cuánto cobran por enviar a mi casa?", "FAQ-002"), ("¿hacen envíos?", "FAQ-002"),
    ("¿en cuántos días me llega lo que compre?", "FAQ-013"), ("el envío es gratuito?", "FAQ-002"),
    ("¿cuánto dura la garantía?", "FAQ-003"), ("¿qué garantía tiene un televisor?", "FAQ-003"),
    ("¿hay garantía en lo que compro?", "FAQ-003"),
    ("¿puedo devolver lo que compré?", "FAQ-004"), ("quiero devolver mi compra", "FAQ-004"),
    ("¿cuántos días tengo para arrepentirme?", "FAQ-004"),
    ("¿cuándo me devuelven la plata?", "FAQ-005"), ("¿en cuánto tiempo me reembolsan?", "FAQ-005"),
    ("¿cuál es su horario?", "FAQ-006"), ("¿a qué correo les escribo?", "FAQ-006"),
    ("¿instalan el aire?", "FAQ-007"), ("¿viene instalado el calentador?", "FAQ-007"),
    ("mi frigorífico dejó de enfriar", "FAQ-008"), ("¿tienen servicio técnico?", "FAQ-008"),
    ("el televisor llegó roto", "FAQ-008"),
    ("¿qué quiere decir clase energética A?", "FAQ-009"), ("explícame la etiqueta energética", "FAQ-009"),
    ("¿cómo veo mi pedido?", "FAQ-010"), ("quiero cancelar mi pedido", "FAQ-010"),
    ("¿las fichas técnicas son de verdad?", "FAQ-012"), ("¿esto es una tienda real?", "FAQ-012"),
]

CONJUNTO_B = [
    ("¿puedo abonar con mastercard?", "FAQ-001"), ("¿trabajan con pago en efectivo?", "FAQ-001"),
    ("¿se puede pagar por transferencia bancaria?", "FAQ-001"), ("¿qué tarjetas aceptan?", "FAQ-001"),
    ("¿cuánto es el costo de despacho?", "FAQ-002"), ("¿envían a domicilio?", "FAQ-002"),
    ("despacho a mi casa, ¿cuánto tarda?", "FAQ-013"),
    ("¿cuántos años cubre la garantía?", "FAQ-003"),
    ("¿qué pasa si mi aparato falla dentro de la garantía?", "FAQ-003"),
    ("¿el televisor viene con garantía?", "FAQ-003"),
    ("¿tienen política de devolución?", "FAQ-004"), ("¿hasta cuándo puedo devolver mi compra?", "FAQ-004"),
    ("quiero desistir de mi compra", "FAQ-004"),
    ("¿cuánto demora en llegar mi reembolso?", "FAQ-005"), ("¿cuándo recibo mi dinero de vuelta?", "FAQ-005"),
    ("¿cuál es el teléfono o email de atención?", "FAQ-006"), ("¿atienden los domingos?", "FAQ-006"),
    ("¿me instalan el aire acondicionado que compre?", "FAQ-007"),
    ("¿el precio incluye la instalación?", "FAQ-007"),
    ("la lavadora hace ruido raro y no centrifuga, ¿qué hago?", "FAQ-008"),
    ("¿dónde reclamo si el producto viene defectuoso?", "FAQ-008"),
    ("¿qué es una clase A+++?", "FAQ-009"),
    ("¿cómo interpreto la letra de eficiencia en la etiqueta?", "FAQ-009"),
    ("¿cómo consulto el estado de mi compra?", "FAQ-010"), ("necesito cancelar lo que pedí", "FAQ-010"),
    ("¿qué número de pedido necesito para el seguimiento?", "FAQ-010"),
    ("¿los datos de las fichas vienen de una fuente oficial?", "FAQ-012"),
    ("¿esta página vende de verdad o es una demo?", "FAQ-012"),
]

# FAQs nuevas del PDF de políticas (reclamos, plazo, pesados, costo de devolver, cambio de modelo, cobertura).
CONJUNTO_C = [
    ("¿dónde dejo una queja sobre la atención?", "FAQ-011"), ("quiero presentar un reclamo por mi lavadora", "FAQ-011"),
    ("¿qué es el libro de reclamaciones?", "FAQ-011"), ("¿cuántos días tienen para contestar mi reclamo?", "FAQ-011"),
    ("si no me responden, ¿a quién acudo?", "FAQ-011"),
    ("¿cuántos días demora en llegar lo que pido?", "FAQ-013"), ("¿cuándo me llega la lavadora?", "FAQ-013"),
    ("¿en qué plazo entregan?", "FAQ-013"),
    ("¿cuáles son los equipos pesados?", "FAQ-014"), ("¿cuánto es el recargo por una refrigeradora?", "FAQ-014"),
    ("¿qué pesa más de 25 kg para el envío?", "FAQ-014"),
    ("¿cuánto me cobran si devuelvo un equipo?", "FAQ-015"), ("¿tengo que pagar el recojo?", "FAQ-015"),
    ("quiero otro modelo distinto al que compré", "FAQ-016"),
    ("¿puedo cambiar el producto por uno de otra marca?", "FAQ-016"),
    ("¿envían a Chiclayo?", "FAQ-017"), ("¿qué zonas de Lima atienden?", "FAQ-017"), ("¿hacen envíos a Callao?", "FAQ-017"),
    ("me equivoqué de equipo, ¿lo puedo devolver?", "FAQ-004"), ("¿en qué plazo me devuelven lo pagado?", "FAQ-005"),
    ("si ya salió mi pedido, ¿lo puedo cancelar?", "FAQ-010"),
]

# Preguntas de producto, de cortesía o SIN respuesta en las políticas: NO deben responderse con una FAQ.
NO_FAQ_A = [
    "hola", "buenas tardes", "¿tienen lavadoras?", "lavadoras de menos de 400",
    "¿qué lavadoras tienen clase A?", "compara el frigorífico HYUNDAI con el KOMFOTTEU",
    "¿cuánto consume la lavadora Candy?", "quiero una nevera", "¿cuál es el televisor más barato?",
    "ficha técnica de la Neff", "¿qué volumen tiene el frigorífico?",
    "¿el televisor tiene modo apagado?", "muéstrame los aires acondicionados A++",
    "¿cuánto cuesta la lavavajillas Siemens?", "recomiéndame un celular con buena batería",
    "¿tienen stock de la lavadora Kenwood?",
    "¿dan factura?", "necesito un comprobante",                     # el PDF no habla de facturación
]
NO_FAQ_B = [
    "busco una lavadora silenciosa", "dame las neveras más baratas", "¿cuánto cuesta el televisor Hisense?",
    "¿qué tableta tiene mejor batería?", "ficha técnica del frigorífico Cucinoro",
    "compara las lavavajillas Brandt y Siemens", "quiero comprar 2 bombillas", "¿tienen calentadores de agua?",
    "¿cuál es el aire acondicionado Mitsubishi más eficiente?", "hola, necesito ayuda", "gracias",
    "¿qué marcas de teléfono venden?",
    "¿me pueden mandar la factura?", "¿entregan boleta?",
]
NO_FAQ_C = [
    "¿cuánto cuesta enviar una lavadora a San Borja?", "envío a Surco, tercer piso sin ascensor",
    "¿cuánto cuesta el envío de un televisor a Miraflores?", "¿emiten factura electrónica?",
    "¿cuánto dura la garantía de la Neff S197EC807E?", "¿el Hisense 50E72TUK es pesado para el envío?",
]


# CONJUNTO_D: escrito DESPUÉS de elegir el largo mínimo de término (6 letras) mirando B y C, para tener una
# estimación limpia. No se usó para ajustar nada. Cubre los pares de FAQs que más se parecen entre sí.
CONJUNTO_D = [
    ("¿cuánto me cobran por el despacho a mi distrito?", "FAQ-002"), ("¿tienen tarifa de envío?", "FAQ-002"),
    ("¿cuántos días hábiles tardan en entregar?", "FAQ-013"), ("¿cuándo debería llegarme el equipo?", "FAQ-013"),
    ("¿qué plazo tiene la entrega?", "FAQ-013"),
    ("¿entregan fuera de Lima?", "FAQ-017"), ("¿cuántos distritos cubren?", "FAQ-017"),
    ("¿por qué algunos equipos pagan más envío?", "FAQ-014"), ("¿qué significa pesado en el envío?", "FAQ-014"),
    ("¿puedo devolver si no me gustó?", "FAQ-004"),
    ("¿quién se hace cargo del costo de la devolución?", "FAQ-015"), ("¿el recojo tiene costo?", "FAQ-015"),
    ("¿puedo cambiarlo por otro?", "FAQ-016"), ("prefiero un modelo diferente, ¿qué hago?", "FAQ-016"),
    ("¿cuántos días tardan en depositarme el reembolso?", "FAQ-005"), ("¿cuándo me abonan lo devuelto?", "FAQ-005"),
    ("¿cómo me quejo de un mal trato?", "FAQ-011"), ("¿cuánto demoran en responder una queja?", "FAQ-011"),
    ("me llegó la caja golpeada", "FAQ-008"), ("el equipo no prende, ¿qué hago?", "FAQ-008"),
    ("¿puedo anular mi pedido?", "FAQ-010"), ("quiero saber por dónde va mi pedido", "FAQ-010"),
    ("¿el técnico instala la secadora?", "FAQ-007"), ("¿cómo contrato la instalación?", "FAQ-007"),
    ("¿cuánto tiempo cubre la garantía?", "FAQ-003"), ("¿cuál es el canal de atención al cliente?", "FAQ-006"),
]
NO_FAQ_D = [
    "¿tienen factura con RUC?", "¿cuánto cuesta una lavadora de 10 kg?", "¿qué lavavajillas recomiendas?",
    "hola, ¿me ayudas?", "¿cuál es el consumo del frigorífico Hyundai?", "¿cuánto cuesta enviar un frigorífico a Lince?",
]
