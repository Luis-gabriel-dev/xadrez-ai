"""Glossário do modo iniciante: as jogadas especiais e as táticas básicas.

Cada verbete tem uma explicação curta, uma posição de exemplo e o lance que mostra a
jogada. As posições e os lances são conferidos nos testes com o `python-chess`.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

import chess


@dataclass(frozen=True)
class Verbete:
    chave: str
    nome: str
    texto: str
    fen: str
    """Posição de exemplo; quem tem a vez faz a jogada."""
    lance: str
    """O lance (UCI) que mostra a jogada na posição de exemplo."""
    como: str
    """Como fazer a jogada neste jogo."""
    apelidos: tuple[str, ...] = ()


VERBETES: tuple[Verbete, ...] = (
    Verbete(
        "roque",
        "Roque",
        "Um lance especial do rei com uma torre, que conta como um lance só: o rei anda "
        "duas casas para o lado da torre, e a torre pula para o outro lado dele. Serve para "
        "proteger o rei e colocar a torre em jogo. Só vale se nenhum dos dois se mexeu antes, "
        "se não há peças entre eles e se o rei não está, não passa e não termina em xeque.",
        "r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
        "e1g1",
        "Digite a casa do rei (e1) para ver os lances dele e escolha g1, ou digite O-O "
        "(roque pequeno) ou O-O-O (roque grande).",
        ("rocar", "roque pequeno", "roque grande", "o-o"),
    ),
    Verbete(
        "en_passant",
        "En passant",
        "Quando um peão avança duas casas e para ao lado de um peão adversário, esse peão "
        "pode capturá-lo como se ele tivesse andado só uma casa, indo para a casa que ficou "
        "para trás. Só vale no lance logo em seguida; depois, a chance passa.",
        "rnbqkbnr/1pp1pppp/p7/3pP3/8/8/PPPP1PPP/RNBQKBNR w KQkq d6 0 3",
        "e5d6",
        "Digite a casa do seu peão (e5) e escolha a casa marcada como en passant (d6), ou "
        "digite exd6.",
        ("en passant", "enpassant", "passant", "captura en passant"),
    ),
    Verbete(
        "promocao",
        "Promoção",
        "Quando um peão chega à última fileira do outro lado, ele vira outra peça: dama, "
        "torre, bispo ou cavalo. Quase sempre vale virar dama, a peça mais forte.",
        "8/4P1k1/8/8/8/8/6K1/8 w - - 0 1",
        "e7e8q",
        "Leve o peão até a última fileira (e8): ele vira dama. Para outra peça, digite "
        "e8=N (cavalo), e8=B (bispo) ou e8=R (torre).",
        ("promover", "coroar", "coroacao"),
    ),
    Verbete(
        "xeque",
        "Xeque",
        "O rei está atacado. Quem está em xeque é obrigado a sair dele já no próximo lance: "
        "mover o rei, capturar a peça que ataca ou colocar uma peça no caminho.",
        "rnbqkbnr/ppp2ppp/8/3pp3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 3",
        "f1b5",
        "O jogo avisa quando você está em xeque, e o comando 'lances' só mostra os lances "
        "que saem dele.",
        ("cheque", "check"),
    ),
    Verbete(
        "xeque_mate",
        "Xeque-mate",
        "Xeque sem saída: o rei está atacado e não há nenhum lance que o tire do ataque. "
        "Quem leva xeque-mate perde a partida.",
        "rnbqkbnr/pppp1ppp/8/4p3/6P1/5P2/PPPPP2P/RNBQKBNR b KQkq - 0 2",
        "d8h4",
        "Na lista de destinos de uma peça, o lance que dá mate aparece marcado como 'xeque-mate!'.",
        ("mate", "xequemate", "checkmate"),
    ),
    Verbete(
        "afogamento",
        "Afogamento",
        "Quem tem a vez não está em xeque, mas não tem nenhum lance legal. A partida termina "
        "empatada. Cuidado quando estiver ganhando: deixar o rei adversário sem lances, sem "
        "dar xeque, joga a vitória fora.",
        "7k/8/6K1/8/8/8/8/5Q2 w - - 0 1",
        "f1f7",
        "Neste exemplo, Qf7 afoga o rei preto (empate). Antes de encurralar o rei, confira "
        "se ele ainda tem para onde ir.",
        ("afogado", "rei afogado", "stalemate"),
    ),
    Verbete(
        "garfo",
        "Garfo",
        "Uma peça ataca duas (ou mais) peças do adversário ao mesmo tempo. Ele só consegue "
        "salvar uma, e a outra se perde. O cavalo é o especialista em garfos.",
        "r3k3/8/8/1N6/8/8/8/4K3 w - - 0 1",
        "b5c7",
        "O jogo aponta quando um garfo acontece na partida, seu ou da IA.",
        ("garfos", "ataque duplo"),
    ),
    Verbete(
        "cravada",
        "Cravada",
        "Uma peça ataca, numa linha, uma peça do adversário que não pode sair dali sem "
        "deixar outra mais valiosa (ou o rei) exposta logo atrás.",
        "4k3/8/2n5/8/8/8/8/4KB2 w - - 0 1",
        "f1b5",
        "O jogo aponta quando uma cravada acontece na partida.",
        ("cravar", "pregar"),
    ),
    Verbete(
        "espeto",
        "Espeto",
        "O contrário da cravada: a peça da frente é a mais valiosa (muitas vezes o rei) e "
        "precisa sair, deixando a de trás para ser capturada.",
        "4q3/8/8/4k3/8/8/8/R5K1 w - - 0 1",
        "a1e1",
        "O jogo aponta quando um espeto acontece na partida.",
        ("raio x",),
    ),
    Verbete(
        "ataque_descoberto",
        "Ataque descoberto",
        "Uma peça sai da frente de uma torre, bispo ou dama da mesma cor, que passa a atacar. "
        "Assim, um lance só faz duas ameaças: a da peça que se moveu e a da que ficou atrás.",
        "4k3/4q3/8/8/4N3/8/8/4R1K1 w - - 0 1",
        "e4c5",
        "O jogo aponta quando um ataque descoberto acontece na partida.",
        ("descoberto", "xeque descoberto"),
    ),
)


def _normalizar(texto: str) -> str:
    sem_acento = unicodedata.normalize("NFD", texto.lower())
    sem_acento = "".join(c for c in sem_acento if unicodedata.category(c) != "Mn")
    return " ".join(sem_acento.replace("_", " ").replace("-", " ").split())


def buscar(termo: str) -> Verbete | None:
    """O verbete pelo nome, chave ou apelido, sem ligar para acentos e maiúsculas."""
    alvo = _normalizar(termo)
    for v in VERBETES:
        nomes = (v.chave, v.nome, *v.apelidos)
        if alvo in {_normalizar(n) for n in nomes}:
            return v
    return None


def linhas_verbete(v: Verbete) -> list[str]:
    """Texto do verbete (o tabuleiro de exemplo é desenhado pela interface)."""
    b = chess.Board(v.fen)
    lance = chess.Move.from_uci(v.lance)
    return [
        f"{v.nome}: {v.texto}",
        f"Exemplo: {'brancas' if b.turn == chess.WHITE else 'pretas'} jogam {b.san(lance)}.",
        f"Como fazer: {v.como}",
        f"Para praticar: xadrez --exemplo {v.chave}",
    ]


def lista_de_termos() -> str:
    return ", ".join(v.nome for v in VERBETES)
