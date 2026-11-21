# Datos de ElectroBot: fuente, volumen, limpieza y validación

Este documento alimenta la diapositiva de **Datos** y deja por escrito las decisiones tomadas.

## 1. Fuente

| Dato | Origen | Tipo |
|---|---|---|
| Especificaciones técnicas | 50 fichas PDF de la base oficial **EPREL** (etiquetado energético de la UE) | Real, público |
| Marca, modelo y precio | `Resumen_Productos.xlsx` (hoja `Catalogo_EPREL`), del equipo | Del equipo (45 productos) |
| Precio de 5 televisores | `ingesta/precios_complementarios.json` | **Estimado** por el equipo |
| Marco de garantía y desistimiento | Portal Your Europe (`fuentes_publicas/yourEurope_garantias.txt`) | Real, público |
| Stock | Generado con semilla fija (2026) | **Sintético** |
| Políticas de la tienda (envío, pagos, devoluciones…) y FAQs | `ingesta/politicas.py` | **Propias del proyecto** |

## 2. Volumen

- **50 productos**, 10 categorías, 5 modelos por categoría: lavadora, lavasecadora, lavavajillas, frigorífico,
  aire acondicionado, calentador de agua, televisor, tableta, teléfono y bombilla.
- Precios entre 3,99 y 2.890 USD. 45 vienen del Excel y 5 son estimados.
- 6 documentos PDF de políticas y guías (19 fragmentos para el RAG) y 12 FAQs con 11 a 17 variaciones cada una.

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

Resultado actual: **0 errores y 7 avisos**, que son datos reales de las fichas, no fallos del proceso:

- 5 avisos de precio estimado (las televisiones).
- 2 avisos de dimensiones: las lavadoras KOMFOTTEU declaran en su ficha alto 50 cm y fondo 85 cm.

Excepción documentada: el aire acondicionado portátil **LIFEZEAL NX99976LM-JSIT** no declara SEER ni clase
energética en su ficha; el validador lo permite solo para ese producto y el bot lo reporta como "sin dato".

`tests/test_ingesta.py` contrasta con el PDF los valores de 8 productos (lavadora SIGNATURE, lavavajillas Neff,
aire Mitsubishi, frigorífico de 1 785 mm, lavadora Kenwood, televisor Hisense, bombilla de tres temperaturas y
calentador de gas). **No se revisaron a mano los 50 productos**: el resto se apoya en el extractor, el validador
y los rangos de las reglas.

## 5. Decisiones abiertas (confirmar con el equipo)

1. **Moneda**: USD (columna del Excel) o EUR (las fichas son europeas).
2. **Precios de las 5 televisiones**: 119, 129, 139, 329 y 189 USD son una estimación orientativa.
3. **Tabletas, teléfonos y bombillas**: se mantienen como "hogar y tecnología" aunque no sean electrodomésticos
   clásicos.
4. **Fichas EPREL en el RAG**: no se indexan. Sus tablas salen desordenadas del PDF; la herramienta
   `ficha_producto` da los mismos datos con exactitud. El RAG se reserva para políticas y guías.

## 6. Qué no se pudo conseguir

- La API de EPREL para listar productos devolvió **403** a peticiones automáticas (acceso masivo con clave), y no se
  intentó saltar esa restricción. Ampliar el catálogo exigiría anotar a mano los números de registro de la web.
- EPREL no trae precios, así que cualquier producto nuevo necesitaría un precio inventado.
- No hay un conjunto público de FAQs de tiendas de electrodomésticos en español, ni reseñas en español adecuadas.
