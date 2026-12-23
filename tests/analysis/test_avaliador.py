"""Como o `AvaliadorStockfish` abre o Stockfish (sem o binário: o processo é falso)."""

import subprocess
import sys

import chess.engine

from xadrez3d.analysis import avaliador
from xadrez3d.analysis.avaliador import AvaliadorStockfish


class MotorFalso:
    def quit(self) -> None:
        pass


def test_stockfish_abre_sem_janela_no_windows(tmp_path, monkeypatch):
    """O `xadrez-godot.exe` não tem console: sem a opção, o Windows abria um console vazio
    para o Stockfish a cada análise do fim da partida."""
    caminho = tmp_path / "stockfish.exe"
    caminho.write_bytes(b"MZ")
    abertos = []

    def popen_uci(comando, **argumentos):
        abertos.append((comando, argumentos))
        return MotorFalso()

    monkeypatch.setattr(chess.engine.SimpleEngine, "popen_uci", popen_uci)
    with AvaliadorStockfish(caminho, profundidade=8):
        pass
    assert abertos == [(str(caminho), avaliador.argumentos_sem_janela())]


def test_argumentos_sem_janela_por_sistema(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    assert avaliador.argumentos_sem_janela() == {}
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(subprocess, "CREATE_NO_WINDOW", 0x08000000, raising=False)
    assert avaliador.argumentos_sem_janela() == {"creationflags": 0x08000000}
