"""limitador.py — límite de peticiones por IP y por sesión (ventana deslizante).

Protege `/api/chat` del spam y del gasto de tokens: cada mensaje que llega al LLM
cuesta dinero, y los filtros de seguridad no cuentan cuántas veces se pregunta.

- Dos límites independientes: por IP y por sesión. Se rechaza si CUALQUIERA se pasa.
- Ventana deslizante: se guardan las marcas de tiempo de los últimos `ventana_s` segundos.
- En memoria y por proceso: suficiente para un solo servidor. Con varios procesos o
  réplicas habría que moverlo a Redis (ver README, "Límites").
- Sin dependencias: función pura + un candado, fácil de probar con un reloj falso.
"""
from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class Decision:
    permitido: bool
    motivo: str = ""             # "ip" | "sesion" cuando se rechaza
    reintentar_en_s: int = 0     # segundos hasta que se libera un cupo


class LimitadorVentana:
    """`max_ip` y `max_sesion` peticiones por `ventana_s` segundos. 0 = sin límite."""

    # Cada cuántas peticiones se barren las claves inactivas (evita crecer sin fin
    # si alguien manda sesiones o IPs nuevas todo el tiempo).
    BARRIDO_CADA = 500

    def __init__(self, max_ip: int, max_sesion: int, ventana_s: float = 60.0,
                 reloj: Callable[[], float] = time.monotonic) -> None:
        self.max_ip = max_ip
        self.max_sesion = max_sesion
        self.ventana_s = ventana_s
        self._reloj = reloj
        self._ips: dict[str, deque[float]] = {}
        self._sesiones: dict[str, deque[float]] = {}
        self._candado = threading.Lock()
        self._contador = 0

    @property
    def activo(self) -> bool:
        return self.max_ip > 0 or self.max_sesion > 0

    def reiniciar(self) -> None:
        with self._candado:
            self._ips.clear()
            self._sesiones.clear()
            self._contador = 0

    def _purgar(self, marcas: deque[float], ahora: float) -> None:
        limite = ahora - self.ventana_s
        while marcas and marcas[0] <= limite:
            marcas.popleft()

    def _espera(self, marcas: deque[float], ahora: float) -> int:
        """Segundos hasta que caduque la marca más antigua (redondeado hacia arriba)."""
        restante = marcas[0] + self.ventana_s - ahora
        return max(1, int(restante) + (1 if restante % 1 else 0))

    def _barrer(self, ahora: float) -> None:
        for tabla in (self._ips, self._sesiones):
            for clave in list(tabla):
                self._purgar(tabla[clave], ahora)
                if not tabla[clave]:
                    del tabla[clave]

    def comprobar(self, ip: str, sesion: str) -> Decision:
        """Registra la petición si cabe en ambos límites; si no, no registra nada."""
        if not self.activo:
            return Decision(True)
        ahora = self._reloj()
        with self._candado:
            self._contador += 1
            if self._contador % self.BARRIDO_CADA == 0:
                self._barrer(ahora)

            marcas_ip = self._ips.setdefault(ip, deque())
            marcas_se = self._sesiones.setdefault(sesion, deque())
            self._purgar(marcas_ip, ahora)
            self._purgar(marcas_se, ahora)

            # Se evalúan los dos antes de anotar: una petición rechazada no gasta cupo.
            if self.max_ip and len(marcas_ip) >= self.max_ip:
                return Decision(False, "ip", self._espera(marcas_ip, ahora))
            if self.max_sesion and len(marcas_se) >= self.max_sesion:
                return Decision(False, "sesion", self._espera(marcas_se, ahora))

            marcas_ip.append(ahora)
            marcas_se.append(ahora)
            return Decision(True)
