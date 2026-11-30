"""presupuesto.py — tope diario de tokens del LLM (global y por sesión).

El límite de peticiones frena el spam, pero un usuario dentro de ese límite puede
seguir gastando mucho: cada turno con herramientas ronda los 15 000 tokens de entrada.
Este módulo pone un techo al GASTO, no al número de mensajes.

- El consumo se lee de la tabla `mensajes` (ya guarda los tokens de cada turno), así que
  sobrevive a reinicios del servidor y no hay un segundo contador que se desincronice.
- El "día" empieza a medianoche en la zona horaria configurada (por defecto Lima, UTC-5).
- Al agotarse, el bot NO se cae: se lanza `PresupuestoAgotado`, que es una
  `SinProveedores`, y el servicio degrada al modo demo (FAQs, catálogo, comparador y
  cotización de envíos siguen funcionando sin gastar tokens).
- Es un tope blando: una llamada en curso puede pasarse unos miles de tokens, y dos
  peticiones simultáneas pueden pasar la comprobación a la vez.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import config
import db
from router_llm import SinProveedores


class PresupuestoAgotado(SinProveedores):
    """El tope diario de tokens se alcanzó: no se llama al LLM."""

    def __init__(self, alcance: str, usado: int, tope: int) -> None:
        self.alcance = alcance          # "global" | "sesion"
        self.usado = usado
        self.tope = tope
        cual = "del servicio" if alcance == "global" else "de esta conversación"
        super().__init__(f"Presupuesto diario de tokens {cual} agotado ({usado}/{tope})")


def inicio_del_dia(ahora: datetime | None = None,
                   desfase_horas: float | None = None) -> str:
    """Medianoche local de hoy, expresada en UTC ISO (el formato de `creado_en`)."""
    desfase = config.PRESUPUESTO_TZ_HORAS if desfase_horas is None else desfase_horas
    ahora = ahora or datetime.now(timezone.utc)
    local = ahora + timedelta(hours=desfase)
    medianoche_local = local.replace(hour=0, minute=0, second=0, microsecond=0)
    return (medianoche_local - timedelta(hours=desfase)).isoformat(timespec="seconds")


class PresupuestoTokens:
    """`tope_global` y `tope_sesion` en tokens por día. 0 = sin límite."""

    def __init__(self, tope_global: int, tope_sesion: int,
                 leer: Callable[..., int] | None = None,
                 inicio: Callable[[], str] = inicio_del_dia) -> None:
        self.tope_global = tope_global
        self.tope_sesion = tope_sesion
        self._leer = leer or db.tokens_usados
        self._inicio = inicio

    @property
    def activo(self) -> bool:
        return self.tope_global > 0 or self.tope_sesion > 0

    def comprobar(self, sesion_id: str, gastado_en_turno: int = 0) -> None:
        """Lanza `PresupuestoAgotado` si ya no queda cupo.

        `gastado_en_turno` suma lo consumido por el turno en curso, que aún no está
        guardado en la base (se guarda al cerrar el turno).
        """
        if not self.activo:
            return
        desde = self._inicio()
        if self.tope_global:
            usado = self._leer(desde) + gastado_en_turno
            if usado >= self.tope_global:
                raise PresupuestoAgotado("global", usado, self.tope_global)
        if self.tope_sesion:
            usado = self._leer(desde, sesion_id) + gastado_en_turno
            if usado >= self.tope_sesion:
                raise PresupuestoAgotado("sesion", usado, self.tope_sesion)

    def estado(self, sesion_id: str | None = None) -> dict[str, Any]:
        desde = self._inicio()
        usado = self._leer(desde)
        info: dict[str, Any] = {
            "activo": self.activo, "desde": desde,
            "global": {"usado": usado, "tope": self.tope_global,
                       "restante": max(0, self.tope_global - usado) if self.tope_global else None},
        }
        if sesion_id is not None:
            usado_s = self._leer(desde, sesion_id)
            info["sesion"] = {"usado": usado_s, "tope": self.tope_sesion,
                              "restante": max(0, self.tope_sesion - usado_s)
                              if self.tope_sesion else None}
        return info
