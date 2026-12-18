"""As peças em 3D: formas simples do Ursina, ou um modelo de `assets/modelos/` se existir.

Para trocar uma peça por um modelo, coloque `assets/modelos/<nome>.glb` (ou `.obj`), com
o nome do tipo em inglês minúsculo como no python-chess (`pawn`, `knight`, `bishop`,
`rook`, `queen`, `king`), base no chão e altura perto de 1.
"""

from __future__ import annotations

from pathlib import Path

import chess
from panda3d.core import NodePath
from ursina import BoxCollider, Entity, Vec3, color
from ursina.models.procedural.cylinder import Cylinder
from ursina.shaders import lit_with_shadows_shader

from xadrez3d.config import RAIZ_PROJETO

PASTA_MODELOS = RAIZ_PROJETO / "assets" / "modelos"

COR_BRANCAS = color.rgb(0.97, 0.94, 0.86)
COR_PRETAS = color.rgb(0.16, 0.13, 0.12)


def _modelo_do_arquivo(tipo: chess.PieceType) -> Path | None:
    nome = chess.piece_name(tipo)
    for extensao in (".glb", ".gltf", ".obj"):
        caminho = PASTA_MODELOS / f"{nome}{extensao}"
        if caminho.exists():
            return caminho
    return None


def _parte(pai: Entity, cor, **kwargs) -> Entity:
    return Entity(parent=pai, color=cor, shader=lit_with_shadows_shader, **kwargs)


_MALHAS: dict[tuple[float, float, int], NodePath] = {}
"""Cada cilindro é gerado uma vez só (em Python, é lento) e depois copiado (em C++, rápido).
Sem isso, montar as 32 peças levava uns 3 s e a tela parava ao começar uma partida."""


def malha_cilindro(raio: float, altura: float, resolucao: int) -> NodePath:
    chave = (round(raio, 4), round(altura, 4), resolucao)
    if chave not in _MALHAS:
        _MALHAS[chave] = Cylinder(resolution=resolucao, radius=raio, height=altura)
    return _MALHAS[chave].copyTo(NodePath("cilindro"))


def _cilindro(pai, cor, raio, altura, y=0.0, resolucao=24):
    return _parte(pai, cor, model=malha_cilindro(raio, altura, resolucao), y=y)


def _base(pai, cor) -> None:
    _cilindro(pai, cor, 0.32, 0.07)
    _cilindro(pai, cor, 0.26, 0.06, y=0.07)


def _corpo(pai, cor, raio_baixo: float, raio_alto: float, altura: float, y: float = 0.13):
    """Um tronco que afina para cima, feito de cilindros empilhados."""
    partes = 6
    for i in range(partes):
        raio = raio_baixo + (raio_alto - raio_baixo) * (i + 0.5) / partes
        _cilindro(pai, cor, raio, altura / partes + 0.001, y=y + i * altura / partes)


def _peao(pai, cor) -> None:
    _base(pai, cor)
    _corpo(pai, cor, 0.17, 0.08, 0.3)
    _cilindro(pai, cor, 0.14, 0.04, y=0.42)
    _parte(pai, cor, model="sphere", scale=0.25, y=0.57)


def _torre(pai, cor) -> None:
    _base(pai, cor)
    _corpo(pai, cor, 0.22, 0.18, 0.46)
    _cilindro(pai, cor, 0.24, 0.12, y=0.59)
    for x, z in ((0.17, 0), (-0.17, 0), (0, 0.17), (0, -0.17)):  # ameias
        _parte(pai, cor, model="cube", scale=(0.1, 0.1, 0.1), position=(x, 0.76, z))


def _cavalo(pai, cor, frente: float) -> None:
    _base(pai, cor)
    _corpo(pai, cor, 0.2, 0.15, 0.3)
    pescoco = _parte(pai, cor, model="cube", scale=(0.2, 0.42, 0.24), position=(0, 0.62, 0))
    pescoco.rotation_x = -18 * frente
    cabeca = _parte(pai, cor, model="cube", scale=(0.18, 0.17, 0.38))
    cabeca.position = (0, 0.8, 0.11 * frente)
    cabeca.rotation_x = 22 * frente
    for x in (-0.06, 0.06):  # orelhas
        _parte(pai, cor, model="cube", scale=(0.04, 0.09, 0.05), position=(x, 0.92, -0.03 * frente))


def _bispo(pai, cor) -> None:
    _base(pai, cor)
    _corpo(pai, cor, 0.18, 0.08, 0.46)
    _cilindro(pai, cor, 0.14, 0.04, y=0.58)
    _parte(pai, cor, model="sphere", scale=(0.22, 0.32, 0.22), y=0.76)
    _parte(pai, cor, model="sphere", scale=0.07, y=0.95)


def _dama(pai, cor) -> None:
    _base(pai, cor)
    _corpo(pai, cor, 0.2, 0.09, 0.6)
    _cilindro(pai, cor, 0.16, 0.04, y=0.72)
    _cilindro(pai, cor, 0.19, 0.1, y=0.8)
    _parte(pai, cor, model="sphere", scale=0.2, y=0.92)
    _parte(pai, cor, model="sphere", scale=0.08, y=1.04)


def _rei(pai, cor) -> None:
    _base(pai, cor)
    _corpo(pai, cor, 0.2, 0.1, 0.66)
    _cilindro(pai, cor, 0.16, 0.04, y=0.78)
    _cilindro(pai, cor, 0.2, 0.12, y=0.84)
    _parte(pai, cor, model="cube", scale=(0.06, 0.24, 0.06), y=1.08)
    _parte(pai, cor, model="cube", scale=(0.18, 0.06, 0.06), y=1.1)


def criar_peca(peca: chess.Piece, **kwargs) -> Entity:
    """Uma peça com origem na base, pronta para ir a `casa_para_pos(casa)`."""
    cor = COR_BRANCAS if peca.color == chess.WHITE else COR_PRETAS
    raiz = Entity(**kwargs)
    raiz.peca = peca
    arquivo = _modelo_do_arquivo(peca.piece_type)
    if arquivo is not None:
        _parte(raiz, cor, model=str(arquivo))
    else:
        frente = 1.0 if peca.color == chess.WHITE else -1.0  # o cavalo olha para o adversário
        {
            chess.PAWN: _peao,
            chess.ROOK: _torre,
            chess.BISHOP: _bispo,
            chess.QUEEN: _dama,
            chess.KING: _rei,
        }.get(peca.piece_type, lambda p, c: _cavalo(p, c, frente))(raiz, cor)
    # A área de clique cobre a peça toda, não só a base.
    raiz.collider = BoxCollider(raiz, center=Vec3(0, 0.45, 0), size=Vec3(0.62, 0.95, 0.62))
    return raiz
