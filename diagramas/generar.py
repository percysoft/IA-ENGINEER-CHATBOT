"""generar.py — convierte diagramas/fuentes/*.mmd (Mermaid) en imágenes PNG de alta resolución.

Es una herramienta de documentación: NO forma parte de la app ni de requirements.txt.

    pip install playwright            # usa el Chrome ya instalado, no descarga otro navegador
    python diagramas/generar.py             # todos los diagramas
    python diagramas/generar.py 03 05       # solo los que empiezan por 03 y 05

Cada .mmd lleva en su cabecera comentarios con sus metadatos:
    %% titulo: ...
    %% descripcion: ...
Necesita internet la primera vez (carga Mermaid desde jsDelivr, con versión fija).
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

AQUI = Path(__file__).resolve().parent
FUENTES = AQUI / "fuentes"
MERMAID_JS = "https://cdn.jsdelivr.net/npm/mermaid@10.9.1/dist/mermaid.min.js"
ESCALA = 2                       # píxeles por píxel CSS: imágenes nítidas al proyectarlas en una diapositiva

PAGINA = """<!doctype html><html lang="es"><head><meta charset="utf-8"><style>
  *{box-sizing:border-box} body{margin:0;background:#f1f5f9;font-family:-apple-system,"Segoe UI",Roboto,Arial,sans-serif}
  #tarjeta{display:inline-block;background:#fff;padding:0 0 22px;min-width:1100px}
  header{background:linear-gradient(135deg,#2f6fed,#6a4df0);color:#fff;padding:22px 34px}
  header h1{margin:0 0 4px;font-size:30px;letter-spacing:-.01em} header p{margin:0;font-size:17px;opacity:.92;max-width:1500px;line-height:1.4}
  #lienzo{padding:26px 34px 6px} #lienzo svg{max-width:none!important;height:auto}
  footer{padding:6px 34px 0;color:#64748b;font-size:14px;display:flex;justify-content:space-between}
</style></head><body><div id="tarjeta"><header><h1>%(titulo)s</h1><p>%(descripcion)s</p></header>
<div id="lienzo"></div><footer><span>ElectroBot · ElectroHogar — proyecto final del Diploma en Diseño e Implementación de Chatbots</span><span>%(archivo)s</span></footer></div></body></html>"""

CONFIG_MERMAID = """{
  startOnLoad:false, theme:'base', securityLevel:'loose',
  themeVariables:{ fontFamily:'Segoe UI, Roboto, Arial, sans-serif', fontSize:'17px',
    primaryColor:'#eef2ff', primaryBorderColor:'#6366f1', primaryTextColor:'#0f172a',
    lineColor:'#475569', secondaryColor:'#f0fdf4', tertiaryColor:'#f8fafc',
    edgeLabelBackground:'#ffffff', noteBkgColor:'#fef9c3', noteBorderColor:'#ca8a04', actorBkg:'#eef2ff', actorBorder:'#6366f1',
    signalColor:'#334155', labelBoxBkgColor:'#eef2ff', labelBoxBorderColor:'#6366f1' },
  flowchart:{ htmlLabels:true, curve:'basis', useMaxWidth:false, nodeSpacing:42, rankSpacing:58, padding:14 },
  sequence:{ useMaxWidth:false, mirrorActors:true, actorMargin:46, messageMargin:30, boxMargin:10, noteMargin:12, wrap:false },
  er:{ useMaxWidth:false, fontSize:15 }, state:{ useMaxWidth:false }, journey:{ useMaxWidth:false }
}"""


def metadatos(texto: str, nombre: str) -> dict[str, str]:
    def campo(clave: str, defecto: str) -> str:
        m = re.search(rf"^%%\s*{clave}:\s*(.+)$", texto, re.MULTILINE)
        return html.escape(m.group(1).strip()) if m else defecto
    return {"titulo": campo("titulo", nombre), "descripcion": campo("descripcion", ""), "archivo": nombre}


def main(filtros: list[str]) -> int:
    fuentes = sorted(p for p in FUENTES.glob("*.mmd") if not filtros or any(p.stem.startswith(f) for f in filtros))
    if not fuentes:
        print("No hay diagramas que coincidan.")
        return 1
    fallos = 0
    with sync_playwright() as p:
        navegador = p.chromium.launch(channel="chrome", headless=True)
        for ruta in fuentes:
            codigo = ruta.read_text(encoding="utf-8")
            pagina = navegador.new_page(viewport={"width": 1400, "height": 900}, device_scale_factor=ESCALA)
            errores: list[str] = []
            pagina.on("pageerror", lambda e: errores.append(str(e)))
            pagina.set_content(PAGINA % metadatos(codigo, ruta.name))
            pagina.add_script_tag(url=MERMAID_JS)
            pagina.evaluate(f"mermaid.initialize({CONFIG_MERMAID})")
            try:
                pagina.evaluate("""async (codigo) => {
                    const { svg } = await mermaid.render('diagrama', codigo);
                    document.getElementById('lienzo').innerHTML = svg;
                }""", codigo)
            except Exception as exc:                     # error de sintaxis de Mermaid
                print(f"  ✗ {ruta.name}: {str(exc).splitlines()[0][:160]}")
                fallos += 1
                pagina.close()
                continue
            ancho = pagina.evaluate("document.querySelector('#lienzo svg').getBoundingClientRect().width")
            pagina.set_viewport_size({"width": max(1400, int(ancho) + 90), "height": 900})
            pagina.wait_for_timeout(300)
            destino = AQUI / f"{ruta.stem}.png"
            pagina.locator("#tarjeta").screenshot(path=str(destino))
            print(f"  ✓ {destino.name}  ({destino.stat().st_size // 1024} KB)" + (f"  avisos: {errores}" if errores else ""))
            pagina.close()
        navegador.close()
    return 1 if fallos else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
