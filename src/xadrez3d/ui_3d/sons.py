"""Toca os sons de `aplicacao/sons.py` no Ursina.

O som de um lance toca quando a peça pousa (no fim da animação da cena); o de fim, um pouco
depois do último lance; o de aviso, na hora.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from ursina import Audio, invoke

from xadrez3d.aplicacao import sons
from xadrez3d.config import ConfigSons
from xadrez3d.ui_3d.cena import DURACAO

ATRASO = {sons.AVISO: 0.0, sons.FIM: DURACAO + 0.35}
"""Segundos até tocar; os outros sons esperam a peça pousar."""

TocarArquivo = Callable[[Path, float], None]
Agendar = Callable[[Callable[[], None], float], None]


def _tocar_no_ursina(arquivo: Path, volume: float) -> None:
    Audio(arquivo, volume=volume, autoplay=True, auto_destroy=True)


def _agendar_no_ursina(funcao: Callable[[], None], atraso: float) -> None:
    invoke(funcao, delay=atraso)


class Sons:
    """Os sons de uma execução do jogo. `ligado` muda pelo botão do painel."""

    def __init__(
        self,
        config: ConfigSons,
        pasta: Path = sons.PASTA_SONS,
        *,
        tocar_arquivo: TocarArquivo = _tocar_no_ursina,
        agendar: Agendar = _agendar_no_ursina,
    ) -> None:
        self.volume = config.volume
        self.ligado = config.ligado
        self.tocar_arquivo = tocar_arquivo
        self.agendar = agendar
        self.arquivos: dict[str, Path] = {}
        try:
            self.arquivos = sons.gerar_sons(pasta, so_os_que_faltam=True)
        except OSError as erro:  # pasta sem permissão de escrita: o jogo segue em silêncio
            print(f"Sem sons: {erro}")
            self.arquivos = {
                nome: pasta / f"{nome}.wav"
                for nome in sons.NOMES
                if (pasta / f"{nome}.wav").exists()
            }

    def alternar(self) -> bool:
        """Liga ou desliga; devolve o novo estado."""
        self.ligado = not self.ligado
        return self.ligado

    def tocar(self, nome: str) -> None:
        arquivo = self.arquivos.get(nome)
        if not self.ligado or arquivo is None or self.volume <= 0:
            return
        volume = self.volume
        atraso = ATRASO.get(nome, DURACAO)

        def agora() -> None:
            if self.ligado:  # desligado durante o atraso: não toca
                self.tocar_arquivo(arquivo, volume)

        if atraso > 0:
            self.agendar(agora, atraso)
        else:
            agora()
