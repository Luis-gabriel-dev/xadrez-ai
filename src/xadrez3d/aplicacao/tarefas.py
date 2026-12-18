"""Trabalho pesado fora da thread da tela.

O motor, o Stockfish, o Ollama e o banco rodam numa thread de trabalho só. Como é uma
só, nunca duas tarefas mexem no Stockfish ou no SQLite ao mesmo tempo. O resultado volta
por uma fila, e `processar()` (chamado no `update()` do Ursina, ou no laço do servidor da
Godot) roda os retornos na thread da tela, a única que mexe no estado que a tela desenha.

A thread é "daemon": fechar a janela fecha o jogo na hora, mesmo com o LLM no meio de
uma resposta. (Com o `ThreadPoolExecutor`, o Python esperava a tarefa terminar antes de
sair, e a janela ficava congelada.)
"""

from __future__ import annotations

import logging
import queue
import threading
import time
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

AoFalhar = Callable[[BaseException], None]
_Pedido = tuple[Callable[[], Any], Callable[[Any], None], AoFalhar | None]


class Tarefas:
    def __init__(self) -> None:
        self._pedidos: queue.Queue[_Pedido | None] = queue.Queue()
        self._prontos: queue.Queue[tuple[_Pedido, Any, BaseException | None]] = queue.Queue()
        self._fechada = threading.Event()
        self.pendentes = 0
        self._thread = threading.Thread(target=self._trabalhar, name="xadrez3d", daemon=True)
        self._thread.start()

    @property
    def ocupado(self) -> bool:
        return self.pendentes > 0

    def _trabalhar(self) -> None:
        while not self._fechada.is_set():
            pedido = self._pedidos.get()
            if pedido is None or self._fechada.is_set():
                return
            trabalho = pedido[0]
            try:
                resultado, erro = trabalho(), None
            except Exception as e:  # o erro volta para a tela, que decide o que mostrar
                resultado, erro = None, e
            self._prontos.put((pedido, resultado, erro))

    def enviar(
        self,
        trabalho: Callable[[], Any],
        ao_terminar: Callable[[Any], None],
        ao_falhar: AoFalhar | None = None,
    ) -> None:
        """Roda `trabalho()` na thread de trabalho; `ao_terminar(resultado)` volta na tela."""
        if self._fechada.is_set():
            return
        self.pendentes += 1
        self._pedidos.put((trabalho, ao_terminar, ao_falhar))

    def processar(self) -> int:
        """Roda, nesta thread, os retornos das tarefas que terminaram. Devolve quantos."""
        feitos = 0
        while True:
            try:
                (_, ao_terminar, ao_falhar), resultado, erro = self._prontos.get_nowait()
            except queue.Empty:
                return feitos
            self.pendentes -= 1
            feitos += 1
            if erro is None:
                ao_terminar(resultado)
            elif ao_falhar is not None:
                ao_falhar(erro)
            else:
                log.error("tarefa falhou", exc_info=erro)

    def esperar(self, timeout_s: float = 30.0) -> None:
        """Processa até não haver tarefa pendente (para os testes)."""
        limite = time.monotonic() + timeout_s
        while self.ocupado:
            if time.monotonic() > limite:
                raise TimeoutError("tarefas não terminaram a tempo")
            self.processar()
            time.sleep(0.005)

    def fechar(self) -> None:
        """Descarta o que não começou. O que está rodando morre junto com o programa."""
        self._fechada.set()
        self._pedidos.put(None)
