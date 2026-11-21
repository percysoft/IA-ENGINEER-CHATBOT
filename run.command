#!/bin/bash
# ===========================================================================
# ElectroBot: chatbot de ElectroHogar (FAQs + herramientas + RAG + logs).
# Deja TODO configurado y NO arranca el servidor salvo que se lo pidas.
# Doble clic desde Finder. Si macOS no lo abre:
#     chmod +x run.command
# Si Gatekeeper lo bloquea: clic derecho > Abrir.
#
# Uso:
#     ./run.command              configura el entorno y sale
#     ./run.command --iniciar    arranca el servidor en http://127.0.0.1:8032
#     ./run.command --logs       muestra el log del turno (data/logs/eventos.jsonl)
#     ./run.command --check      diagnóstico rápido, sin instalar nada
#     ./run.command --reparar    borra el .venv y lo recrea desde cero
#     ./run.command --diag       informe completo en diagnostico.txt
#     ./run.command --offline    instala desde la carpeta wheels/ (sin internet)
#
# Todo lo que pasa queda en run.log.
# ===========================================================================

cd "$(dirname "$0")" || { echo "ERROR: no se pudo entrar a la carpeta del proyecto."; exit 1; }

SESION="7"
PUERTO="8032"
LOG="$PWD/run.log"
DIAG="$PWD/diagnostico.txt"
PY_VERSION="3.12"
IMPORTS="fastapi, uvicorn, pydantic, dotenv, sklearn, pypdf, spacy, sentence_transformers, torch, numpy, httpx, pytest"
MODELO_PROBE="0"

# Aísla el script de configuraciones globales que suelen romper los entornos.
unset PYTHONHOME PYTHONPATH VIRTUAL_ENV
export PYTHONNOUSERSITE=1
export PIP_USER=0
export PIP_DISABLE_PIP_VERSION_CHECK=1
export PYTHONUTF8=1
export USE_TF=0
export TRANSFORMERS_NO_TF=1
SOLO_VERIFICAR=""
SOLO_INSTALAR=""
FORZAR_REPARAR=""
MODO_DIAG=""
MODO_OFFLINE=""
MODO_INICIAR=""
MODO_LOGS=""
MODO_FLAG=""
case "${1:-}" in
    --check)    SOLO_VERIFICAR=1; MODO_FLAG=1 ;;
    --instalar) SOLO_INSTALAR=1;  MODO_FLAG=1 ;;
    --reparar)  FORZAR_REPARAR=1 ;;
    --diag)     MODO_DIAG=1;      MODO_FLAG=1 ;;
    --offline)  MODO_OFFLINE=1 ;;
    --iniciar)  MODO_INICIAR=1 ;;
    --logs)     MODO_LOGS=1 ;;
    --instalar) SOLO_INSTALAR=1; MODO_FLAG=1 ;;
esac

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG"; }
log "===== inicio: ElectroBot ====="
log "carpeta: $PWD"

# Todo lo que sigue se duplica en run.log (si tee está disponible).
if command -v tee >/dev/null 2>&1; then
    exec > >(tee -a "$LOG") 2>&1
fi

# Homebrew y uv pueden no estar en el PATH de una ventana abierta con doble clic.
BREW="$(command -v brew 2>/dev/null)"
[ -z "$BREW" ] && for ruta in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    [ -x "$ruta" ] && { BREW="$ruta"; break; }
done
UV="$(command -v uv 2>/dev/null)"
[ -z "$UV" ] && for ruta in "$HOME/.local/bin/uv" /opt/homebrew/bin/uv /usr/local/bin/uv; do
    [ -x "$ruta" ] && { UV="$ruta"; break; }
done

pausar_error() {
    if [ -z "$MODO_FLAG" ] && [ -t 0 ]; then
        echo
        printf "Presiona Enter para cerrar..."
        read -r _
    fi
}

# --- Comprobaciones del equipo ---------------------------------------------
hay_red() {
    command -v curl >/dev/null 2>&1 || return 1
    curl -s -I --max-time 8 https://pypi.org/simple/ >/dev/null 2>&1
}
espacio_mb() {
    df -Pk . 2>/dev/null | awk 'NR==2 {print int($4/1024)}'
}
revisar_espacio() {
    local libre
    libre="$(espacio_mb)"
    [ -n "$libre" ] || return 0
    if [ "$libre" -lt 2500 ]; then
        echo
        echo "AVISO: solo quedan $libre MB libres en el disco."
        echo "Este proyecto necesita unos 2.5 GB. Libera espacio antes de continuar."
        log "AVISO: espacio libre bajo ($libre MB)"
    fi
}
revisar_gatekeeper() {
    [ -n "$(xattr -p com.apple.quarantine "$0" 2>/dev/null)" ] || return 0
    echo
    echo "AVISO: macOS marco este archivo como descargado de internet."
    echo "Si no se abre con doble clic, ejecuta en Terminal:"
    echo "    xattr -d com.apple.quarantine \"$0\""
}

revisar_espacio
revisar_gatekeeper
if hay_red; then HAY_RED=1; else HAY_RED=""; log "sin red hacia pypi.org"; fi

probar_python() {
    local ruta="$1"
    [ -n "$ruta" ] || return 1
    [ -x "$ruta" ] || return 1
    "$ruta" -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)' >/dev/null 2>&1 || return 1
    PY_EXE="$ruta"
    return 0
}

# Busca 3.12: PATH -> uv -> Homebrew -> rutas típicas -> pyenv -> instalación.
buscar_python() {
    local candidato ruta prefijo respuesta
    PY_EXE=""

    for candidato in "python$PY_VERSION" "python3" "python"; do
        ruta="$(command -v "$candidato" 2>/dev/null)"
        if probar_python "$ruta"; then return 0; fi
    done

    if [ -n "$UV" ]; then
        ruta="$("$UV" python find --system "$PY_VERSION" 2>/dev/null)"
        if probar_python "$ruta"; then return 0; fi
        if [ -z "$MODO_FLAG" ]; then
            echo "No se encontró Python $PY_VERSION. Instalando con uv..."
            log "instalando python con uv"
            "$UV" python install "$PY_VERSION"
            ruta="$("$UV" python find --system "$PY_VERSION" 2>/dev/null)"
            if probar_python "$ruta"; then return 0; fi
        fi
    fi

    for ruta in \
        "/opt/homebrew/bin/python$PY_VERSION" \
        "/usr/local/bin/python$PY_VERSION" \
        "/opt/homebrew/opt/python@$PY_VERSION/bin/python$PY_VERSION" \
        "/usr/local/opt/python@$PY_VERSION/bin/python$PY_VERSION" \
        "/Library/Frameworks/Python.framework/Versions/$PY_VERSION/bin/python$PY_VERSION" \
        "$HOME/.local/bin/python$PY_VERSION"
    do
        if probar_python "$ruta"; then return 0; fi
    done

    for ruta in "$HOME"/.pyenv/versions/"$PY_VERSION"*/bin/python; do
        [ -e "$ruta" ] || continue
        if probar_python "$ruta"; then return 0; fi
    done

    # Homebrew o uv pueden instalarlo sin permisos de administrador.
    if [ -n "$BREW" ] && [ -z "$MODO_FLAG" ]; then
        echo "No se encontró Python $PY_VERSION. Instalando con Homebrew..."
        log "instalando python con homebrew"
        "$BREW" install "python@$PY_VERSION"
        prefijo="$("$BREW" --prefix "python@$PY_VERSION" 2>/dev/null)"
        if [ -n "$prefijo" ]; then
            if probar_python "$prefijo/bin/python$PY_VERSION"; then return 0; fi
            if probar_python "$prefijo/bin/python3"; then return 0; fi
        fi
    fi

    # Último recurso: instalar uv con el script oficial (sin sudo).
    if [ -z "$MODO_FLAG" ] && [ -n "$HAY_RED" ] && [ -t 0 ]; then
        echo
        printf "No se encontró Python %s. ¿Instalar uv para conseguirlo? [s/N] " "$PY_VERSION"
        read -r respuesta
        case "$respuesta" in
            s|S|si|SI|sí|SÍ)
                log "instalando uv desde astral.sh"
                curl -LsSf https://astral.sh/uv/install.sh | sh
                UV="$HOME/.local/bin/uv"
                if [ -x "$UV" ]; then
                    "$UV" python install "$PY_VERSION"
                    ruta="$("$UV" python find --system "$PY_VERSION" 2>/dev/null)"
                    if probar_python "$ruta"; then return 0; fi
                fi
                ;;
        esac
    fi

    PY_EXE=""
    return 1
}

sin_python() {
    echo
    echo "ERROR: no se encontró Python $PY_VERSION en este equipo."
    echo
    echo "Opciones:"
    echo "  1. Ejecutar ./run.command otra vez: intenta instalarlo con uv o Homebrew."
    echo "  2. Instalarlo a mano: https://www.python.org/downloads/macos/"
    if [ -n "$BREW" ]; then
        echo "  3. Con Homebrew:  brew install python@$PY_VERSION"
    else
        echo "  3. Con Homebrew:  https://brew.sh  (luego: brew install python@$PY_VERSION)"
    fi
    echo "  4. Con uv:        uv python install $PY_VERSION"
    echo "  5. Si solo hay Python 3.9/3.10/3.13, no sirve: el proyecto exige 3.12."
    echo
    echo "Diagnóstico para el equipo:  ./run.command --diag"
    log "ERROR: no hay python $PY_VERSION"
    pausar_error
    exit 1
}

version_incorrecta() {
    echo
    echo "ERROR: se encontró \"$PY_EXE\", pero no es Python $PY_VERSION."
    log "ERROR: versión incorrecta $PY_EXE"
    pausar_error
    exit 1
}

error_venv() {
    echo
    echo "ERROR: no se pudo crear el entorno virtual con \"$PY_EXE\"."
    echo "Prueba: mover la carpeta a ~/proyectos y ./run.command --reparar"
    log "ERROR: fallo la creación del .venv"
    pausar_error
    exit 1
}

error_deps() {
    echo
    echo "ERROR: no se pudieron instalar las dependencias."
    echo "Causas habituales: sin internet, proxy/firewall, poco espacio en disco."
    echo "Detalle técnico en: $LOG"
    echo "Sin internet: pide al equipo la carpeta wheels/ y ejecuta ./run.command --offline"
    log "ERROR: fallo pip tras dos intentos"
    pausar_error
    exit 1
}

apartar_venv() {
    [ -d ".venv" ] || return 0
    rm -rf ".venv-roto" 2>/dev/null
    if ! mv ".venv" ".venv-roto"; then
        echo
        echo "ERROR: no se pudo mover .venv. Cierra JupyterLab y vuelve a intentarlo."
        log "ERROR: no se pudo mover .venv"
        pausar_error
        return 1
    fi
    log ".venv anterior movido a .venv-roto"
    return 0
}

venv_sano() {
    [ -x ".venv/bin/python" ] || return 1
    ".venv/bin/python" -c 'import sys' >/dev/null 2>&1 || return 1
    if ! ".venv/bin/python" -m pip --version >/dev/null 2>&1; then
        ".venv/bin/python" -m ensurepip --upgrade >/dev/null 2>&1
        ".venv/bin/python" -m pip --version >/dev/null 2>&1 || return 1
    fi
    return 0
}

revisar_venv() {
    [ -d ".venv" ] || return 0
    if [ ! -e ".venv/bin/python" ]; then
        echo
        echo "AVISO: .venv existe pero no tiene bin/python (¿se copió de Windows?). Se recrea."
        apartar_venv || return 1
        return 0
    fi
    if ! ".venv/bin/python" -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)' >/dev/null 2>&1; then
        echo
        echo "AVISO: .venv existe pero no usa Python $PY_VERSION. Se recrea."
        apartar_venv || return 1
        return 0
    fi
    if ! venv_sano; then
        echo
        echo "AVISO: el entorno virtual existente está roto. Se recrea."
        apartar_venv || return 1
    fi
    return 0
}

crear_venv() {
    echo "Creando entorno virtual con Python $PY_VERSION..."
    "$PY_EXE" -m venv .venv || error_venv
    [ -x ".venv/bin/python" ] || error_venv
    if ! ".venv/bin/python" -m pip --version >/dev/null 2>&1; then
        ".venv/bin/python" -m ensurepip --upgrade >/dev/null 2>&1
    fi
    ".venv/bin/python" -m pip install --upgrade pip >/dev/null 2>&1
}

instalar_dependencias() {
    if [ -n "$MODO_OFFLINE" ]; then
        if [ ! -d "wheels" ]; then
            echo
            echo "ERROR: modo offline y no existe la carpeta wheels/"
            echo "Copia ahí los paquetes (pip download -r requirements.txt -d wheels)"
            log "ERROR: --offline sin carpeta wheels"
            exit 1
        fi
        echo "Instalando desde wheels/ (sin internet)..."
        ".venv/bin/python" -m pip install --no-index --find-links "$PWD/wheels" -r requirements.txt
        return $?
    fi
    if [ -z "$HAY_RED" ]; then
        echo
        echo "AVISO: no se pudo comprobar internet. Se intentará igual."
        echo "Si falla, prueba:  ./run.command --offline   (requiere carpeta wheels/)"
    fi
    if [ -n "${DMC_PIP_INDEX:-}" ]; then
        echo "Usando índice de paquetes: $DMC_PIP_INDEX"
        ".venv/bin/python" -m pip install --index-url "$DMC_PIP_INDEX" -r requirements.txt --timeout 60 --retries 3 && return 0
    else
        ".venv/bin/python" -m pip install -r requirements.txt --timeout 60 --retries 3 && return 0
    fi
    echo
    echo "Primer intento fallido. Reintentando sin caché..."
    if [ -n "${DMC_PIP_INDEX:-}" ]; then
        ".venv/bin/python" -m pip install --index-url "$DMC_PIP_INDEX" --no-cache-dir -r requirements.txt --timeout 60 --retries 2 && return 0
    else
        ".venv/bin/python" -m pip install --no-cache-dir -r requirements.txt --timeout 60 --retries 2 && return 0
    fi
    return 1
}

verificar_modelo() {
    [ "$MODELO_PROBE" = "1" ] || return 0
    echo
    echo "Verificando el modelo de embeddings..."
    if HF_HUB_OFFLINE=1 ".venv/bin/python" -c "import os; os.environ['USE_TF']='0'; os.environ['TRANSFORMERS_NO_TF']='1'; os.environ['HF_HUB_OFFLINE']='1'; from embeddings import EmbeddingModel; m=EmbeddingModel(); v=m.embed_text('prueba'); print('  modelo listo:', m.model_name, 'dim', len(v))" >/dev/null 2>&1; then
        return 0
    fi
    if [ -z "$SOLO_INSTALAR" ]; then
        echo "  AVISO: el modelo de embeddings aún no está descargado."
        echo "  La primera celda del cuaderno lo descargará y tardará varios minutos."
        echo "  Para dejarlo listo ahora:  ./run.command --instalar"
        log "modelo de embeddings no descargado"
        return 0
    fi
    echo "  Descargando el modelo (unos 470 MB, puede tardar varios minutos)..."
    if ".venv/bin/python" -c "import os; os.environ['USE_TF']='0'; os.environ['TRANSFORMERS_NO_TF']='1'; os.environ['HF_HUB_OFFLINE']='1'; from embeddings import EmbeddingModel; m=EmbeddingModel(); v=m.embed_text('prueba'); print('  modelo listo:', m.model_name, 'dim', len(v))"; then
        log "modelo de embeddings listo"
    else
        echo "  AVISO: no se pudo descargar el modelo ahora."
        echo "  Comprueba la conexión: la primera celda del cuaderno lo intentará otra vez."
        log "no se pudo descargar el modelo"
    fi
    return 0
}

diagnostico() {
    {
        echo "============================================================"
        echo " DIAGNÓSTICO - ElectroBot"
        echo "============================================================"
        echo "Fecha:       $(date)"
        echo "Carpeta:     $PWD"
        sw_vers 2>/dev/null
        echo "Arquitectura: $(uname -m)"
        echo "CPU:          $(sysctl -n machdep.cpu.brand_string 2>/dev/null)"
        echo
        echo "--- Últimas líneas del log ---"
        tail -20 "$LOG" 2>/dev/null || echo "(sin log todavía)"
        echo
        echo "--- Red ---"
        if hay_red; then echo "pypi.org: accesible"; else echo "pypi.org: NO accesible (sin internet, proxy o firewall)"; fi
        echo "HTTP_PROXY=${HTTP_PROXY:-}"
        echo "HTTPS_PROXY=${HTTPS_PROXY:-}"
        echo "PIP_INDEX_URL=${PIP_INDEX_URL:-}"
        echo
        echo "--- Espacio en disco ---"
        df -h . 2>/dev/null
        echo
        echo "--- Pythons encontrados ---"
        for candidato in python3.12 python3 python; do
            ruta="$(command -v "$candidato" 2>/dev/null)"
            [ -n "$ruta" ] && echo "  $candidato -> $ruta ($("$ruta" -V 2>&1))"
        done
        if [ -n "$UV" ]; then echo "  uv: $("$UV" python list --only-installed 2>/dev/null | head -5)"; fi
        if [ -n "$BREW" ]; then echo "  brew: $("$BREW" --version 2>/dev/null | head -1)"; fi
        echo
        echo "--- Entorno virtual del proyecto ---"
        if [ -x ".venv/bin/python" ]; then
            echo "  .venv: $(".venv/bin/python" -V 2>&1)"
            ".venv/bin/python" -c "import $IMPORTS; print('  dependencias: OK')" 2>/dev/null || echo "  dependencias: FALTAN o ROTAS"
            ".venv/bin/python" -m pip list 2>/dev/null | head -40
        else
            echo "  .venv: no existe"
        fi
        echo
        echo "--- Configuración de pip ---"
        ".venv/bin/python" -m pip config list 2>/dev/null
        echo
        echo "============================================================"
        echo " Fin del informe"
        echo "============================================================"
    } > "$DIAG" 2>&1
    cat "$DIAG"
    echo
    echo "Informe guardado en: $DIAG"
    echo "Envía ese archivo al equipo si algo no funciona."
}

# ---------------------------------------------------------------------------
# Programa principal
# ---------------------------------------------------------------------------
if [ -n "$MODO_DIAG" ]; then
    diagnostico
    exit 0
fi

if [ -n "$FORZAR_REPARAR" ]; then
    echo
    echo "Modo reparar: se eliminará el entorno virtual actual."
    apartar_venv || { pausar_error; exit 1; }
fi

buscar_python
if [ -z "$PY_EXE" ]; then
    sin_python
fi
if ! "$PY_EXE" -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)' >/dev/null 2>&1; then
    version_incorrecta
fi
log "python: $PY_EXE"

if [ -n "$SOLO_VERIFICAR" ]; then
    echo "Python $PY_VERSION encontrado:"
    "$PY_EXE" --version
    echo "  $PY_EXE"
    if venv_sano; then echo ".venv: OK ($(".venv/bin/python" -V 2>&1))"; else echo ".venv: no existe o está roto, se arreglará al arrancar"; fi
    echo
    if [ -n "$HAY_RED" ]; then echo "Red: OK hacia pypi.org"; else echo "Red: no se pudo comprobar pypi.org"; fi
    echo "Espacio libre: $(espacio_mb) MB"
    echo "Log: $LOG"
    exit 0
fi

revisar_venv || { pausar_error; exit 1; }
[ -x ".venv/bin/python" ] || crear_venv

export JUPYTER_PATH="$PWD/.venv/share/jupyter${JUPYTER_PATH:+:$JUPYTER_PATH}"
export PATH="$PWD/.venv/bin:$PATH"
mkdir -p "$JUPYTER_RUNTIME_DIR" "$IPYTHONDIR" 2>/dev/null

if ! ".venv/bin/python" -c "import $IMPORTS" >/dev/null 2>&1; then
    instalar_dependencias || error_deps
    ".venv/bin/python" -c "import $IMPORTS" >/dev/null 2>&1 || error_deps
fi

if [ ! -e ".env" ] && [ -e ".env.example" ]; then
    cp ".env.example" ".env" && echo "Se creó .env a partir de .env.example."
    log ".env creado desde .env.example"
fi

verificar_modelo

if [ -n "$SOLO_INSTALAR" ]; then
    echo
    echo "Entorno listo. Para arrancar el servicio:  ./run.command --iniciar"
    log "instalación completada"
    exit 0
fi

if [ -n "$MODO_LOGS" ]; then
    if [ ! -f "data/logs/eventos.jsonl" ]; then
        echo "Todavía no hay log: arranca el servicio con  ./run.command --iniciar"
        echo "y conversa un turno; después vuelve a ejecutar  ./run.command --logs"
        exit 0
    fi
    echo "--- últimas 40 líneas de data/logs/eventos.jsonl ---"
    tail -40 "data/logs/eventos.jsonl"
    echo
    echo "Archivo completo: data/logs/eventos.jsonl (una línea JSON por evento)"
    exit 0
fi

if [ -z "$MODO_INICIAR" ]; then
    echo
    echo "Entorno listo. Para arrancar el chatbot:"
    echo
    echo "   ./run.command --iniciar"
    echo
    echo "Y abrir en el navegador:  http://127.0.0.1:8032   (docs: /docs)"
    echo "Con tu propia terminal:   .venv/bin/python -m uvicorn app:app --port 8032"
    echo
    exit 0
fi

echo
echo "Arrancando  [Python $PY_VERSION]"
echo "Ctrl+C para detener."
echo
open "http://127.0.0.1:$PUERTO" 2>/dev/null || true
".venv/bin/python" -m uvicorn app:app --port "$PUERTO"
CODIGO=$?
if [ "$CODIGO" -ne 0 ] && [ "$CODIGO" -ne 130 ]; then
    echo
    echo "El servidor terminó con código $CODIGO. Revisa el mensaje de arriba."
    echo "Diagnóstico completo:  ./run.command --diag"
    pausar_error
fi
log "fin: código $CODIGO"
exit "$CODIGO"
