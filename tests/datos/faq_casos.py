"""Casos de evaluación del clasificador de FAQs.

CONJUNTO_A se usó para AJUSTAR las variaciones del banco de FAQs.
CONJUNTO_B se escribió ANTES de ajustar y NO se usó para ajustar: es el que mide
de verdad si el clasificador generaliza a frases nuevas.
"""
from __future__ import annotations

CONJUNTO_A = [
    ("¿puedo pagar con visa?", "FAQ-001"), ("aceptan pago contra reembolso", "FAQ-001"),
    ("¿cuáles son las formas de pagar?", "FAQ-001"),
    ("¿cuánto cobran por enviar a mi casa?", "FAQ-002"), ("¿hacen envíos?", "FAQ-002"),
    ("¿en cuántos días me llega lo que compre?", "FAQ-002"), ("el envío es gratuito?", "FAQ-002"),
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
    ("¿dan factura?", "FAQ-011"), ("necesito un comprobante", "FAQ-011"),
    ("¿las fichas técnicas son de verdad?", "FAQ-012"), ("¿esto es una tienda real?", "FAQ-012"),
]

CONJUNTO_B = [
    ("¿puedo abonar con mastercard?", "FAQ-001"), ("¿trabajan con pago en efectivo?", "FAQ-001"),
    ("¿se puede pagar por transferencia bancaria?", "FAQ-001"), ("¿qué tarjetas aceptan?", "FAQ-001"),
    ("¿cuánto es el costo de despacho?", "FAQ-002"), ("¿envían a domicilio?", "FAQ-002"),
    ("despacho a mi casa, ¿cuánto tarda?", "FAQ-002"),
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
    ("¿me pueden mandar la factura?", "FAQ-011"), ("¿entregan boleta?", "FAQ-011"),
    ("¿los datos de las fichas vienen de una fuente oficial?", "FAQ-012"),
    ("¿esta página vende de verdad o es una demo?", "FAQ-012"),
]

# Preguntas de producto o de cortesía: NO deben responderse con una FAQ ni escalarse a un humano.
NO_FAQ_A = [
    "hola", "buenas tardes", "¿tienen lavadoras?", "lavadoras de menos de 400",
    "¿qué lavadoras tienen clase A?", "compara el frigorífico HYUNDAI con el KOMFOTTEU",
    "¿cuánto consume la lavadora Candy?", "quiero una nevera", "¿cuál es el televisor más barato?",
    "ficha técnica de la Neff", "¿qué volumen tiene el frigorífico?",
    "¿el televisor tiene modo apagado?", "muéstrame los aires acondicionados A++",
    "¿cuánto cuesta la lavavajillas Siemens?", "recomiéndame un celular con buena batería",
    "¿tienen stock de la lavadora Kenwood?",
]
NO_FAQ_B = [
    "busco una lavadora silenciosa", "dame las neveras más baratas", "¿cuánto cuesta el televisor Hisense?",
    "¿qué tableta tiene mejor batería?", "ficha técnica del frigorífico Cucinoro",
    "compara las lavavajillas Brandt y Siemens", "quiero comprar 2 bombillas", "¿tienen calentadores de agua?",
    "¿cuál es el aire acondicionado Mitsubishi más eficiente?", "hola, necesito ayuda", "gracias",
    "¿qué marcas de teléfono venden?",
]
