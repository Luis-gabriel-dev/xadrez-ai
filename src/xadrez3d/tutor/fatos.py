"""Transforma dados já calculados (Stockfish, memória) em fatos em português para o prompt.

Tudo aqui vem do `python-chess` e da análise: o nome da peça movida, a peça capturada,
a melhor resposta do adversário, o motivo do erro. O LLM recebe esses fatos prontos e
só escreve o texto, sem olhar o tabuleiro por conta própria.

As notas chegam do ponto de vista de quem jogou o lance.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import chess

from xadrez3d.analysis.avaliador import LIMIAR_MATE_CP, MATE_CP

NOME_PECA = {
    chess.PAWN: "peão",
    chess.KNIGHT: "cavalo",
    chess.BISHOP: "bispo",
    chess.ROOK: "torre",
    chess.QUEEN: "dama",
    chess.KING: "rei",
}
ARTIGO = {chess.QUEEN: "a", chess.ROOK: "a"}  # a dama, a torre; o resto é masculino

NOME_CATEGORIA = {"imprecisao": "imprecisão", "erro": "erro", "erro_grave": "erro grave"}
NOME_TIPO = {
    "mate_nao_visto": "mate não visto",
    "mate_permitido": "mate permitido",
    "peca_pendurada": "peça pendurada",
    "troca_ruim": "troca ruim",
    "garfo_sofrido": "garfo sofrido",
    "posicional": "posicional",
}

_VALOR = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def peca_com_artigo(tipo: chess.PieceType) -> str:
    return f"{ARTIGO.get(tipo, 'o')} {NOME_PECA[tipo]}"


def numero_do_lance(fen: str) -> str:
    """'12.' se as brancas jogam, '12...' se as pretas jogam."""
    b = chess.Board(fen)
    return f"{b.fullmove_number}{'.' if b.turn == chess.WHITE else '...'}"


def _decimal(valor: float, sinal: bool = False) -> str:
    return (f"{valor:+.1f}" if sinal else f"{valor:.1f}").replace(".", ",")


def nota_em_texto(cp: int) -> str:
    """Nota do ponto de vista de quem jogou, em palavras."""
    if cp >= LIMIAR_MATE_CP:
        n = MATE_CP - cp
        return "xeque-mate a favor" if n == 0 else f"mate em {n} a favor"
    if cp <= -LIMIAR_MATE_CP:
        n = MATE_CP + cp
        return "levou xeque-mate" if n == 0 else f"leva mate em {n}"
    peoes = cp / 100
    if abs(peoes) < 0.5:
        qual = "posição equilibrada"
    elif abs(peoes) < 1.5:
        qual = "pequena vantagem" if peoes > 0 else "pequena desvantagem"
    elif abs(peoes) < 3:
        qual = "vantagem clara" if peoes > 0 else "desvantagem clara"
    else:
        qual = "vantagem decisiva" if peoes > 0 else "desvantagem decisiva"
    return f"{_decimal(peoes, sinal=True)} ({qual})"


def perda_em_texto(perda_cp: int) -> str:
    peoes = perda_cp / 100
    return f"{_decimal(peoes)} peão" if abs(peoes - 1) < 0.05 else f"{_decimal(peoes)} peões"


def descrever_lance(b: chess.Board, lance: chess.Move) -> str:
    """'cavalo de f3 para e5, capturando um peão, com xeque'. `b` = posição antes do lance."""
    if b.is_castling(lance):
        texto = "roque pequeno" if chess.square_file(lance.to_square) > 4 else "roque grande"
    else:
        peca = b.piece_type_at(lance.from_square)
        nome = NOME_PECA.get(peca, "peça")
        de, para = chess.square_name(lance.from_square), chess.square_name(lance.to_square)
        texto = f"{nome} de {de} para {para}"
        if b.is_en_passant(lance):
            texto += ", capturando um peão en passant"
        elif b.is_capture(lance):
            capturada = b.piece_type_at(lance.to_square)
            texto += f", capturando {'uma' if capturada in ARTIGO else 'um'} {NOME_PECA[capturada]}"
        if lance.promotion:
            texto += f", promovendo a {NOME_PECA[lance.promotion]}"
    if b.gives_check(lance):
        b2 = b.copy(stack=False)
        b2.push(lance)
        texto += ", com xeque-mate" if b2.is_checkmate() else ", com xeque"
    return texto


@dataclass
class FatosLance:
    """Os fatos de um lance, prontos para o prompt e para validar a resposta."""

    fen: str
    numero: str
    autor: str
    """Quem jogou: "a IA (brancas)", "você (pretas)"..."""
    lance_san: str
    descricao_lance: str
    perda_cp: int
    categoria: str
    tipo: str
    motivo: str
    nota_antes: str | None = None
    nota_depois: str | None = None
    melhor_san: str | None = None
    descricao_melhor: str | None = None
    resposta_san: str | None = None
    descricao_resposta: str | None = None
    lances: set[str] = field(default_factory=set)
    """Todos os lances (SAN) que aparecem nos fatos: os únicos que o LLM pode citar."""
    casas: set[str] = field(default_factory=set)
    """Todas as casas que aparecem nos fatos."""

    @property
    def sujeito(self) -> str:
        """Como chamar quem jogou: "a IA" ou "você"."""
        return self.autor.split(" (")[0]

    @property
    def adversario(self) -> str | None:
        """O outro lado ("você (brancas)", "a IA (pretas)"), quando quem jogou tem cor."""
        quem, _, cor = self.autor.partition(" (")
        if cor not in ("brancas)", "pretas)"):
            return None
        outro = "você" if quem == "a IA" else "a IA"
        return f"{outro} ({'pretas' if cor == 'brancas)' else 'brancas'})"

    @property
    def nome_categoria(self) -> str:
        return NOME_CATEGORIA.get(self.categoria, self.categoria)

    @property
    def nome_tipo(self) -> str:
        return NOME_TIPO.get(self.tipo, self.tipo)

    def em_texto(self) -> str:
        """Lista de fatos, uma por linha, para entrar no prompt."""
        linhas = [f"- Quem jogou: {self.autor}."]
        if self.adversario:
            linhas.append(f"- Adversário: {self.adversario}.")
        linhas.append(f"- Lance jogado: {self.numero} {self.lance_san} ({self.descricao_lance}).")
        if self.nota_antes is not None and self.nota_depois is not None:
            linhas.append(
                f"- Avaliação para quem jogou: antes {self.nota_antes}; depois {self.nota_depois}."
            )
        linhas.append(
            f"- Perda: {perda_em_texto(self.perda_cp)}. Classificação: {self.nome_categoria}. "
            f"Tipo: {self.nome_tipo}."
        )
        linhas.append(f"- O que aconteceu: {self.motivo}")
        if self.melhor_san:
            linhas.append(f"- Melhor lance era: {self.melhor_san} ({self.descricao_melhor}).")
        if self.resposta_san:
            linhas.append(
                f"- Melhor resposta do adversário depois do lance: {self.resposta_san} "
                f"({self.descricao_resposta})."
            )
        return "\n".join(linhas)

    def texto_padrao(self) -> str:
        """Explicação sem LLM, montada só com os fatos. Usada quando o LLM falha."""
        texto = f"{self.motivo}"
        if self.melhor_san:
            texto += f" O melhor era {self.melhor_san} ({self.descricao_melhor})."
        return texto


def _casas_do_lance(lance: chess.Move | None) -> set[str]:
    if lance is None:
        return set()
    return {chess.square_name(lance.from_square), chess.square_name(lance.to_square)}


def _alvos_do_garfo(b: chess.Board, casa: chess.Square, cor: chess.Color) -> list[chess.Square]:
    """Peças de `cor` atacadas pela peça em `casa` que valem mais que ela ou estão soltas."""
    atacante = b.piece_at(casa)
    if atacante is None:
        return []
    valor_atacante = _VALOR.get(atacante.piece_type, 100)
    return [
        alvo
        for alvo in b.attacks(casa)
        if b.color_at(alvo) == cor
        and b.piece_type_at(alvo) != chess.PAWN
        and (
            b.piece_type_at(alvo) == chess.KING
            or _VALOR[b.piece_type_at(alvo)] > valor_atacante
            or not b.is_attacked_by(cor, alvo)
        )
    ]


def _motivo(
    tipo: str,
    depois: chess.Board,
    cor: chess.Color,
    resposta: chess.Move | None,
    resposta_san: str | None,
    melhor_san: str | None,
) -> tuple[str, set[str]]:
    """Frase com a causa do erro, e as casas que ela cita. `depois` = após o lance."""
    casas: set[str] = set()
    if tipo == "mate_nao_visto":
        texto = "Havia um xeque-mate forçado a favor de quem jogou, e o lance deixou ele escapar."
        if melhor_san:
            texto += f" O mate começava com {melhor_san}."
        return texto, casas
    if tipo == "mate_permitido":
        texto = "O lance permitiu que o adversário forçasse o xeque-mate"
        return (texto + f", começando com {resposta_san}." if resposta_san else texto + "."), casas

    if resposta is not None and resposta in depois.legal_moves:
        casa = chess.square_name(resposta.to_square)
        alvo = depois.piece_type_at(resposta.to_square)
        if tipo in ("peca_pendurada", "troca_ruim") and alvo is not None:
            casas.add(casa)
            peca = peca_com_artigo(alvo)
            if tipo == "peca_pendurada":
                return (
                    f"O lance deixou {peca} em {casa} sem defesa: o adversário captura com "
                    f"{resposta_san} e ganha material.",
                    casas,
                )
            return (
                f"O adversário captura {peca} em {casa} com {resposta_san}, e a troca que vem "
                "depois perde material.",
                casas,
            )
        if tipo == "garfo_sofrido":
            b = depois.copy(stack=False)
            b.push(resposta)
            alvos = _alvos_do_garfo(b, resposta.to_square, cor)
            if len(alvos) >= 2:
                casas |= {chess.square_name(a) for a in alvos}
                nomes = [
                    f"{peca_com_artigo(b.piece_type_at(a))} em {chess.square_name(a)}"
                    for a in alvos
                ]
                lista = ", ".join(nomes[:-1]) + " e " + nomes[-1]
                return (
                    f"O adversário responde com {resposta_san}, um garfo: a mesma peça ataca "
                    f"{lista} ao mesmo tempo, e uma delas vai se perder.",
                    casas,
                )
    texto = "O lance não deixa nenhuma peça pendurada, mas piora a posição."
    if resposta_san:
        texto += f" A melhor resposta do adversário é {resposta_san}."
    return texto, casas


def fatos_do_lance(
    fen: str,
    lance: chess.Move,
    *,
    autor: str,
    perda_cp: int,
    categoria: str,
    tipo: str,
    melhor: chess.Move | None = None,
    resposta: chess.Move | None = None,
    nota_antes: int | None = None,
    nota_depois: int | None = None,
) -> FatosLance:
    """Monta os fatos de um lance a partir da análise. Notas do ponto de vista de quem jogou."""
    antes = chess.Board(fen)
    cor = antes.turn
    lance_san = antes.san(lance)
    descricao = descrever_lance(antes, lance)
    lances = {lance_san}
    casas = _casas_do_lance(lance)

    melhor_san = descricao_melhor = None
    if melhor is not None and melhor != lance and melhor in antes.legal_moves:
        melhor_san, descricao_melhor = antes.san(melhor), descrever_lance(antes, melhor)
        lances.add(melhor_san)
        casas |= _casas_do_lance(melhor)

    depois = antes.copy(stack=False)
    depois.push(lance)
    resposta_san = descricao_resposta = None
    if resposta is not None and resposta in depois.legal_moves:
        resposta_san = depois.san(resposta)
        descricao_resposta = descrever_lance(depois, resposta)
        lances.add(resposta_san)
        casas |= _casas_do_lance(resposta)
    else:
        resposta = None

    motivo, casas_motivo = _motivo(tipo, depois, cor, resposta, resposta_san, melhor_san)
    return FatosLance(
        fen=fen,
        numero=numero_do_lance(fen),
        autor=autor,
        lance_san=lance_san,
        descricao_lance=descricao,
        perda_cp=perda_cp,
        categoria=categoria,
        tipo=tipo,
        motivo=motivo,
        nota_antes=nota_em_texto(nota_antes) if nota_antes is not None else None,
        nota_depois=nota_em_texto(nota_depois) if nota_depois is not None else None,
        melhor_san=melhor_san,
        descricao_melhor=descricao_melhor,
        resposta_san=resposta_san,
        descricao_resposta=descricao_resposta,
        lances=lances,
        casas=casas | casas_motivo,
    )


def autor(cor: chess.Color, da_ia: bool) -> str:
    cor_txt = "brancas" if cor == chess.WHITE else "pretas"
    return f"a IA ({cor_txt})" if da_ia else f"você ({cor_txt})"
