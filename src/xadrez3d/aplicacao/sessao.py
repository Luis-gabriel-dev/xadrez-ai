"""Liga a interface de texto à memória, à análise e ao tutor: o que fazer quando a
partida acaba, o resumo e as estatísticas. As regras em si moram em `analysis/`,
`engine/` e `tutor/`.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass

import chess

from xadrez3d.analysis.analisador import Limiares
from xadrez3d.analysis.avaliador import Avaliador, AvaliadorStockfish
from xadrez3d.analysis.pos_partida import registrar_e_analisar
from xadrez3d.aplicacao.modelos import cliente_da_config
from xadrez3d.config import Config
from xadrez3d.core.partida import Partida
from xadrez3d.engine import aprendizado
from xadrez3d.engine.niveis import NOMES_NIVEIS, ParametrosForca, parametros_do_nivel
from xadrez3d.memory.banco import EstatisticaPartida, Memoria
from xadrez3d.tutor import Personalidade, Tutor
from xadrez3d.tutor.busca import BuscaLicoes, ClienteEmbeddings, texto_do_erro
from xadrez3d.tutor.fatos import FatosLance

NOMES_TIPOS = {
    "mate_nao_visto": "mate não visto",
    "mate_permitido": "mate permitido",
    "peca_pendurada": "peça pendurada",
    "troca_ruim": "troca ruim",
    "garfo_sofrido": "garfo sofrido",
    "posicional": "posicional",
}

CriarAvaliador = Callable[[], Avaliador]
MINIMO_BUSCA = 0.4
"""Na busca à mão, abaixo disto (cosseno) a lição não tem a ver com o texto buscado."""


def tutor_da_config(config: Config, modelo: str | None = None) -> Tutor:
    """Tutor ligado ao Ollama, com modelos, temperaturas e timeouts da configuração.

    `modelo`: usa este antes dos da configuração (só nesta execução)."""
    ol, tu = config.ollama, config.tutor
    return Tutor(
        cliente_da_config(config, modelo),
        temperatura=ol.temperatura,
        temperatura_personalidade=tu.temperatura_personalidade,
        timeout_personalidade_s=tu.timeout_personalidade_s,
    )


@dataclass
class Forca:
    """Como a IA vai jogar nesta partida."""

    modo: str  # "fixo" ou "aprende"
    nivel: int
    parametros: ParametrosForca

    @property
    def descricao(self) -> str:
        base = f"nível {self.nivel} ({NOMES_NIVEIS[self.nivel]})"
        return f"IA que aprende, hoje no {base}" if self.modo == "aprende" else f"IA {base}"


class Sessao:
    def __init__(
        self,
        config: Config,
        memoria: Memoria,
        criar_avaliador: CriarAvaliador | None = None,
        tutor: Tutor | None = None,
        embeddings: ClienteEmbeddings | None = None,
    ) -> None:
        """`tutor=None`: sem LLM (o resumo sai só com os textos montados a partir dos fatos).
        `embeddings=None`: a busca nas lições fica só por palavras."""
        self.config = config
        self.memoria = memoria
        self.busca = BuscaLicoes(memoria, embeddings)
        self._criar_avaliador = criar_avaliador or self._stockfish
        self.tutor = tutor or Tutor(None)
        self.ultima_partida_id: int | None = None
        """Id da partida analisada pelo último `ao_terminar` (None se não analisou)."""
        self.aquecimento: threading.Thread | None = None
        """A última thread que carregou o modelo do tutor."""
        self._avaliador_em_uso: Avaliador | None = None
        """O Stockfish da análise que está rodando, para `interromper()` poder fechá-lo."""

    def _stockfish(self) -> Avaliador:
        return AvaliadorStockfish(self.config.stockfish.caminho, self.config.stockfish.profundidade)

    @property
    def memoria_para_motor(self) -> Memoria | None:
        return self.memoria if self.config.aprendizado.usar_memoria else None

    def forca(self, nivel: int | None) -> Forca:
        """`nivel=None` = modo "IA que aprende", com nível e parâmetros vindos do banco."""
        if nivel is None:
            n, params = aprendizado.parametros_atuais(self.memoria)
            return Forca("aprende", n, params)
        return Forca("fixo", nivel, parametros_do_nivel(nivel))

    def personalidade(self) -> Personalidade | None:
        """Comentários da IA durante a partida, se ligados e se há LLM."""
        if not self.config.tutor.personalidade or self.tutor.cliente is None:
            return None
        return Personalidade(
            self.tutor, self.memoria, max_comentarios=self.config.tutor.max_comentarios
        )

    # ------------------------------------------------------------------ fim de partida

    def aquecer_tutor(self) -> threading.Thread | None:
        """Carrega o modelo do tutor numa thread, sem segurar o jogo. None se não há o que
        carregar (sem LLM, ou um cliente que não sabe aquecer)."""
        aquecer = getattr(self.tutor.cliente, "aquecer", None)
        if aquecer is None or getattr(self.tutor.cliente, "fora_do_ar", False):
            return None
        self.aquecimento = threading.Thread(target=aquecer, name="aquecer-tutor", daemon=True)
        self.aquecimento.start()
        return self.aquecimento

    def ao_terminar(self, partida: Partida, forca: Forca, cor_ia: chess.Color) -> list[str]:
        """Grava e analisa a partida, atualiza a progressão e as lições.

        Devolve as linhas para mostrar ao jogador.
        """
        self.ultima_partida_id = None
        tabuleiro = partida.tabuleiro
        cor_ia_jogou = any(
            (i % 2 == 0) == (tabuleiro.root().turn == cor_ia) for i in range(len(partida.lances))
        )
        if not cor_ia_jogou:
            return []
        self.aquecer_tutor()  # o modelo carrega enquanto o Stockfish analisa

        try:
            avaliador = self._criar_avaliador()
        except (FileNotFoundError, OSError) as e:
            return [f"Partida não analisada: {e}"]
        self._avaliador_em_uso = avaliador

        an = self.config.analise
        try:
            resumo = registrar_e_analisar(
                self.memoria,
                tabuleiro,
                pgn=partida.pgn(),
                resultado=(partida.fim().resultado if partida.fim() else "*"),
                nivel=forca.nivel,
                modo=forca.modo,
                cor_ia=cor_ia,
                avaliador=avaliador,
                limiares=Limiares(an.imprecisao, an.erro, an.erro_grave),
            )
        finally:
            self._avaliador_em_uso = None
            _fechar(avaliador)

        c = resumo.contagem()
        linhas = [
            f"Análise da IA: {resumo.lances_ia} lance{'s' if resumo.lances_ia != 1 else ''}, "
            f"{c['erro_grave']} erros graves, "
            f"{c['erro']} erros, {c['imprecisao']} imprecisões "
            f"(perda média {resumo.perda_media_cp:.0f} cp)."
        ]
        for e in resumo.graves:
            numero = e.meio_lance // 2 + 1
            b = chess.Board(e.fen)
            melhor = f", melhor era {b.san(e.melhor_lance)}" if e.melhor_lance else ""
            linhas.append(
                f"  Lance {numero}: {b.san(e.lance)} perdeu {e.perda_cp} cp "
                f"({NOMES_TIPOS.get(e.tipo, e.tipo)}{melhor})."
            )
        if resumo.novos:
            linhas.append(f"A IA guardou {resumo.novos} erro(s) novo(s) na memória.")
        cj = {"imprecisao": 0, "erro": 0, "erro_grave": 0}
        for e in resumo.erros_jogador:
            cj[e.categoria] += 1
        linhas.append(
            f"Seus lances: {cj['erro_grave']} erros graves, {cj['erro']} erros, "
            f"{cj['imprecisao']} imprecisões."
        )
        self.ultima_partida_id = resumo.partida_id

        if forca.modo == "aprende":
            ap = self.config.aprendizado
            motivo = aprendizado.atualizar_progressao(
                self.memoria,
                partidas_para_subir=ap.partidas_para_subir,
                max_graves_por_100=ap.max_graves_por_100,
                subir_ao_esgotar=ap.subir_ao_esgotar,
                limiar_padrao=ap.limiar_padrao,
            )
            if motivo:
                linhas.append(f"Progresso da IA: {motivo}")

        novas = self.tutor.escrever_licoes(self.memoria, self.config.tutor.erros_por_licao)
        for licao in novas:
            tipo = NOMES_TIPOS.get(licao.tipo, licao.tipo)
            linhas.append(f'Nova lição da IA ({tipo}): "{licao.texto}"')
        if novas:
            self.busca.indexar()  # já deixa as lições novas prontas para a busca
        return linhas

    def interromper(self) -> None:
        """Fecha o Stockfish de uma análise em andamento (ao sair do jogo no meio dela).

        Sem isso, o processo não termina: o python-chess segura a saída enquanto houver
        um motor aberto."""
        avaliador, self._avaliador_em_uso = self._avaliador_em_uso, None
        if avaliador is not None:
            _fechar(avaliador)

    # ------------------------------------------------------------------ resumo

    def linhas_resumo(self, partida_id: int | None = None) -> list[str]:
        """Resumo pós-partida com os momentos decisivos. Sem id, a última partida analisada."""
        if partida_id is None:
            todas = self.memoria.estatisticas()
            if not todas:
                return ["Nenhuma partida analisada ainda."]
            info = todas[-1]
        else:
            achadas = self.memoria.estatisticas(partida_id)
            if not achadas:
                return [f"A partida {partida_id} não existe ou não foi analisada."]
            info = achadas[0]

        lances = self.memoria.lances_da_partida(info.partida_id)
        if not lances and self.memoria.total_ocorrencias(info.partida_id):
            return [
                f"A partida {info.partida_id} foi analisada antes de o resumo existir "
                "e não tem os detalhes dos lances."
            ]
        # Só as lições de antes da partida: "a IA já sabia disso e errou mesmo assim".
        anteriores = [x for x in self.memoria.licoes() if x.criada_em < info.data]
        limiar = self.config.tutor.similaridade_licao

        def lembrar(fatos: FatosLance):
            achado = self.busca.mais_parecida(texto_do_erro(fatos), limiar, anteriores)
            return achado.licao if achado else None

        linhas = self.tutor.resumo(
            info,
            lances,
            n=self.config.tutor.momentos_resumo,
            lembrar=lembrar if anteriores else None,
        )
        cliente = self.tutor.cliente
        if cliente is not None and getattr(cliente, "fora_do_ar", False):
            linhas.append("")
            linhas.append(
                f"(Tutor indisponível: {cliente.ultimo_erro}. "
                "As explicações acima foram montadas só com a análise.)"
            )
        elif cliente is not None and getattr(cliente, "pulados", None):
            linhas.append("")
            linhas.append(
                f"(Tutor usando o modelo reserva {cliente.modelo}: {cliente.pulados[-1]}.)"
            )
        return linhas

    # ------------------------------------------------------------------ lições

    def linhas_busca_licoes(self, texto: str, n: int = 3) -> list[str]:
        """As lições da IA mais parecidas com `texto` (`xadrez --licoes TEXTO`)."""
        if not self.memoria.licoes():
            return ["A IA ainda não escreveu nenhuma lição."]
        resultado = self.busca.buscar(texto, n, minimo=MINIMO_BUSCA)
        if resultado.por_significado:
            linhas = [f'Lições mais parecidas com "{texto}":']
        else:
            linhas = [
                f"Busca só por palavras ({resultado.motivo}).",
                f'Lições com palavras de "{texto}":',
            ]
        if not resultado.achados:
            return [*linhas, "  Nenhuma lição parecida."]
        for a in resultado.achados:
            tipo = NOMES_TIPOS.get(a.licao.tipo, a.licao.tipo)
            linhas.append(
                f'  {a.similaridade:.0%}  {a.licao.criada_em[:10]} ({tipo}): "{a.licao.texto}"'
            )
        return linhas

    # ------------------------------------------------------------------ estatísticas

    def linhas_estatisticas(self, ultimas: int = 20) -> list[str]:
        stats = self.memoria.estatisticas()
        if not stats:
            return ["Nenhuma partida analisada ainda."]
        mostradas = stats[-ultimas:]
        linhas = [
            f"Erros graves da IA por partida (últimas {len(mostradas)} de {len(stats)}):",
            "  nº   data        modo     nível  result.  lances  graves  /100  repet.  perda média",
        ]
        for s in mostradas:
            linhas.append(
                f"  {s.partida_id:<4} {s.data[:10]}  {s.modo:<7}  {s.nivel:^5}  {s.resultado:^7}  "
                f"{s.lances_ia:>6}  {s.erros_graves:>6}  {_por_100([s]):>4.1f}  "
                f"{s.erros_graves_repetidos:>6}  {s.perda_media_cp:>8.0f} cp  "
                + "#"
                * s.erros_graves
            )
        metade = len(stats) // 2
        if metade >= 2:
            a, b = stats[:metade], stats[metade:]
            linhas.append(
                f"Erros graves por 100 lances da IA: primeira metade {_por_100(a):.1f}, "
                f"segunda metade {_por_100(b):.1f} "
                f"(por partida: {_por_partida(a):.1f} e {_por_partida(b):.1f})."
            )
        estado = aprendizado.estado_atual(self.memoria)
        linhas.append(
            f"IA que aprende: nível {estado.nivel} ({NOMES_NIVEIS[estado.nivel]})"
            + (f". Última mudança: {estado.motivo}" if estado.motivo else ".")
        )
        linhas.append(f"Erros guardados na memória: {self.memoria.total_erros()}.")
        licoes = self.memoria.licoes()
        if licoes:
            linhas.append(f"Lições da IA ({len(licoes)}):")
            for licao in licoes[-5:]:
                tipo = NOMES_TIPOS.get(licao.tipo, licao.tipo)
                linhas.append(f'  {licao.criada_em[:10]} ({tipo}): "{licao.texto}"')
        dicas = self.memoria.dicas_por_nivel()
        if dicas:
            por_nivel = ", ".join(f"nível {n}: {dicas[n]}" for n in sorted(dicas))
            linhas.append(f"Dicas pedidas no modo iniciante: {sum(dicas.values())} ({por_nivel}).")
        return linhas


def _fechar(avaliador: Avaliador) -> None:
    fechar = getattr(avaliador, "fechar", None)
    if fechar is not None:
        try:
            fechar()
        except Exception:  # já fechado, ou fechado por `interromper` no meio da análise
            pass


def _por_100(stats: list[EstatisticaPartida]) -> float:
    lances = sum(s.lances_ia for s in stats)
    return 100 * sum(s.erros_graves for s in stats) / lances if lances else 0.0


def _por_partida(stats: list[EstatisticaPartida]) -> float:
    return sum(s.erros_graves for s in stats) / len(stats) if stats else 0.0
