# Datos de ElectroBot: fuente, volumen, limpieza y validación

Este documento alimenta la diapositiva de **Datos** y deja por escrito las decisiones tomadas.

## 1. Fuente

| Dato | Origen | Tipo |
|---|---|---|
| Especificaciones técnicas | 50 fichas PDF de la base oficial **EPREL** (etiquetado energético de la UE) | Real, público |
| Marca, modelo y precio | `Resumen_Productos.xlsx` (hoja `Catalogo_EPREL`), del equipo | Del equipo (45 productos) |
| Precio de 5 televisores | `ingesta/precios_complementarios.json` | **Estimado** por el equipo |
| Políticas de compra y posventa | `pdfs/politicas_tienda_electrodomesticos_2.pdf` (Lima, en soles), aportado por el equipo | **Del equipo** (tienda ficticia) |
| Tarifas de envío por distrito | `data/tarifas_envio.json`, copiadas del PDF (43 distritos, 7 tarifas) | Del equipo; una prueba las compara con el PDF |
| Garantía por modelo | La que declara cada ficha EPREL (35 de 50 modelos) | Real, público |
| Stock | Generado con semilla fija (2026) | **Sintético** |
| FAQs (17) y 2 guías (etiqueta energética y compra) | `ingesta/politicas.py`; las FAQs salen del PDF de la tienda | Propias del proyecto |
| Clasificación pesado/ligero de cada producto | Regla del PDF (categorías siempre pesadas); peso pendiente para 15 modelos | Mixto |

## 2. Volumen

- **50 productos**, 10 categorías, 5 modelos por categoría: lavadora, lavasecadora, lavavajillas, frigorífico,
  aire acondicionado, calentador de agua, televisor, tableta, teléfono y bombilla.
- Precios entre 3,99 y 2.890 USD. 45 vienen del Excel y 5 son estimados.
- 3 documentos PDF para el RAG (política de la tienda y 2 guías; 32 fragmentos) y 17 FAQs con 8 a 16 variaciones cada una.

## 3. Por qué hizo falta limpiar

Cada categoría sigue un **reglamento europeo distinto**, con campos y tablas distintos. El texto del PDF llega
partido por guiones y saltos de línea. Problemas reales encontrados y cómo se resolvieron:

| Problema | Solución |
|---|---|
| Palabras partidas ("Profun-\ndidad") | Se unen los guiones de fin de línea antes de buscar |
| Números con espacio de miles ("1 785", "3 840 x 2 160") | Parser de números en formato español |
| Medidas en milímetros bajo el rótulo "cm" (lavadora Kenwood: 845/595/595) | Si el valor supera 250 se pasa de mm a cm |
| Valores múltiples ("3 000 o 4 000 o 6 000" K) | Se guardan como lista |
| Calentador de gas con 11 kWh eléctricos **y** 6 GJ de combustible | Se extrae el combustible y se suma convertido a kWh (1 GJ = 277,78 kWh) al comparar |
| Razón social larga ("Shenzhen Viwoods Technology & Design Co., Ltd.") y marca repetida en el modelo ("Cucinoro Cucinoro…") | Nombre comercial corto y sin duplicados |
| 5 televisiones con PDF pero sin precio en el Excel | Precios estimados en un archivo aparte, marcados `estimado_equipo` |
| Hojas del Excel que dicen `$` y `€` | Se tomó USD, la moneda de la columna de datos |

## 4. Validación

`python -m ingesta.validar_catalogo` revisa: estructura, códigos únicos (propios y EPREL), precio > 0, stock ≥ 0,
que cada `ficha_pdf` exista, que haya clase energética y que no falten los campos obligatorios de cada
categoría. Falla con código 1 si algo está roto.

Resultado actual: **0 errores y 8 avisos**, que son datos reales o pendientes, no fallos del proceso:

- 5 avisos de precio estimado (las televisiones).
- 2 avisos de dimensiones: las lavadoras KOMFOTTEU declaran en su ficha alto 50 cm y fondo 85 cm.
- 1 aviso: 15 productos con `es_pesado` pendiente (lavavajillas, aires y calentadores): su peso embalado no está en la ficha EPREL.

Excepción documentada: el aire acondicionado portátil **LIFEZEAL NX99976LM-JSIT** no declara SEER ni clase
energética en su ficha; el validador lo permite solo para ese producto y el bot lo reporta como "sin dato".

`tests/test_ingesta.py` contrasta con el PDF los valores de 8 productos (lavadora SIGNATURE, lavavajillas Neff,
aire Mitsubishi, frigorífico de 1 785 mm, lavadora Kenwood, televisor Hisense, bombilla de tres temperaturas y
calentador de gas). **No se revisaron a mano los 50 productos**: el resto se apoya en el extractor, el validador
y los rangos de las reglas.

## 5. Decisiones abiertas (confirmar con el equipo)

1. **Moneda**: el catálogo está en USD (columna del Excel) pero la política de la tienda cobra el envío en **soles (S/)**. El bot las mantiene separadas y no las convierte. Conviene decidir una sola moneda (la política sugiere soles).
2. **Precios de las 5 televisiones**: 119, 129, 139, 329 y 189 USD son una estimación orientativa.
3. **Tabletas, teléfonos y bombillas**: se mantienen como "hogar y tecnología" aunque no sean electrodomésticos
   clásicos.
4. **Peso de los equipos**: la política clasifica como pesado todo lo de 25 kg o más, y el peso embalado no figura en las fichas EPREL. Hasta que se cargue, 15 modelos (lavavajillas, aires acondicionados, calentadores) quedan con `es_pesado = NULL` y no se les cotiza el envío (la política prevé justamente ese caso). Los televisores se marcaron ligeros por estimación.
5. **Lo que el PDF no dice**: medios de contacto de Atención al Cliente, horarios, facturación y medios de pago. El bot lo reconoce; si se completan en el PDF, hay que regenerar las FAQs.
6. **Fichas EPREL en el RAG**: no se indexan. Sus tablas salen desordenadas del PDF; la herramienta
   `ficha_producto` da los mismos datos con exactitud. El RAG se reserva para políticas y guías.

## 6. Qué no se pudo conseguir

- La API de EPREL para listar productos devolvió **403** a peticiones automáticas (acceso masivo con clave), y no se
  intentó saltar esa restricción. Ampliar el catálogo exigiría anotar a mano los números de registro de la web.
- EPREL no trae precios, así que cualquier producto nuevo necesitaría un precio inventado.
- No hay un conjunto público de FAQs de tiendas de electrodomésticos en español, ni reseñas en español adecuadas.
