"""Textos do modo iniciante, montados só com fatos do `python-chess` e da análise.

Nada aqui chama o LLM: são frases prontas, instantâneas, para a partida não esperar.
O LLM só entra depois, pelo `Tutor`, para explicar a dica de nível 3, as táticas e o
último lance da IA, sempre com estes textos como reserva.
"""

from __future__ import annotations

from dataclasses import dataclass

import chess

from xadrez3d.analysis.perigo import Perigo
from xadrez3d.analysis.taticas import Tatica
from xadrez3d.tutor.fatos import (
    ARTIGO,
    NOME_PECA,
    _decimal,
    descrever_lance,
    peca_com_artigo,
)

_VALOR = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def _na_casa(b: chess.Board, casa: chess.Square) -> str:
    """'o cavalo em g1'."""
    return f"{peca_com_artigo(b.piece_type_at(casa))} em {chess.square_name(casa)}"


def _pronome(tipo: chess.PieceType | None) -> str:
    return "la" if tipo in ARTIGO else "lo"


# ---------------------------------------------------------------------- lances possíveis


@dataclass(frozen=True)
class Destino:
    lance: chess.Move
    texto: str
    """'f3', 'e5: captura o peão', 'g1: roque pequeno (...)'."""


def _texto_destino(b: chess.Board, lance: chess.Move, digitando: bool = True) -> str:
    casa = chess.square_name(lance.to_square)
    marcas: list[str] = []
    if b.is_castling(lance):
        pequeno = chess.square_file(lance.to_square) > 4
        torre_de, torre_para = ("h", "f") if pequeno else ("a", "d")
        fileira = chess.square_rank(lance.to_square) + 1
        marcas.append(
            f"roque {'pequeno' if pequeno else 'grande'} (o rei vai para {casa} e a torre "
            f"de {torre_de}{fileira} para {torre_para}{fileira})"
        )
    elif b.is_en_passant(lance):
        capturado = chess.square(
            chess.square_file(lance.to_square), chess.square_rank(lance.from_square)
        )
        marcas.append(f"en passant: captura o peão de {chess.square_name(capturado)}")
    elif b.is_capture(lance):
        marcas.append(f"captura {peca_com_artigo(b.piece_type_at(lance.to_square))}")
    if lance.promotion:
        if digitando:
            marcas.append(
                f"promoção: o peão vira dama (para outra peça, digite {casa}=N, =B ou =R)"
            )
        else:
            marcas.append("promoção: o peão vira dama, torre, bispo ou cavalo (você escolhe)")
    if b.gives_check(lance):
        depois = b.copy(stack=False)
        depois.push(lance)
        marcas.append("xeque-mate!" if depois.is_checkmate() else "xeque")
    return f"{casa}: {', '.join(marcas)}" if marcas else casa


def destinos(b: chess.Board, casa: chess.Square, digitando: bool = True) -> list[Destino]:
    """Os lances legais da peça em `casa`, um por destino (a promoção conta como dama)."""
    vistos: dict[chess.Square, chess.Move] = {}
    for lance in b.legal_moves:
        if lance.from_square != casa:
            continue
        if lance.promotion and lance.promotion != chess.QUEEN:
            continue
        vistos[lance.to_square] = lance
    ordenados = sorted(vistos.values(), key=lambda m: (chess.square_file(m.to_square), m.to_square))
    return [Destino(m, _texto_destino(b, m, digitando)) for m in ordenados]


def texto_destinos(b: chess.Board, casa: chess.Square, digitando: bool = True) -> list[str]:
    """As linhas que o jogo mostra quando o jogador escolhe uma peça.

    `digitando`: o jogador digita o destino (terminal) ou clica nele (3D)."""
    nome = _na_casa(b, casa)
    opcoes = destinos(b, casa, digitando)
    if not opcoes:
        motivo = ""
        if b.is_pinned(b.turn, casa):
            motivo = " Ela está cravada: se sair, deixa o seu rei em xeque."
        elif b.is_check():
            motivo = " Você está em xeque: só valem lances que tiram o rei do xeque."
        return [f"{nome[0].upper()}{nome[1:]} não tem lances agora.{motivo}"]
    linhas = [f"{nome[0].upper()}{nome[1:]} pode ir para:"]
    linhas += [f"  {d.texto}" for d in opcoes]
    if digitando:
        linhas.append("Digite a casa de destino (ou outra peça para trocar a escolha).")
    else:
        linhas.append("Clique no destino (ou em outra peça sua).")
    return linhas


# ---------------------------------------------------------------------- aviso


def texto_aviso(b: chess.Board, lance: chess.Move, perigo: Perigo) -> str:
    """'Tem certeza? Esse lance deixa sua dama em f7 sem defesa: ...'."""
    depois = b.copy(stack=False)
    depois.push(lance)
    resposta = None
    if perigo.resposta is not None and perigo.resposta in depois.legal_moves:
        resposta = depois.san(perigo.resposta)

    if perigo.tipo == "mate_permitido":
        com = f" com {resposta}" if resposta else ""
        motivo = f"depois desse lance o adversário consegue dar xeque-mate{com}"
        if resposta and not resposta.endswith("#"):
            motivo = f"depois desse lance o adversário força o xeque-mate, começando com {resposta}"
    elif perigo.casa is not None and perigo.peca is not None:
        sua = (
            f"sua {NOME_PECA[perigo.peca]}"
            if perigo.peca in ARTIGO
            else f"seu {NOME_PECA[perigo.peca]}"
        )
        onde = f"{sua} em {chess.square_name(perigo.casa)}"
        captura = f" com {resposta}" if resposta else ""
        if perigo.tipo == "troca_ruim":
            motivo = (
                f"{onde} pode ser capturad{'a' if perigo.peca in ARTIGO else 'o'}{captura} "
                "por uma peça que vale menos"
            )
        else:
            motivo = (
                f"esse lance deixa {onde} sem defesa: o adversário pode "
                f"capturá-{_pronome(perigo.peca)}{captura}"
            )
    elif perigo.tipo == "garfo_sofrido" and resposta:
        motivo = f"depois desse lance o adversário faz um garfo com {resposta}"
    elif perigo.perda_cp:
        peoes = _decimal(perigo.perda_cp / 100)
        motivo = f"a análise acha esse lance ruim: ele perde cerca de {peoes} peões"
        if resposta:
            motivo += f" (a melhor resposta do adversário é {resposta})"
    else:
        motivo = "a análise acha esse lance ruim"
    return f"Tem certeza? {motivo[0].upper()}{motivo[1:]}."


# ---------------------------------------------------------------------- dicas


def _valor(tipo: chess.PieceType | None) -> int:
    return _VALOR.get(tipo, 0) if tipo else 0


def dica_nivel_1(b: chess.Board, melhor: chess.Move) -> str:
    """Aponta a peça do melhor lance."""
    tipo = b.piece_type_at(melhor.from_square)
    seu = "a sua" if tipo in ARTIGO else "o seu"
    return f"Olhe para {seu} {NOME_PECA[tipo]} em {chess.square_name(melhor.from_square)}."


def dica_nivel_2(b: chess.Board, melhor: chess.Move, taticas: list[Tatica] = ()) -> str:
    """Aponta o tipo de ideia do melhor lance, sem dizer o lance."""
    depois = b.copy(stack=False)
    depois.push(melhor)
    if depois.is_checkmate():
        return "Existe um lance que dá xeque-mate!"
    if b.is_castling(melhor):
        return "É uma boa hora para fazer o roque e deixar o rei protegido."
    if melhor.promotion:
        return "Um peão seu pode chegar à última fileira e virar dama."
    tipos = {t.tipo for t in taticas}
    if "garfo" in tipos:
        return "Existe um lance que ataca duas peças do adversário ao mesmo tempo (um garfo)."
    if tipos & {"cravada", "espeto", "ataque_descoberto"}:
        return "Existe um lance que ataca em linha reta uma peça importante do adversário."
    if b.is_capture(melhor):
        capturada = chess.PAWN if b.is_en_passant(melhor) else b.piece_type_at(melhor.to_square)
        movida = b.piece_type_at(melhor.from_square)
        sem_defesa = not depois.is_attacked_by(depois.turn, melhor.to_square)
        if sem_defesa or _valor(capturada) > _valor(movida):
            return "Existe uma captura boa: dá para ganhar material."
        return "Existe uma troca de peças que vale a pena."
    if b.gives_check(melhor):
        return "Existe um xeque forte."
    movida = b.piece_type_at(melhor.from_square)
    atacada = b.is_attacked_by(not b.turn, melhor.from_square)
    if (
        movida != chess.PAWN
        and atacada
        and not depois.is_attacked_by(depois.turn, melhor.to_square)
    ):
        return "Uma peça sua está sendo atacada: coloque-a num lugar seguro."
    return "Não há nada tático agora: melhore a posição de uma peça (desenvolver, centralizar)."


def dica_nivel_3(b: chess.Board, melhor: chess.Move) -> str:
    """O lance exato, que veio do Stockfish ou do motor."""
    return f"Jogue {b.san(melhor)} ({descrever_lance(b, melhor)})."


# ---------------------------------------------------------------------- táticas

NOME_TATICA = {
    "garfo": "garfo",
    "cravada": "cravada",
    "espeto": "espeto",
    "ataque_descoberto": "ataque descoberto",
}


def _lista(itens: list[str]) -> str:
    """'a', 'a e b', 'a, b e c'."""
    return itens[0] if len(itens) == 1 else f"{', '.join(itens[:-1])} e {itens[-1]}"


def _feminino(b: chess.Board, casa: chess.Square) -> bool:
    return b.piece_type_at(casa) in ARTIGO


def texto_tatica(depois: chess.Board, tatica: Tatica, sua: bool) -> str:
    """Frase que aponta a tática. `depois` = posição depois do lance; `sua` = do jogador."""
    atacante = _na_casa(depois, tatica.atacante)
    alvos = [_na_casa(depois, a) for a in tatica.alvos]
    if tatica.tipo == "garfo":
        corpo = f"{atacante} ataca {_lista(alvos)} ao mesmo tempo"
    elif tatica.tipo == "cravada":
        frente, atras = alvos
        ela = "ela" if _feminino(depois, tatica.alvos[0]) else "ele"
        if depois.piece_type_at(tatica.alvos[1]) == chess.KING:
            corpo = (
                f"{atacante} crava {frente}: {ela} não pode sair, porque deixaria {atras} em xeque"
            )
        else:
            exposto = "exposta" if _feminino(depois, tatica.alvos[1]) else "exposto"
            corpo = f"{atacante} crava {frente}: se {ela} sair, {atras} fica {exposto}"
    elif tatica.tipo == "espeto":
        frente, atras = alvos
        exposto = "exposta" if _feminino(depois, tatica.alvos[1]) else "exposto"
        corpo = f"{atacante} ataca {frente}; quando sair da linha, {atras}, atrás, fica {exposto}"
    else:
        corpo = f"a peça que se moveu abriu caminho, e agora {atacante} ataca {_lista(alvos)}"
    nome = NOME_TATICA[tatica.tipo]
    if sua:
        return f"Boa: {nome}! {corpo[0].upper()}{corpo[1:]}."
    return f"Cuidado: {nome}! {corpo[0].upper()}{corpo[1:]}."
