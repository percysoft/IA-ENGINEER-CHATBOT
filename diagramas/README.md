# Diagramas de ElectroBot

Imágenes PNG (2× de resolución, listas para diapositivas). El código fuente de cada una está en `fuentes/*.mmd` (Mermaid).

| # | Imagen | Qué muestra |
|---|--------|-------------|
| 01 | `01_arquitectura_general.png` | Componentes, datos y servicios externos; cada caja es un archivo real |
| 02 | `02_flujo_de_un_turno.png` | Las 5 etapas de un mensaje: redacción, guardias, clasificador, modelo, cierre |
| 02b | `02b_modelo_y_herramientas.png` | Bucle del modelo con herramientas (hasta 5 rondas) y modo demo |
| 03 | `03_secuencia_cotizar_envio.png` | Secuencia completa de una cotización de envío |
| 04 | `04_clasificador_de_mensajes.png` | Reglas que deciden FAQ, modelo o asesor humano |
| 05 | `05_pipeline_de_datos.png` | De los 50 PDF EPREL al catálogo validado |
| 06 | `06_modelo_de_datos.png` | Esquema SQLite (5 tablas) |
| 07 | `07_pipeline_rag.png` | Indexación y consulta de políticas y guías |
| 08 | `08_cotizacion_de_envio.png` | Árbol de decisión de la tarifa, con los ejemplos del PDF |
| 09 | `09_herramientas_del_modelo.png` | Las 12 herramientas y qué datos tocan |
| 10 | `10_seguridad_por_capas.png` | Amenazas y defensa de cada una |
| 11 | `11_estados_del_pedido.png` | Ciclo de vida: reservado → pagado / cancelado |
| 12 | `12_pruebas_y_calidad.png` | Estrategia de pruebas y métricas medidas |
| 13 | `13_despliegue_y_configuracion.png` | Ejecución local, `.env`, modos demo y real |
| 14 | `14_mapa_de_la_interfaz.png` | Partes de la interfaz web y sus conexiones |

## Regenerar

Herramienta de documentación; no forma parte de la app ni de `requirements.txt`.

```bash
pip install playwright            # usa el Chrome ya instalado
python diagramas/generar.py        # todos
python diagramas/generar.py 03 05  # solo algunos
```

Necesita internet la primera vez (Mermaid 10.9.1 desde jsDelivr).

## Visor interactivo

Abre `index.html` con doble clic (sin servidor ni internet): galería por categorías, búsqueda, zoom con la rueda, arrastrar para mover, pantalla completa (`F`), flechas `←` `→` para cambiar de diagrama, enlaces a diagramas relacionados, archivos del repositorio que ilustra cada uno y descarga del PNG.
