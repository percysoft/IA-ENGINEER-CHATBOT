"""El router de LLM debe tolerar modelos que rechazan `temperature` (varios modelos nuevos lo hacen)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "_comun"))
import llm_router  # noqa: E402

ERROR_TEMPERATURE = {"type": "error", "error": {"type": "invalid_request_error",
                                                "message": "`temperature` is deprecated for this model."}}
EXITO = {"model": "modelo-de-prueba", "content": [{"type": "text", "text": "listo"}],
         "usage": {"input_tokens": 3, "output_tokens": 1}}


def _router_anthropic(monkeypatch, rechaza_temperatura: bool):
    """Router con un endpoint tipo Anthropic y un POST falso que registra los cuerpos enviados."""
    enviados: list[dict] = []

    def post_falso(url, cuerpo, cabeceras, timeout):
        enviados.append(dict(cuerpo))
        if rechaza_temperatura and "temperature" in cuerpo:
            return 400, ERROR_TEMPERATURE
        return 200, EXITO

    monkeypatch.setattr(llm_router, "_http_post", post_falso)
    ruta = llm_router.Router(endpoints=[llm_router.Endpoint(
        base_url="https://api.anthropic.com", api_key="clave-de-prueba", modelo="modelo-de-prueba",
        familia="anthropic")])
    return ruta, enviados


def test_si_el_modelo_rechaza_temperature_reintenta_sin_ella(monkeypatch):
    ruta, enviados = _router_anthropic(monkeypatch, rechaza_temperatura=True)
    resp = ruta.chat([{"role": "user", "content": "hola"}], temperature=0.3, max_tokens=20)
    assert resp.texto == "listo"
    assert "temperature" in enviados[0] and "temperature" not in enviados[1]     # 1.º con, 2.º sin
    assert ruta._sin_temperatura == {"principal"}


def test_una_vez_detectado_ya_no_se_vuelve_a_enviar(monkeypatch):
    ruta, enviados = _router_anthropic(monkeypatch, rechaza_temperatura=True)
    ruta.chat([{"role": "user", "content": "uno"}], temperature=0.3, max_tokens=20)
    antes = len(enviados)
    ruta.chat([{"role": "user", "content": "dos"}], temperature=0.3, max_tokens=20)
    assert len(enviados) == antes + 1                    # una sola petición: sin reintento
    assert "temperature" not in enviados[-1]


def test_si_el_modelo_acepta_temperature_se_sigue_enviando(monkeypatch):
    ruta, enviados = _router_anthropic(monkeypatch, rechaza_temperatura=False)
    ruta.chat([{"role": "user", "content": "hola"}], temperature=0.3, max_tokens=20)
    assert len(enviados) == 1 and enviados[0]["temperature"] == 0.3
    assert ruta._sin_temperatura == set()


def test_otros_errores_400_no_se_confunden_con_temperature(monkeypatch):
    def post_falso(url, cuerpo, cabeceras, timeout):
        return 400, {"type": "error", "error": {"message": "max_tokens is too large"}}

    monkeypatch.setattr(llm_router, "_http_post", post_falso)
    ruta = llm_router.Router(endpoints=[llm_router.Endpoint(
        base_url="https://api.anthropic.com", api_key="x", modelo="m", familia="anthropic")])
    try:
        ruta.chat([{"role": "user", "content": "hola"}], max_tokens=20)
    except llm_router.SinProveedores:
        pass
    else:                                                  # pragma: no cover
        raise AssertionError("debía fallar")
    assert ruta._sin_temperatura == set()


# ---------------------------------- historial de herramientas -> formato de Anthropic
HISTORIAL = [
    {"role": "user", "content": "lavadoras de menos de 400"},
    {"role": "assistant", "content": "", "tool_calls": [
        {"id": "toolu_1", "type": "function",
         "function": {"name": "buscar_productos", "arguments": '{"categoria": "lavadora", "precio_max": 400}'}},
        {"id": "toolu_2", "type": "function", "function": {"name": "consultar_stock", "arguments": '{"codigo": "X"}'}}]},
    {"role": "tool", "tool_call_id": "toolu_1", "name": "buscar_productos", "content": '{"encontrados": 1}'},
    {"role": "tool", "tool_call_id": "toolu_2", "name": "consultar_stock", "content": '{"stock": 3}'},
]


def test_el_rol_tool_se_traduce_a_bloques_tool_use_y_tool_result():
    salida = llm_router._mensajes_anthropic(HISTORIAL, estructurado=True)
    assert [m["role"] for m in salida] == ["user", "assistant", "user"]       # nunca "tool"
    usos = [b for b in salida[1]["content"] if b["type"] == "tool_use"]
    assert [u["id"] for u in usos] == ["toolu_1", "toolu_2"]
    assert usos[0]["input"] == {"categoria": "lavadora", "precio_max": 400}   # argumentos ya como objeto
    resultados = salida[2]["content"]                                          # los dos en UN mensaje
    assert [r["tool_use_id"] for r in resultados] == ["toolu_1", "toolu_2"]
    assert all(r["type"] == "tool_result" for r in resultados)


def test_sin_herramientas_declaradas_se_aplana_a_texto():
    """La API exige declarar `tools` si el historial lleva bloques: sin ellas, va como texto."""
    salida = llm_router._mensajes_anthropic(HISTORIAL, estructurado=False)
    assert all(isinstance(m["content"], str) for m in salida)
    assert "buscar_productos" in salida[1]["content"] and "Resultado de buscar_productos" in salida[2]["content"]
    assert {m["role"] for m in salida} <= {"user", "assistant"}


def test_los_mensajes_vacios_no_se_envian():
    assert llm_router._mensajes_anthropic([{"role": "assistant", "content": ""}], True) == []


def test_la_peticion_real_a_anthropic_no_lleva_el_rol_tool(monkeypatch):
    ruta, enviados = _router_anthropic(monkeypatch, rechaza_temperatura=False)
    herramientas = [{"name": "buscar_productos", "description": "d",
                     "parameters": {"type": "object", "properties": {}}}]
    ruta.chat([{"role": "system", "content": "s"}] + HISTORIAL, tools=herramientas, max_tokens=50)
    cuerpo = enviados[-1]
    assert all(m["role"] in ("user", "assistant") for m in cuerpo["messages"])
    assert cuerpo["tools"][0]["name"] == "buscar_productos"


def test_los_tokens_de_anthropic_se_normalizan(monkeypatch):
    ruta, _ = _router_anthropic(monkeypatch, rechaza_temperatura=False)
    resp = ruta.chat([{"role": "user", "content": "hola"}], max_tokens=20)
    assert resp.uso["prompt_tokens"] == 3 and resp.uso["completion_tokens"] == 1
