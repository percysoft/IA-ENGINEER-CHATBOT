# ElectroBot en Google Colab

`ElectroBot_Colab.ipynb` clona el repositorio, instala dependencias, corre las pruebas y levanta el bot con su interfaz web dentro del notebook.

## Cómo usarlo

1. Sube el notebook a [Google Colab](https://colab.research.google.com) (*Archivo → Subir cuaderno*) o ábrelo desde GitHub.
2. Ejecuta las celdas en orden (*Entorno de ejecución → Ejecutar todas*).
3. **Modo demo:** no necesitas nada más.
4. **Modo real (opcional):** en el icono 🔑 *Secretos* crea `LLM_API_KEY`, actívalo para este notebook y completa `PROVEEDOR` y `MODELO` en la celda 3.

## Seguridad de la clave

- La clave se lee de *Secretos* de Colab y vive solo en variables de entorno de esa sesión.
- No se escribe en ningún archivo ni en el notebook; no pegues claves en las celdas.
- Si guardas una copia del notebook en GitHub, comprueba antes que ninguna celda muestre la clave.

## Notas

- Las pruebas (`pytest`) nunca llaman a un proveedor real.
- La primera vez se descarga el modelo de embeddings (~200 MB); si falla, el RAG usa TF-IDF.
- `probar_escenarios.py` con modelo real consume tokens de tu clave (≈300 mil de entrada para los 32 escenarios).
- Si el repositorio es privado, `git clone` pedirá credenciales: hazlo público o clona con un token.
