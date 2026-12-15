"""O modo iniciante durante a partida: liga o avaliador, as regras e o tutor.

As regras moram em `analysis/` (perigo, táticas) e os textos em `tutor/`; aqui só se
decide quando chamar cada um. O avaliador é o Stockfish em profundidade baixa; sem ele,
o próprio motor faz o papel (por isso este adaptador mora aqui, e não no `tutor/`, que
não importa o `engine/`). Usado pelas duas interfaces.
"""

from __future__ import annotations

import chess

from xadrez3d.analysis.analisador import calcular_perda, tipo_do_erro
from xadrez3d.analysis.avaliador import (
    Avaliacao,
    Avaliador,
    AvaliadorComCache,
    AvaliadorStockfish,
    avaliacao_de_fim,
)
from xadrez3d.analysis.perigo import perigo_do_lance
from xadrez3d.analysis.taticas import taticas_do_lance
from xadrez3d.config import Config, ConfigIniciante
from xadrez3d.engine.busca import buscar
from xadrez3d.memory.banco import Memoria
from xadrez3d.tutor import glossario
from xadrez3d.tutor.fatos import autor, descrever_lance, fatos_do_lance, nota_em_texto
from xadrez3d.tutor.iniciante import (
    destinos,
    dica_nivel_1,
    dica_nivel_2,
    dica_nivel_3,
    texto_aviso,
    texto_destinos,
    texto_tatica,
)
from xadrez3d.tutor.tutor import Tutor

LIMIAR_ERRO_DA_IA_CP = 100
"""A partir daqui, o lance da IA é explicado como erro (com o melhor lance), não como plano."""


class AvaliadorDoMotor:
    """O motor do projeto no papel de avaliador, quando o Stockfish não está disponível."""

    def __init__(self, profundidade: int = 4, limite_tempo_s: float = 1.5) -> None:
        self.profundidade = profundidade
        self.limite_tempo_s = limite_tempo_s

    def avaliar(self, tabuleiro: chess.Board) -> Avaliacao:
        fim = avaliacao_de_fim(tabuleiro)
        if fim is not None:
            return fim
        r = buscar(tabuleiro, self.profundidade, limite_tempo_s=self.limite_tempo_s)
        nota = r.nota if tabuleiro.turn == chess.WHITE else -r.nota
        return Avaliacao(nota, r.melhor)


def avaliador_do_iniciante(config: Config) -> tuple[Avaliador, str | None]:
    """Stockfish em profundidade baixa; sem ele, o próprio motor (mais fraco, mas funciona).

    Devolve também o aviso para mostrar ao jogador quando o Stockfish não abriu."""
    try:
        return AvaliadorStockfish(config.stockfish.caminho, config.iniciante.profundidade), None
    except (FileNotFoundError, OSError) as e:
        aviso = f"Modo iniciante sem o Stockfish ({e}); as dicas e avisos usam o motor do jogo."
        return AvaliadorDoMotor(), aviso


class Assistente:
    def __init__(
        self,
        avaliador: Avaliador,
        tutor: Tutor,
        config: ConfigIniciante,
        memoria: Memoria | None = None,
        *,
        timeout_llm_s: float | None = 10,
    ) -> None:
        self.avaliador = AvaliadorComCache(avaliador)
        self.tutor = tutor
        self.config = config
        self.memoria = memoria
        self.timeout_llm_s = timeout_llm_s
        self.dica_ids: list[int] = []
        """Dicas desta partida, ligadas à partida quando ela é gravada."""
        self._nivel_dica: dict[str, int] = {}

    # ------------------------------------------------------------------ lances possíveis

    def destinos(
        self, tabuleiro: chess.Board, casa: chess.Square, digitando: bool = True
    ) -> list[str]:
        return texto_destinos(tabuleiro, casa, digitando)

    def lance_escolhido(
        self, tabuleiro: chess.Board, origem: chess.Square, destino: chess.Square
    ) -> chess.Move | None:
        """O lance da peça em `origem` para `destino` (promoção = dama); None se não existe."""
        for d in destinos(tabuleiro, origem):
            if d.lance.to_square == destino:
                return d.lance
        return None

    # ------------------------------------------------------------------ aviso

    def aviso(self, tabuleiro: chess.Board, lance: chess.Move) -> str | None:
        """'Tem certeza? ...' se o lance for perigoso; None se for seguro ou avisos desligados."""
        if not self.config.avisos:
            return None
        perigo = perigo_do_lance(tabuleiro, lance, self.avaliador, self.config.limiar_aviso_cp)
        return texto_aviso(tabuleiro, lance, perigo) if perigo else None

    # ------------------------------------------------------------------ dicas

    def dica(self, tabuleiro: chess.Board, digitando: bool = True) -> list[str]:
        """A próxima dica para esta posição: 'dica' repetida sobe do nível 1 ao 3."""
        melhor = self.avaliador.avaliar(tabuleiro).melhor_lance
        if melhor is None or melhor not in tabuleiro.legal_moves:
            return ["Não há dica para esta posição."]
        chave = tabuleiro.fen()
        nivel = min(self._nivel_dica.get(chave, 0) + 1, 3)
        self._nivel_dica[chave] = nivel
        if self.memoria is not None:
            self.dica_ids.append(self.memoria.registrar_dica(fen=chave, nivel=nivel, lance=melhor))
        if nivel == 1:
            return [
                f"Dica 1 de 3: {dica_nivel_1(tabuleiro, melhor)}",
                "(Digite 'dica' de novo para uma dica maior.)"
                if digitando
                else "(Clique em Dica de novo para uma dica maior.)",
            ]
        if nivel == 2:
            ideia = dica_nivel_2(tabuleiro, melhor, taticas_do_lance(tabuleiro, melhor))
            mais = (
                "(Mais uma 'dica' mostra o lance.)"
                if digitando
                else "(Mais um clique em Dica mostra o lance.)"
            )
            return [f"Dica 2 de 3: {ideia}", mais]
        linhas = [f"Dica 3 de 3: {dica_nivel_3(tabuleiro, melhor)}"]
        fatos = self._fatos_do_lance_sugerido(tabuleiro, melhor)
        frase = self.tutor.comentar_fatos(
            fatos,
            pedido="Explique para um iniciante, em 1 frase, por que esse lance é bom.",
            tamanho="1 frase",
            max_frases=1,
            timeout_s=self.timeout_llm_s,
        )
        if frase:
            linhas.append(f"  {frase}")
        return linhas

    def _fatos_do_lance_sugerido(self, tabuleiro: chess.Board, lance: chess.Move) -> str:
        cor = tabuleiro.turn
        depois = tabuleiro.copy()
        depois.push(lance)
        nota = self.avaliador.avaliar(depois).nota(cor)
        linhas = [
            f"- Lance sugerido (o melhor segundo a análise): {tabuleiro.san(lance)} "
            f"({descrever_lance(tabuleiro, lance)}).",
            f"- Avaliação depois dele, para quem joga: {nota_em_texto(nota)}.",
        ]
        for t in taticas_do_lance(tabuleiro, lance):
            linhas.append(f"- Tática: {texto_tatica(depois, t, sua=True)}")
        return "\n".join(linhas)

    # ------------------------------------------------------------------ táticas

    def taticas(self, antes: chess.Board, lance: chess.Move, cor_jogador: chess.Color) -> list[str]:
        """Aponta as táticas que `lance` criou ("Boa: garfo!" ou "Cuidado: garfo!"), cada uma
        seguida da frase do LLM, se houver."""
        linhas = []
        for texto, quem, tipo in self.textos_das_taticas(antes, lance, cor_jogador):
            linhas.append(texto)
            frase = self.frase_da_tatica(texto, quem, tipo)
            if frase:
                linhas.append(f"  {frase}")
        return linhas

    def textos_das_taticas(
        self, antes: chess.Board, lance: chess.Move, cor_jogador: chess.Color
    ) -> list[tuple[str, str, str]]:
        """(texto, quem fez, tipo) de cada tática, só com regras: instantâneo, sem o LLM."""
        if not self.config.taticas:
            return []
        depois = antes.copy(stack=False)
        depois.push(lance)
        return [
            (
                texto_tatica(depois, t, sua=t.cor == cor_jogador),
                "o jogador" if t.cor == cor_jogador else "a IA",
                t.tipo,
            )
            for t in taticas_do_lance(antes, lance)
        ]

    def frase_da_tatica(self, texto: str, quem: str, tipo: str) -> str | None:
        """Uma frase do LLM sobre a tática (lenta: chame fora da thread da tela)."""
        verbete = glossario.buscar(tipo)
        definicao = f"\n- Definição: {verbete.texto}" if verbete else ""
        return self.tutor.comentar_fatos(
            f"- Quem fez a tática: {quem}.\n- O que aconteceu: {texto}{definicao}",
            pedido=(
                "Explique para um iniciante, em 1 frase, por que essa tática é perigosa "
                "para quem a sofre."
            ),
            tamanho="1 frase",
            max_frases=1,
            timeout_s=self.timeout_llm_s,
        )

    # ------------------------------------------------------------------ explicar o lance da IA

    def explicar_lance_ia(self, tabuleiro: chess.Board, cor_ia: chess.Color) -> list[str]:
        """Explica o último lance da IA em `tabuleiro` (com o histórico)."""
        if not tabuleiro.move_stack:
            return ["A IA ainda não jogou."]
        b = tabuleiro.copy()
        lance = b.pop()
        if b.turn != cor_ia:
            return ["O último lance foi seu; a IA ainda não respondeu."]
        depois = b.copy()
        depois.push(lance)
        antes_av, depois_av = self.avaliador.avaliar(b), self.avaliador.avaliar(depois)
        perda = calcular_perda(lance, antes_av, depois_av, cor_ia)
        san = b.san(lance)

        if perda >= LIMIAR_ERRO_DA_IA_CP and antes_av.melhor_lance is not None:
            fatos = fatos_do_lance(
                b.fen(),
                lance,
                autor=autor(cor_ia, da_ia=True),
                perda_cp=perda,
                categoria="erro_grave" if perda >= 300 else "erro",
                tipo=tipo_do_erro(b, lance, antes_av, depois_av),
                melhor=antes_av.melhor_lance,
                resposta=depois_av.melhor_lance,
                nota_antes=antes_av.nota(cor_ia),
                nota_depois=depois_av.nota(cor_ia),
            )
            exp = self.tutor.explicar(fatos)
            return [f"A IA jogou {san}, e não foi um bom lance:", f"  {exp.texto}"]

        taticas = [texto_tatica(depois, t, sua=False) for t in taticas_do_lance(b, lance)]
        melhor = antes_av.melhor_lance
        foi_o_melhor = melhor is None or melhor == lance
        linhas_fatos = [
            f"- Quem jogou: {autor(cor_ia, da_ia=True)}.",
            f"- Lance: {san} ({descrever_lance(b, lance)}).",
            f"- Avaliação para a IA depois do lance: {nota_em_texto(depois_av.nota(cor_ia))}.",
            "- Era o melhor lance segundo a análise."
            if foi_o_melhor
            else "- Não era o melhor lance, mas a diferença é pequena.",
            *(f"- Tática criada: {t}" for t in taticas),
        ]
        padrao = f"A IA jogou {san} ({descrever_lance(b, lance)})."
        if foi_o_melhor:
            padrao += " Era o melhor lance segundo a análise."
        linhas = [padrao, *taticas]
        frase = self.tutor.comentar_fatos(
            "\n".join(linhas_fatos),
            pedido=(
                "Explique para um iniciante, em 2 frases, o que a IA fez com esse lance e "
                "por que ele é bom para ela. Chame quem jogou de 'a IA' e o adversário de 'você'."
            ),
            tamanho="2 frases",
            timeout_s=self.timeout_llm_s,
        )
        if frase:
            linhas.append(f"  {frase}")
        return linhas

    # ------------------------------------------------------------------ fim da partida

    def ligar_dicas(self, partida_id: int | None) -> None:
        """Liga as dicas desta partida à partida gravada no banco."""
        if self.memoria is not None and partida_id is not None and self.dica_ids:
            self.memoria.ligar_dicas(self.dica_ids, partida_id)
        self.dica_ids = []
