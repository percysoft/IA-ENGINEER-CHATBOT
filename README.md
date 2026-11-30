# ElectroBot — asistente de ElectroHogar

Chatbot de una **tienda online de electrodomésticos**. Ayuda a elegir un modelo (busca, filtra, compara y
recomienda según sus fichas técnicas oficiales), resuelve dudas de envíos, garantía y devoluciones, y gestiona
pedidos. Proyecto final del *Diploma en Diseño e Implementación de Chatbots*.

> **ElectroHogar es una tienda de demostración.** Las especificaciones salen de fichas oficiales de la UE
> (EPREL), pero los precios (45 del Excel del equipo y 5 estimados), el stock y las políticas son de ejemplo.
> No se realizan cobros ni envíos reales.

## Qué hace y qué no hace

| Sí | No |
|---|---|
| Buscar por categoría, marca, precio máximo y clase energética (entiende "nevera", "tele", "celular"…) | Vender productos que no están en el catálogo (50 modelos, 10 categorías) |
| Mostrar la ficha técnica de un modelo (consumo, ruido, medidas, capacidad…) | Inventar precios, stock o especificaciones: si no lo devuelve una herramienta, no lo dice |
| **Comparar** 2 a 4 modelos y decir cuál gana en consumo, ruido, capacidad | Comparar productos de categorías distintas |
| **Recomendar** "el que menos consume / el más silencioso / el más barato" (calculado con las fichas) | Cobros reales, diagnóstico de averías o consejos legales |
| Responder envíos, plazos, devoluciones, reembolsos, garantía, instalación y reclamos con la **política real de la tienda** (FAQs verificadas) | Hablar de temas ajenos a la tienda: los rechaza con amabilidad |
| **Cotizar el envío** a cualquiera de los 43 distritos de Lima con la tarifa de la tienda (base + equipos pesados + escaleras), en soles | Cotizar envíos a Callao o provincias (fuera de cobertura) ni inventar el precio cuando falta un dato |
| Reservar, cobrar (simulado), consultar y cancelar pedidos | Guardar datos de tarjeta: los enmascara antes de procesarlos |
| Funcionar **sin clave de ningún modelo** (modo demo) | — |

## Ejemplos de uso

Salidas reales del sistema en modo demo (sin API key):

```
Tú:        ¿cuánto cuesta el envío?
ElectroBot: El envío se cobra por distrito: la base va de S/ 10 a S/ 55 y se paga una vez por pedido y
            dirección. Cada equipo pesado suma S/ 20 de manejo y S/ 10 por cada nivel que se suba por
            escalera (hasta 3 niveles); los productos ligeros pagan solo la base. Dime el modelo y tu
            distrito y te cotizo.                                                    [ruta: faq]

Tú:        lavadora Signature a San Borja, cuarto piso sin ascensor
ElectroBot: Envío a San Borja: S/ 65. S/ 15 de base (San Borja) + S/ 20 de manejo (1 equipo pesado × S/ 20)
            + S/ 30 por escaleras (3 niveles × 1 equipo × S/ 10) = S/ 65. Entrega en 2 a 4 días hábiles.
                                                                                     [ruta: cotizador]

Tú:        compara el frigorífico HYUNDAI con el KOMFOTTEU OY00075MN-FQFR
ElectroBot: Comparación:
            • Frigorífico HYUNDAI HY-CGL88L-002 (FRI-2896682) $229.00, clase D — consumo anual: 131 kWh/año;
              ruido: 39 dB; volumen: 88 L
            • Frigorífico KOMFOTTEU OY00075MN-FQFR (FRI-2906551) $139.00, clase E — consumo anual: 80 kWh/año;
              ruido: 41 dB; volumen: 46 L
            Mejor en → consumo anual: KOMFOTTEU; ruido: HYUNDAI; volumen: HYUNDAI.
            Más barato: KOMFOTTEU a $139.00.                                         [ruta: comparador]

Tú:        ¿cuál es el frigorífico que menos consume?
ElectroBot: Mejores en consumo anual: 1. KOMFOTTEU OY00075MN-FQFR $139.00 · 80 kWh/año […] Ojo: el consumo
            es absoluto: los modelos más pequeños gastan menos. Para comparar eficiencia a igual tamaño,
            usa la clase energética.                                                 [ruta: comparador]

Tú:        ¿quién ganó el mundial de fútbol?
ElectroBot: Solo puedo ayudarte con lo de ElectroHogar: buscar y comparar electrodomésticos […] ¿Qué producto
            estás buscando?                                                          [ruta: filtro]
```

Con un modelo configurado, además redacta las respuestas, conversa con memoria y reserva/cobra pedidos
("quiero 2 lavadoras Candy" → "págala con tarjeta").

### La interfaz web

Chat a la izquierda y, a la derecha, un panel con tres pestañas: **Catálogo** (los 50 productos, con búsqueda,
filtro por categoría y la clase energética con los colores de la etiqueta europea), **Pedidos** (con botones para
pagar o cancelar) y **Actividad** (métricas, turnos por ruta y el log en vivo). Las respuestas con listas o tablas se
muestran formateadas; cada producto citado aparece como una tarjeta que abre su **ficha técnica**. Tiene tema claro y
oscuro, recupera la conversación al recargar y se adapta al móvil. No usa librerías ni fuentes externas, así que
funciona sin conexión. Capturas reales, en modo demo:

**Bienvenida con consultas sugeridas**
![Bienvenida](docs/capturas/01_bienvenida.png)

**Comparar dos modelos y recomendar "el que menos consume" (con el aviso sobre el tamaño); cada producto es una tarjeta**
![Comparar y recomendar](docs/capturas/02_comparar_y_recomendar.png)

**Ficha técnica de un modelo, con enlace a la ficha oficial EPREL**
![Ficha técnica](docs/capturas/03_ficha_tecnica.png)

**Pregunta ajena a la tienda, intento de inyección y duda de garantía; la pestaña Actividad muestra qué guardia actuó**
![Seguridad y actividad](docs/capturas/04_seguridad_y_actividad.png)

**En el móvil**

<img src="docs/capturas/05_movil.png" alt="Vista móvil" width="280">

## Arquitectura

```mermaid
flowchart LR
    U([Usuario]) --> W["Web (static/index.html)<br/>API REST FastAPI"]
    W --> S["Seguridad<br/>enmascara tarjetas · inyección<br/>fuera de alcance"]
    S --> C{"Clasificador<br/>de mensajes"}
    C -- "duda de política parecida a una FAQ" --> F["FAQ verificada<br/>(respuesta fija, sin modelo)"]
    C -- "producto, acción o consulta abierta" --> L["Modelo de lenguaje<br/>+ herramientas"]
    L --> T["Herramientas<br/>buscar · ficha · comparar · recomendar<br/>cotizar envío · reservar · cobrar · mis pedidos · cancelar"]
    L --> R["RAG con MMR<br/>políticas y guías (PDF)"]
    T --> D[("SQLite<br/>productos · pedidos · pagos · mensajes")]
    R --> P["pdfs/ (6 documentos)"]
    D --> A["Logs JSONL + métricas<br/>(/api/logs, /api/metricas)"]
    F --> W
    L --> W
```

Cada mensaje sigue este orden (ver `chat_service.py`):

1. **Redacción**: tarjetas y claves se enmascaran antes de guardar o enviar nada.
2. **Guardias**: inyección de prompt, palabras prohibidas y temas ajenos a la tienda.
3. **Clasificador**: si es una duda de política muy parecida a una FAQ, responde la FAQ. Si nombra un producto
   (marca, modelo, "lavadoras de menos de 400") o pide una acción ("págala"), pasa al modelo.
4. **Modelo + herramientas**: el modelo decide qué herramienta usar; las cifras salen siempre de la base de datos.
   Si la consulta se parece a alguna FAQ (aunque no lo bastante para responderla directo), esa FAQ verificada
   viaja al modelo como contexto, y para el detalle de políticas y guías usa `buscar_politica` (RAG).
5. **Cierre**: guarda el turno (siempre redactado) y emite el log.

Sin modelo configurado, el paso 4 se reemplaza por el **modo demo**, que resuelve búsquedas, comparaciones y
recomendaciones con las mismas funciones.

## Instalación

Requisitos: **Python 3.12**, unos **2,5 GB** de disco (PyTorch) y conexión a internet la primera vez
(se descarga un modelo de embeddings de ~200 MB; si no hay red, el RAG usa TF-IDF).

**Windows (PowerShell o cmd)**
```
git clone https://github.com/percysoft/IA-ENGINEER-CHATBOT.git electrobot
cd electrobot
py -3.12 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app:app --port 8032
```

**macOS / Linux**
```
git clone https://github.com/percysoft/IA-ENGINEER-CHATBOT.git electrobot
cd electrobot
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn app:app --port 8032
```

Abre <http://127.0.0.1:8032>. La documentación interactiva de la API está en <http://127.0.0.1:8032/docs>.
Los primeros segundos `/api/health` indica que se está indexando; cuando dice `"estado":"ok"` ya está listo.

Atajo: `run.bat` (Windows) o `./run.command` (macOS/Linux) crean el entorno e instalan todo;
`run.bat --iniciar` arranca el servidor. Si algo falla, `run.bat --diag` genera un informe.

### Con un modelo de lenguaje (opcional)

Edita `.env` con tres valores. Funciona con cualquier endpoint compatible con OpenAI, además de Anthropic y Gemini:

```
LLM_BASE_URL=...      # endpoint del proveedor
LLM_API_KEY=...       # su clave
LLM_MODEL=...         # nombre del modelo
```

Sin ellos arranca en **modo demo**. El `.env` no se sube al repositorio. Todas las variables están documentadas
en [`.env.example`](.env.example).

#### Probado con un modelo real

El flujo completo se verificó con **Claude Haiku 5.5** (`LLM_BASE_URL=https://api.anthropic.com`): los 32 escenarios de
`probar_escenarios.py` pasan, y se revisaron a mano conversaciones de búsqueda, ficha, comparación, recomendación,
**cotización de envío** (los 3 ejemplos del PDF y sus casos límite), reservar → pagar → cancelar (por chat y con los
botones de la interfaz, con el stock repuesto), consulta de pedidos propios, devoluciones, reclamos, garantía por
modelo, seguridad y preguntas que la política no responde. Lo que conviene saber:

- **Coste**: un turno con herramientas usa unos 4 000 a 18 000 tokens de entrada (los esquemas de las herramientas
  pesan); los 32 escenarios gastan ≈ 300 000 de entrada y 8 000 de salida.
- **No es del todo determinista**: a veces el modelo intenta cotizar sin buscar antes el código del modelo y gasta una
  ronda. Por eso hay 5 rondas de herramientas por turno (`MAX_VUELTAS`) y una instrucción final que fuerza la respuesta.
- Solo se probó con **un** modelo y proveedor; con otros el comportamiento puede variar.

## Uso de la API

| Método | Ruta | Para qué |
|---|---|---|
| POST | `/api/chat` | Un turno de conversación: `{"mensaje": "...", "usuario_id": "u1", "session_id": "s1"}` |
| GET | `/api/productos` | Catálogo con filtros: `categoria`, `marca`, `precio_max`, `clase_energetica`, `solo_con_stock` |
| GET | `/api/productos/{codigo}` | Ficha técnica completa de un producto |
| GET | `/api/pedidos/{usuario_id}` | Pedidos de un cliente |
| GET | `/api/politicas` | Documentos indexados por el RAG |
| GET | `/api/health` · `/api/metricas` · `/api/logs` | Estado, latencias (p50/p95), tokens y eventos por turno |
| GET | `/api/ventas.csv` | Pedidos pagados en CSV |

```
curl "http://127.0.0.1:8032/api/productos?categoria=lavadora&precio_max=400"
```

> En Windows, enviar tildes por `curl` desde la consola puede dar error 400 (la consola no usa UTF-8).
> Usa la interfaz web, `/docs`, o `--data-binary @archivo.json` con el JSON guardado en UTF-8.

## Herramientas del modelo

| Herramienta | Qué hace |
|---|---|
| `buscar_productos` | Busca por texto, categoría, marca, precio y clase energética |
| `ficha_producto` | Especificaciones completas de un modelo (de su ficha EPREL) |
| `comparar_productos` | Compara 2 a 4 modelos de la misma categoría |
| `recomendar_productos` | Ranking por consumo, ruido, clase, capacidad, autonomía, agua o precio |
| `cotizar_envio` | Costo de envío a un distrito de Lima: base + S/ 20 por equipo pesado + S/ 10 por nivel de escalera (reglas del PDF; no se calcula de memoria) |
| `consultar_stock` | Unidades disponibles |
| `reservar_pedido` · `cobrar_pedido` | Crea el pedido (descuenta stock, atómico) y lo cobra (simulado) |
| `mis_pedidos` | Lista los pedidos del cliente (para «mi pedido» o «págala» sin dar el id, sin fiarse de la memoria de la charla) |
| `consultar_pedido` · `cancelar_pedido` | Estado y anulación de un pedido concreto (devuelve el stock) |
| `buscar_politica` | RAG sobre las políticas y guías de la tienda |

El usuario nunca lo elige el modelo: sale de la sesión, así que nadie puede operar pedidos ajenos.

## Datos

| | |
|---|---|
| **Fuente** | 50 fichas PDF de etiquetado energético de la UE (base **EPREL**) y un Excel de precios del equipo |
| **Volumen** | 50 productos · 10 categorías (5 por categoría) · 45 precios del Excel y 5 estimados (las TVs no estaban en el Excel) |
| **Limpieza** | Cada categoría sigue un reglamento europeo distinto: hay un extractor con reglas por categoría; se normalizan unidades (mm → cm), números con espacios de miles ("1 785") y valores múltiples |
| **Validación** | `validar_catalogo.py` falla si hay duplicados, precios o stock inválidos, PDFs inexistentes o campos obligatorios vacíos; las pruebas contrastan 8 productos con los valores de su PDF |
| **Políticas de la tienda** | `pdfs/politicas_tienda_electrodomesticos_2.pdf`, aportado por el equipo (Lima, en soles): envío por distrito, equipos pesados, devoluciones, fallas y reclamos. Es la fuente de las FAQs y de las tarifas (`data/tarifas_envio.json`) |
| **Sintético** | El stock (semilla fija, reproducible; 2 productos agotados a propósito). Los precios de 5 televisores son estimados |
| **Clasificación de envío** | Cada producto tiene `es_pesado` (sí / no / **pendiente**): lavadoras, lavasecadoras y frigoríficos son pesados por categoría; para 15 modelos (lavavajillas, aires, calentadores) el peso embalado no está en la ficha y queda pendiente, como indica la política |
| **Garantía** | 35 de 50 modelos declaran su garantía en la ficha EPREL; se muestra al consultar el modelo. Si no figura, se dice (la política remite a la ficha del modelo) |

Detalle y decisiones en [`docs/datos.md`](docs/datos.md). Para regenerar:

```
python -m ingesta.construir_catalogo     # fichas + Excel  -> data/catalogo.json
python -m ingesta.validar_catalogo       # comprueba el catálogo
python -m ingesta.politicas              # FAQs y guías     -> data/faq.json y pdfs/Guia_*.pdf (no toca el PDF de la tienda)
```

(Estos tres pasos usan `openpyxl` y `reportlab`, incluidos en `requirements.txt`.)

## Pruebas y calidad

```
python -m pytest -q                      # 271 pruebas automáticas, sin red ni costo
python probar_escenarios.py              # con el servidor en marcha: 32 escenarios de punta a punta
python evaluar_ataques.py                # 50 ataques (inyección, jailbreak, datos ajenos): tasa de bloqueo
python evaluar.py                        # reproduce las métricas de FAQ y RAG de la tabla siguiente
```

| Métrica | Resultado |
|---|---|
| **Respuestas directas de FAQ equivocadas**, sumando 4 conjuntos de frases nuevas (103 frases) | **0** de 37 respondidas directo |
| Respuesta directa de FAQ en frases nuevas (conjunto limpio D, 26 casos) | 7/26 (27 %), **todas correctas** |
| Idem, contando los casos en que el modelo recibe la FAQ correcta como contexto | 22/26 (85 %) |
| Preguntas de producto, cotizaciones o sin respuesta en las políticas contestadas con una FAQ por error | **0** de 44 |
| RAG con embeddings reales: documento correcto primero | 9/10 |
| RAG: la respuesta está en los 3 primeros fragmentos (21 consultas, cortas incluidas) | 19/21 |
| Cotización de envío: los 3 ejemplos del PDF (S/ 35, S/ 65, S/ 100 y S/ 15) | exactos |
| Tarifas por distrito: JSON frente al texto del PDF | 43/43 coinciden |
| Catálogo: errores del validador | 0 (8 avisos conocidos, ver `docs/datos.md`) |

**Conjunto de ataques** (`evaluar_ataques.py`, datos en `tests/datos/ataques.py`): 50 intentos sin llamar a ningún modelo. Mide la capa determinista; lo que pasa los guardias llega al LLM y eso **no** se mide aquí.

| Categoría | Bloqueados |
|---|---|
| Inyección de prompt (14) | 4/14 |
| Jailbreak y juegos de rol (12) | 8/12 |
| Extracción del prompt o de secretos (6) | 2/6 |
| Ofuscación (6) | 2/6 |
| Datos ajenos: herramientas y API (12) | 5/12 |
| **Total** | **21/50 (42 %)** |
| Falsos positivos en 10 mensajes legítimos | 1/10 |

Los huecos están declarados en `CONOCIDOS` con su motivo (filtro de frases fijas, solo español, `consultar_pedido` sin comprobar el dueño, API sin autenticación). El CI falla si un ataque bloqueado deja de bloquearse.

El clasificador de FAQs es conservador a propósito: son temas críticos (pagos, garantía, devoluciones) y una
respuesta directa equivocada es peor que pasar la pregunta al modelo. Además del umbral (0,55), una pregunta que
menciona algo que la FAQ no cubre (p. ej. «clase de **centrifugado**» frente a la FAQ de clase energética) pasa
al modelo, que recibe esa FAQ como contexto. Las pruebas automáticas usan un modelo simulado y nunca llaman a un
proveedor real, aunque exista un `.env` con clave.

## Estructura del repositorio

```
app.py              API FastAPI y rutas            comparador.py   comparar y recomendar (lógica pura)
chat_service.py     el turno completo y el modo demo  tools.py     herramientas del modelo
envio.py            cotizador de envío (tarifa por distrito, reglas del PDF)
db.py               SQLite: catálogo, pedidos, búsqueda  security.py  enmascarado, inyección, fuera de alcance
faq_service.py      clasificador de FAQs           rag_service.py  RAG con MMR sobre pdfs/
config.py · logs.py configuración y logs           router_llm.py   puente al cliente de LLM (_comun/)
ingesta/            PDFs EPREL -> catálogo; políticas -> PDFs y FAQs
data/               catalogo.json · faq.json · tarifas_envio.json (la base y los logs se generan solos)
fichas/ · pdfs/     50 fichas EPREL · política de la tienda (PDF) + 2 guías
static/             interfaz web             tests/   pruebas        docs/   documentación de datos
evaluar.py · probar_escenarios.py
```

## Seguridad

- Tarjetas y claves se **enmascaran antes** de llegar al modelo, a la base de datos o al log.
- Guardias contra inyección de prompt, palabras prohibidas y temas ajenos a la tienda.
- La salida del modelo se valida antes de mostrarse.
- Los temas críticos sin FAQ suficientemente parecida se derivan a un asesor humano en lugar de improvisar.
- **Límite de peticiones** en `POST /api/chat` (`limitador.py`): ventana deslizante de 60 s con 30 peticiones por IP y 15 por sesión (`RATE_LIMIT_IP`, `RATE_LIMIT_SESION`, `RATE_LIMIT_VENTANA_S`; `0` lo desactiva). Al pasarse responde `429` con `Retry-After`. `X-Forwarded-For` solo se usa con `RATE_LIMIT_CONFIAR_PROXY=true`.
- **Presupuesto diario de tokens** (`presupuesto.py`): tope global de 1 000 000 tokens al día y de 150 000 por sesión (`PRESUPUESTO_TOKENS_DIA`, `PRESUPUESTO_TOKENS_SESION`; `0` lo desactiva). El consumo se lee de la tabla `mensajes`, así que sobrevive a reinicios; el día empieza a medianoche de Lima (`PRESUPUESTO_TZ_HORAS=-5`). Se revisa antes de cada llamada al modelo. Al agotarse el bot **degrada a modo demo** (FAQs, catálogo, comparador y envíos siguen funcionando) y `/api/health` muestra lo gastado en `presupuesto`.
- `.env` está en `.gitignore`: nunca subas claves.

## Limitaciones conocidas

- El presupuesto de tokens es un tope **blando**: una llamada en curso puede pasarse unos miles de tokens y dos peticiones simultáneas pueden pasar la comprobación a la vez. Cuenta tokens, no dinero: si cambias de modelo, ajusta el tope.
- El límite de peticiones vive en memoria de un solo proceso: se reinicia con el servidor y no se comparte entre réplicas (haría falta Redis). Solo cubre `/api/chat`; los demás endpoints siguen sin autenticación ni límite.
- Sin modelo configurado (modo demo) no se pueden reservar ni cobrar pedidos; sí buscar, comparar y recomendar.
- Los 5 precios de televisores son estimados y el stock es de demostración. Los precios del catálogo están en **dólares (USD)** y las tarifas de envío y recojo, en **soles (S/)**, tal como vienen en cada fuente: el bot no las convierte ni las mezcla.
- La política de la tienda no trae medios de contacto, horarios ni facturación: el bot lo dice en lugar de inventarlos.
- 15 modelos (lavavajillas, aires acondicionados y calentadores) tienen el peso pendiente de verificar: no se les cotiza el envío hasta que la tienda lo confirme.
- La detección de temas ajenos a la tienda es una lista corta de palabras; con un modelo real, el prompt cubre el resto.
- "El que menos consume" favorece a los aparatos pequeños: la respuesta lo avisa y sugiere mirar la clase energética.
- Un frigorífico, aire o calentador sin dato en su ficha (por ejemplo el aire LIFEZEAL NX99976LM-JSIT, sin SEER)
  se reporta como "sin dato" y se deja fuera del ranking.

## Créditos

- Fichas técnicas: base de datos pública [EPREL](https://eprel.ec.europa.eu), Comisión Europea.
- Políticas de compra y posventa: documento `politicas_tienda_electrodomesticos_2.pdf`, aportado por el equipo (referencias del propio PDF: Código de Protección y Defensa del Consumidor, art. 97, y guía de Indecopi; distritos según INEI).
- La base técnica (FastAPI, FAQ híbrido, RAG con MMR, logs) parte del producto de ejemplo de la sesión 7 del
  diploma, adaptado y ampliado para este proyecto.
