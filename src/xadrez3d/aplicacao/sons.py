"""Os sons do jogo: sintetizados aqui (nada de arquivos de terceiros) e gravados em `.wav`.

Também decide qual som cada lance faz. As telas só tocam o arquivo: o 3D de hoje e a Godot
da Fase 5b usam os mesmos `.wav` de `assets/sons/`.
"""

from __future__ import annotations

import io
import math
import random
import sys
import wave
from array import array
from collections.abc import Callable
from pathlib import Path

import chess

from xadrez3d.config import RAIZ_PROJETO

PASTA_SONS = RAIZ_PROJETO / "assets" / "sons"
TAXA = 44100
"""Amostras por segundo (mono, 16 bits)."""
PICO = 0.85
"""Volume máximo de cada som, como fração do máximo do formato (sem estourar)."""

LANCE = "lance"
CAPTURA = "captura"
XEQUE = "xeque"
ROQUE = "roque"
FIM = "fim"
AVISO = "aviso"
NOMES = (LANCE, CAPTURA, XEQUE, ROQUE, FIM, AVISO)


def som_do_lance(antes: chess.Board, lance: chess.Move) -> str:
    """O som de `lance` jogado em `antes`. O xeque ganha da captura e do roque."""
    if antes.gives_check(lance):
        return XEQUE
    if antes.is_castling(lance):
        return ROQUE
    if antes.is_capture(lance):
        return CAPTURA
    return LANCE


# ---------------------------------------------------------------------- síntese


def _vazio(duracao: float) -> list[float]:
    return [0.0] * int(duracao * TAXA)


def _somar(destino: list[float], camada: list[float], inicio: float = 0.0) -> None:
    """Soma `camada` em `destino` a partir de `inicio` segundos (corta o que passar)."""
    k = int(inicio * TAXA)
    for i, v in enumerate(camada[: max(0, len(destino) - k)]):
        destino[k + i] += v


def _tom(
    freq: float,
    duracao: float,
    decaimento: float,
    volume: float = 1.0,
    harmonicos: tuple[tuple[float, float], ...] = (),
    ataque: float = 0.003,
) -> list[float]:
    """Senoide (com harmônicos opcionais, como (multiplicador, volume)) que some em
    `decaimento` segundos (constante de tempo). O ataque curto evita o estalo do começo."""
    parciais = ((1.0, 1.0), *harmonicos)
    amostras = []
    for i in range(int(duracao * TAXA)):
        t = i / TAXA
        env = volume * math.exp(-t / decaimento) * min(1.0, t / ataque)
        v = sum(a * math.sin(2 * math.pi * freq * m * t) for m, a in parciais)
        amostras.append(env * v)
    return amostras


def _batida(
    rng: random.Random,
    duracao: float,
    decaimento: float,
    volume: float = 1.0,
    corte: float = 0.25,
) -> list[float]:
    """Ruído abafado (filtro passa-baixa de um polo) que some rápido: o "toc" da madeira.
    `corte` de 0 a 1: quanto maior, mais agudo."""
    amostras = []
    filtrado = 0.0
    for i in range(int(duracao * TAXA)):
        t = i / TAXA
        filtrado += corte * (rng.uniform(-1.0, 1.0) - filtrado)
        env = volume * math.exp(-t / decaimento) * min(1.0, t / 0.001)
        amostras.append(env * filtrado * 3.0)
    return amostras


def _peca_na_madeira(rng: random.Random, forca: float = 1.0, grave: float = 1.0) -> list[float]:
    """Uma peça pousando no tabuleiro: a batida mais um corpo grave curto."""
    som = _vazio(0.16)
    _somar(som, _batida(rng, 0.06, 0.008, 0.9 * forca, corte=0.35))
    _somar(som, _tom(190 * grave, 0.16, 0.035, 0.7 * forca, harmonicos=((2.7, 0.3),)))
    return som


def _som_lance(rng: random.Random) -> list[float]:
    return _peca_na_madeira(rng)


def _som_captura(rng: random.Random) -> list[float]:
    # Mais forte e mais grave, com a peça capturada batendo logo depois.
    som = _vazio(0.26)
    _somar(som, _peca_na_madeira(rng, forca=1.2, grave=0.8))
    _somar(som, _batida(rng, 0.05, 0.007, 0.5, corte=0.5), inicio=0.055)
    _somar(som, _tom(260, 0.1, 0.02, 0.3), inicio=0.055)
    return som


def _som_roque(rng: random.Random) -> list[float]:
    # Duas peças: o rei e depois a torre.
    som = _vazio(0.3)
    _somar(som, _peca_na_madeira(rng))
    _somar(som, _peca_na_madeira(rng, forca=0.8, grave=1.15), inicio=0.12)
    return som


def _som_xeque(rng: random.Random) -> list[float]:
    # A peça pousa e um sino agudo avisa.
    som = _vazio(0.5)
    _somar(som, _peca_na_madeira(rng))
    _somar(som, _tom(988, 0.45, 0.12, 0.35, harmonicos=((2.0, 0.25), (3.0, 0.1))), inicio=0.02)
    return som


def _som_fim(rng: random.Random) -> list[float]:
    # Arpejo suave (dó, mi, sol, dó), que vale tanto para vitória quanto para derrota.
    som = _vazio(1.4)
    for i, freq in enumerate((523.25, 659.25, 783.99, 1046.5)):
        _somar(
            som,
            _tom(freq, 1.4 - i * 0.12, 0.35, 0.3, harmonicos=((2.0, 0.15),), ataque=0.01),
            inicio=i * 0.12,
        )
    return som


def _som_aviso(rng: random.Random) -> list[float]:
    # Dois bipes descendo: "cuidado".
    som = _vazio(0.32)
    for i, freq in enumerate((659.25, 493.88)):
        bipe = _tom(freq, 0.14, 0.09, 0.45, harmonicos=((3.0, 0.15),), ataque=0.006)
        for k in range(1, 200):  # termina sem estalo
            bipe[-k] *= k / 200
        _somar(som, bipe, inicio=i * 0.15)
    return som


_SINTESE: dict[str, Callable[[random.Random], list[float]]] = {
    LANCE: _som_lance,
    CAPTURA: _som_captura,
    XEQUE: _som_xeque,
    ROQUE: _som_roque,
    FIM: _som_fim,
    AVISO: _som_aviso,
}


def sintetizar(nome: str) -> array:
    """As amostras (16 bits, mono, `TAXA` por segundo) do som `nome`. Sempre iguais: o
    ruído usa uma semente fixa por nome."""
    if nome not in _SINTESE:
        raise ValueError(f"som desconhecido: {nome!r} (os sons são {', '.join(NOMES)})")
    bruto = _SINTESE[nome](random.Random(nome))
    maior = max(abs(v) for v in bruto) or 1.0
    escala = PICO * 32767 / maior
    n = min(len(bruto), int(0.01 * TAXA))
    for k in range(1, n + 1):  # os últimos 10 ms somem, até o zero
        bruto[-k] *= (k - 1) / n
    return array("h", (round(v * escala) for v in bruto))


def wav(amostras: array) -> bytes:
    """O arquivo `.wav` (PCM 16 bits, mono) com as amostras."""
    dados = array("h", amostras)
    if sys.byteorder == "big":
        dados.byteswap()  # o WAV é little-endian
    saida = io.BytesIO()
    with wave.open(saida, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(dados.tobytes())
    return saida.getvalue()


def gerar_sons(pasta: Path = PASTA_SONS, *, so_os_que_faltam: bool = False) -> dict[str, Path]:
    """Grava os sons em `pasta` e devolve {nome: arquivo}.

    Com `so_os_que_faltam`, não toca nos que já existem (a síntese leva uns 0,3 s; o jogo
    usa isso ao abrir). Um arquivo igual ao que seria gerado nunca é reescrito. Se a pasta
    não puder ser escrita, sobe o OSError: quem chama decide seguir em silêncio."""
    pasta.mkdir(parents=True, exist_ok=True)
    arquivos = {}
    for nome in NOMES:
        caminho = pasta / f"{nome}.wav"
        arquivos[nome] = caminho
        if so_os_que_faltam and caminho.exists():
            continue
        conteudo = wav(sintetizar(nome))
        if not caminho.exists() or caminho.read_bytes() != conteudo:
            caminho.write_bytes(conteudo)
    return arquivos


if __name__ == "__main__":  # depois de mudar a síntese: python -m xadrez3d.aplicacao.sons
    for nome, caminho in gerar_sons().items():
        print(f"{nome}: {caminho}")
