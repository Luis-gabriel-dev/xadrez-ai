"""A partida das telas 3D (Ursina e Godot), sem nada de tela: dá para testar o jogo todo
sem janela.

A cena só lê o estado daqui (peças, destaques, mensagens, histórico) e repassa os cliques.
O que é lento (motor, Stockfish, LLM, banco) vai para `Tarefas` e volta pela fila.
"""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import chess

from xadrez3d.aplicacao import sons
from xadrez3d.aplicacao.assistente import Assistente
from xadrez3d.aplicacao.sessao import Forca
from xadrez3d.aplicacao.tarefas import Tarefas
from xadrez3d.core.aberturas import nome_da_abertura
from xadrez3d.core.partida import FimDeJogo, Partida
from xadrez3d.core.relogio import Relogio
from xadrez3d.engine.motor import FonteDeErros, escolher_lance
from xadrez3d.engine.niveis import ParametrosForca
from xadrez3d.engine.tempo import com_relogio
from xadrez3d.tutor import Personalidade

EscolherLance = Callable[
    [chess.Board, ParametrosForca, random.Random, FonteDeErros | None], chess.Move
]

PROMOCOES = (chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT)
POUCO_TEMPO_S = 10
"""Com o relógio, o som de aviso toca uma vez quando o tempo do jogador fica abaixo disto."""


@dataclass(frozen=True)
class Mensagem:
    texto: str
    tipo: str
    """"ia" (fala da IA), "tutor", "aviso", "tatica", "abertura", "info" ou "erro"."""


def tipo_do_destino(tabuleiro: chess.Board, lance: chess.Move) -> str:
    """Como destacar a casa de destino: "roque", "captura", "promocao" ou "normal"."""
    if tabuleiro.is_castling(lance):
        return "roque"
    if lance.promotion:
        return "promocao"
    if tabuleiro.is_capture(lance):
        return "captura"
    return "normal"


def juntar_destinos_simples(linhas: list[str]) -> list[str]:
    """Põe numa linha só os destinos sem nada especial ("a2, a3, a4"), para caber no painel.

    Os que têm algo a dizer (captura, xeque, roque...) continuam um por linha."""
    simples = [linha.strip() for linha in linhas if len(linha.strip()) == 2]
    if len(simples) < 2:
        return linhas
    resto = [linha for linha in linhas if len(linha.strip()) != 2]
    return [resto[0], "  " + ", ".join(simples), *resto[1:]]


def historico_san(tabuleiro: chess.Board) -> list[str]:
    """Os lances da partida em linhas "1. e4 e5", começando de onde a partida começou."""
    b = tabuleiro.root()
    linhas: list[str] = []
    for lance in tabuleiro.move_stack:
        san = b.san(lance)
        if b.turn == chess.WHITE:
            linhas.append(f"{b.fullmove_number}. {san}")
        elif not linhas:
            linhas.append(f"{b.fullmove_number}... {san}")
        else:
            linhas[-1] += f" {san}"
        b.push(lance)
    return linhas


class Controlador:
    def __init__(
        self,
        *,
        forca: Forca,
        cor_jogador: chess.Color,
        tarefas: Tarefas,
        escolher: EscolherLance = escolher_lance,
        rng: random.Random | None = None,
        memoria: FonteDeErros | None = None,
        assistente: Assistente | None = None,
        personalidade: Personalidade | None = None,
        ao_terminar: Callable[[Partida], list[str]] | None = None,
        resumir: Callable[[], list[str] | None] | None = None,
        pasta_partidas: Path | None = None,
        fen: str | None = None,
        nome_jogador: str = "Jogador",
        relogio: Relogio | None = None,
        tocar: Callable[[str], None] | None = None,
    ) -> None:
        """`ao_terminar`: grava e analisa a partida (roda na thread de trabalho).
        `nome_jogador`: como o jogador aparece no PGN (o nome do perfil). `relogio`: partida
        com tempo; quem zerar perde. `tocar`: recebe o nome de um som de `aplicacao.sons`
        (lance, captura, xeque, roque, fim, aviso) quando ele deve tocar."""
        self.forca = forca
        self.cor_jogador = cor_jogador
        self.tarefas = tarefas
        self.escolher = escolher
        self.rng = rng or random.Random()
        self.memoria = memoria
        self.assistente = assistente
        self.personalidade = personalidade
        self.ao_terminar = ao_terminar
        self.resumir = resumir
        self.pasta_partidas = pasta_partidas
        self.relogio = relogio
        self.tocar = tocar
        self._avisou_tempo = False

        nome_ia = forca.descricao
        self.partida = Partida(
            fen,
            brancas=nome_jogador if cor_jogador == chess.WHITE else nome_ia,
            pretas=nome_ia if cor_jogador == chess.WHITE else nome_jogador,
            cabecalhos={
                "NivelIA": str(forca.nivel),
                "ModoIA": forca.modo,
                "CorIA": "brancas" if cor_jogador == chess.BLACK else "pretas",
                "Interface": "3D",
                **({"TimeControl": relogio.controle.pgn} if relogio else {}),
            },
        )

        self.selecionada: chess.Square | None = None
        self.destinos: dict[chess.Square, chess.Move] = {}
        """Destinos da peça escolhida (a promoção aparece uma vez, como dama)."""
        self.texto_selecao: list[str] = []
        """No modo iniciante, o que cada destino faz (roque, en passant...)."""
        self.promocao: chess.Move | None = None
        """Promoção esperando a escolha da peça."""
        self.confirmacao: tuple[chess.Move, str] | None = None
        """Lance perigoso esperando "jogar mesmo assim?", com o texto do aviso."""
        self.mensagens: list[Mensagem] = []
        self.versao = 0
        """Sobe a cada mudança no tabuleiro: a cena sincroniza as peças quando ela muda."""
        self.ultimo: tuple[chess.Board, chess.Move] | None = None
        """O último lance e a posição antes dele, para a cena animar."""
        self.pensando = False
        self.verificando = False
        self.encerrada = False
        self.fim: FimDeJogo | None = None
        self.analisando = False
        self.linhas_fim: list[str] = []
        self.resumo: list[str] | None = None
        self.preparando_resumo = False
        self.caminho_pgn: Path | None = None
        self._geracao = 0
        """Muda no desfazer, para descartar um resultado que chegue atrasado."""
        self.abertura: str | None = nome_da_abertura(self.tabuleiro)
        """Nome da abertura da partida, pelo livro (um dado, não vem do LLM)."""

    # ------------------------------------------------------------------ leitura

    @property
    def tabuleiro(self) -> chess.Board:
        return self.partida.tabuleiro

    @property
    def vez_do_jogador(self) -> bool:
        return self.partida.vez == self.cor_jogador and not self.encerrada

    @property
    def bloqueado(self) -> bool:
        """Cliques no tabuleiro não valem agora."""
        return (
            not self.vez_do_jogador
            or self.pensando
            or self.verificando
            or self.promocao is not None
            or self.confirmacao is not None
        )

    @property
    def historico(self) -> list[str]:
        return historico_san(self.tabuleiro)

    def tempos(self) -> tuple[float, float] | None:
        """(segundos do jogador, segundos da IA), ou None sem relógio."""
        if self.relogio is None:
            return None
        return (
            self.relogio.restante(self.cor_jogador),
            self.relogio.restante(not self.cor_jogador),
        )

    def situacao(self) -> str:
        """A linha de situação do painel. "IA pensando" vem sem os pontinhos: a tela anima."""
        if self.encerrada:
            return self.fim.descricao() if self.fim else "Partida encerrada."
        if self.pensando:
            return "IA pensando"
        if self.verificando:
            return "Conferindo o lance..."
        if self.promocao is not None:
            return "Escolha a peça da promoção"
        if self.confirmacao is not None:
            return "Confirme o lance"
        return "Sua vez (xeque!)" if self.tabuleiro.is_check() else "Sua vez"

    def casa_em_xeque(self) -> chess.Square | None:
        """A casa do rei em xeque agora, para a tela destacar."""
        t = self.tabuleiro
        return t.king(t.turn) if t.is_check() else None

    def texto_da_analise(self) -> str:
        """O que a tela de fim mostra sobre a análise do Stockfish."""
        if self.analisando:
            return "Analisando a partida com o Stockfish..."
        if self.linhas_fim:
            return "\n".join(self.linhas_fim[:8])
        if not self.partida.lances:
            return "Partida sem lances: nada para analisar."
        return "A IA não chegou a jogar: não há lances dela para analisar."

    @property
    def pode_pedir_resumo(self) -> bool:
        return (
            self.resumir is not None
            and bool(self.linhas_fim)
            and not self.analisando
            and self.resumo is None
        )

    def tipos_dos_destinos(self) -> dict[chess.Square, str]:
        t = self.tabuleiro
        return {casa: tipo_do_destino(t, lance) for casa, lance in self.destinos.items()}

    def _dizer(self, texto: str | None, tipo: str) -> None:
        if texto:
            self.mensagens.append(Mensagem(texto, tipo))

    def _tocar(self, som: str) -> None:
        if self.tocar is not None:
            self.tocar(som)

    def _falhou(self, erro: BaseException) -> None:
        self._dizer(f"Algo deu errado: {erro}", "erro")

    # ------------------------------------------------------------------ começo

    def iniciar(self) -> None:
        if self.personalidade is not None:
            p = self.personalidade
            self.tarefas.enviar(
                lambda: p.inicio(self.forca.descricao), lambda t: self._dizer(t, "ia"), self._falhou
            )
        if self.relogio is not None and not self.partida.terminou:
            self.relogio.iniciar(self.partida.vez)
        if not self.partida.terminou and self.partida.vez != self.cor_jogador:
            self._vez_da_ia()

    def atualizar(self) -> None:
        """Chamado a cada quadro pela cena: traz os resultados da thread de trabalho e
        confere o relógio."""
        self.tarefas.processar()
        self._conferir_tempo()

    def _conferir_tempo(self) -> bool:
        """Se o tempo de alguém zerou, encerra a partida por tempo e devolve True."""
        if self.relogio is None or self.encerrada:
            return False
        cor = self.relogio.estourou()
        if cor is None:
            self._avisar_pouco_tempo()
            return False
        self.partida.encerrar_por_tempo(cor)
        self._geracao += 1  # um lance da IA que chegue depois não vale
        self.pensando = self.verificando = False
        self.promocao = self.confirmacao = None
        self._terminar()
        return True

    def _avisar_pouco_tempo(self) -> None:
        r = self.relogio
        if (
            self._avisou_tempo
            or r.controle.inicial_s <= 2 * POUCO_TEMPO_S
            or r.restante(self.cor_jogador) >= POUCO_TEMPO_S
        ):
            return
        self._avisou_tempo = True
        self._tocar(sons.AVISO)

    # ------------------------------------------------------------------ cliques

    def _limpar_selecao(self) -> None:
        self.selecionada = None
        self.destinos = {}
        self.texto_selecao = []

    def clicar(self, casa: chess.Square | None) -> None:
        if self.bloqueado:
            return
        t = self.tabuleiro
        if casa is None:
            self._limpar_selecao()
            return
        if self.selecionada is not None and casa in self.destinos:
            lance = self.destinos[casa]
            if lance.promotion:
                self.promocao = lance
                return
            self._tentar_jogar(lance)
            return
        peca = t.piece_at(casa)
        if peca is None or peca.color != self.cor_jogador or casa == self.selecionada:
            self._limpar_selecao()
            return
        self.selecionada = casa
        self.destinos = {}
        for lance in t.legal_moves:
            if lance.from_square == casa and lance.promotion in (None, chess.QUEEN):
                self.destinos[lance.to_square] = lance
        self.texto_selecao = (
            juntar_destinos_simples(self.assistente.destinos(t, casa, digitando=False))
            if self.assistente
            else []
        )

    def escolher_promocao(self, tipo: chess.PieceType) -> None:
        if self.promocao is None or tipo not in PROMOCOES:
            return
        lance = chess.Move(self.promocao.from_square, self.promocao.to_square, tipo)
        self.promocao = None
        self._tentar_jogar(lance)

    def cancelar_promocao(self) -> None:
        self.promocao = None

    # ------------------------------------------------------------------ jogar

    def _tentar_jogar(self, lance: chess.Move) -> None:
        """No modo iniciante, confere o perigo antes (na thread de trabalho)."""
        if self.assistente is None or not self.assistente.config.avisos:
            self._jogar(lance)
            return
        self.verificando = True
        antes, assistente, geracao = self.tabuleiro, self.assistente, self._geracao

        def pronto(aviso: str | None) -> None:
            self.verificando = False
            if geracao != self._geracao:
                return
            if aviso:
                self.confirmacao = (lance, aviso)
                self._tocar(sons.AVISO)
            else:
                self._jogar(lance)

        def falhou(erro: BaseException) -> None:
            self.verificando = False
            self._falhou(erro)
            self._jogar(lance)  # sem o aviso, o jogo segue

        self.tarefas.enviar(lambda: assistente.aviso(antes, lance), pronto, falhou)

    def responder_aviso(self, jogar: bool) -> None:
        if self.confirmacao is None:
            return
        lance, _ = self.confirmacao
        self.confirmacao = None
        if jogar:
            self._jogar(lance)
        else:
            self._limpar_selecao()
            self._dizer("Lance cancelado. Escolha outro (ou peça uma dica).", "info")

    def _aplicar(self, lance: chess.Move) -> chess.Board:
        """Joga o lance na partida e avisa a cena. Devolve a posição de antes."""
        antes = self.tabuleiro
        self.partida.fazer_lance(lance)
        self._tocar(sons.som_do_lance(antes, lance))
        if self.relogio is not None:
            self.relogio.apertar()
        self.ultimo = (antes, lance)
        self.versao += 1
        self._limpar_selecao()
        nome = nome_da_abertura(self.tabuleiro)
        if nome and nome != self.abertura:
            texto = f"Abertura: {nome}."
            if self.mensagens and self.mensagens[-1].tipo == "abertura":
                # O nome ficou mais preciso: troca a fala, para não encher o balão.
                self.mensagens[-1] = Mensagem(texto, "abertura")
            else:
                self._dizer(texto, "abertura")
        self.abertura = nome
        return antes

    def _taticas(self, antes: chess.Board, lance: chess.Move) -> None:
        """O texto das táticas sai na hora; a frase do LLM vem depois, pela fila."""
        if self.assistente is None:
            return
        assistente = self.assistente
        for texto, quem, tipo in assistente.textos_das_taticas(antes, lance, self.cor_jogador):
            self._dizer(texto, "tatica")
            self.tarefas.enviar(
                lambda texto=texto, quem=quem, tipo=tipo: assistente.frase_da_tatica(
                    texto, quem, tipo
                ),
                lambda frase: self._dizer(frase, "tutor"),
                self._falhou,
            )

    def _jogar(self, lance: chess.Move) -> None:
        if self._conferir_tempo():  # o tempo zerou antes do lance: ele não vale
            return
        antes = self._aplicar(lance)
        if self.partida.terminou:
            self._taticas(antes, lance)
            self._terminar()
            return
        self._vez_da_ia()  # a IA começa a pensar antes das frases do LLM
        self._taticas(antes, lance)

    # ------------------------------------------------------------------ IA

    def _vez_da_ia(self) -> None:
        self.pensando = True
        antes, geracao = self.tabuleiro, self._geracao
        params, rng, memoria, escolher = (
            self.forca.parametros,
            self.rng,
            self.memoria,
            self.escolher,
        )
        if self.relogio is not None:
            params = com_relogio(
                params,
                self.relogio.restante(not self.cor_jogador),
                self.relogio.controle.incremento_s,
            )

        def pronto(lance: chess.Move) -> None:
            self.pensando = False
            if geracao != self._geracao or self.encerrada or self._conferir_tempo():
                return
            self._aplicar(lance)
            if self.personalidade is not None:
                p = self.personalidade
                self.tarefas.enviar(
                    lambda: p.depois_do_lance_da_ia(antes, lance),
                    lambda t: self._dizer(t, "ia"),
                    self._falhou,
                )
            self._taticas(antes, lance)
            if self.partida.terminou:
                self._terminar()

        def falhou(erro: BaseException) -> None:
            self.pensando = False
            self._falhou(erro)

        self.tarefas.enviar(lambda: escolher(antes, params, rng, memoria), pronto, falhou)

    # ------------------------------------------------------------------ painel

    def desfazer(self) -> bool:
        """Volta até a vez do jogador, como no terminal. False se não havia o que desfazer."""
        if self.encerrada or self.pensando or self.verificando:
            return False
        jogador_comecou = self.tabuleiro.root().turn == self.cor_jogador
        if len(self.partida.lances) < (1 if jogador_comecou else 2):
            self._dizer("Não há lance seu para desfazer.", "info")
            return False
        self.partida.desfazer()
        while self.partida.vez != self.cor_jogador:
            self.partida.desfazer()
        self._geracao += 1
        self.promocao = self.confirmacao = None
        self._limpar_selecao()
        self.ultimo = None
        self.versao += 1
        self.abertura = nome_da_abertura(self.tabuleiro)
        return True

    def pedir_dica(self) -> None:
        if self.assistente is None:
            self._dizer("A dica é do modo iniciante: ligue-o na tela inicial.", "info")
            return
        if self.bloqueado:
            return
        assistente, t = self.assistente, self.tabuleiro
        self.tarefas.enviar(
            lambda: assistente.dica(t, digitando=False),
            lambda linhas: self._dizer_linhas(linhas, "tutor"),
            self._falhou,
        )

    def explicar(self) -> None:
        if self.assistente is None:
            self._dizer("Explicar é do modo iniciante: ligue-o na tela inicial.", "info")
            return
        assistente, t, cor_ia = self.assistente, self.tabuleiro, not self.cor_jogador
        self.tarefas.enviar(
            lambda: assistente.explicar_lance_ia(t, cor_ia),
            lambda linhas: self._dizer_linhas(linhas, "tutor"),
            self._falhou,
        )

    def _dizer_linhas(self, linhas: list[str], tipo: str) -> None:
        texto = " ".join(linha.strip() for linha in linhas if linha.strip())
        self._dizer(texto, tipo)

    # ------------------------------------------------------------------ fim

    def encerrar(self) -> None:
        """O jogador para a partida (ela é salva e analisada mesmo assim)."""
        if not self.encerrada:
            self._geracao += 1
            self.pensando = self.verificando = False
            self.promocao = self.confirmacao = None
            self._terminar()

    def _terminar(self) -> None:
        self.encerrada = True
        if self.relogio is not None:
            self.relogio.parar()
        self._tocar(sons.FIM)
        self._limpar_selecao()
        self.fim = self.partida.fim()
        if not self.partida.lances:
            return
        if self.pasta_partidas is not None:
            self.caminho_pgn = self.partida.salvar_pgn(self.pasta_partidas)
        if self.ao_terminar is not None:
            self.analisando = True
            partida, ao_terminar = self.partida, self.ao_terminar

            def pronto(linhas: list[str]) -> None:
                self.analisando = False
                self.linhas_fim = linhas

            def falhou(erro: BaseException) -> None:
                self.analisando = False
                self.linhas_fim = [f"A partida não foi analisada: {erro}"]

            self.tarefas.enviar(lambda: ao_terminar(partida), pronto, falhou)

    def pedir_resumo(self) -> None:
        if self.resumir is None or self.preparando_resumo or self.analisando:
            return
        self.preparando_resumo = True
        resumir = self.resumir

        def pronto(linhas: list[str] | None) -> None:
            self.preparando_resumo = False
            self.resumo = linhas or ["Sem resumo: a partida não foi analisada."]

        def falhou(erro: BaseException) -> None:
            self.preparando_resumo = False
            self.resumo = [f"Sem resumo: {erro}"]

        self.tarefas.enviar(resumir, pronto, falhou)
