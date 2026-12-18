"""O jogo em 3D: `xadrez-3d`. Liga a tela inicial, a partida e a tela de fim.

A sessão (memória, análise, tutor) e o modo iniciante vêm de `aplicacao/`, os mesmos do
terminal. O que é lento roda na thread de `Tarefas`.
"""

from __future__ import annotations

import argparse
import time as time_module
import webbrowser
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import chess
from ursina import Entity, Ursina, application, camera, color, destroy, invoke, scene, window

from xadrez3d.aplicacao import perfis
from xadrez3d.aplicacao.assistente import Assistente, avaliador_do_iniciante
from xadrez3d.aplicacao.controlador import Controlador, Mensagem
from xadrez3d.aplicacao.modelos import embeddings_da_config
from xadrez3d.aplicacao.sessao import Sessao, tutor_da_config
from xadrez3d.aplicacao.tarefas import Tarefas
from xadrez3d.config import Config, carregar_config
from xadrez3d.core.relogio import ControleDeTempo, Relogio
from xadrez3d.engine.niveis import NIVEIS
from xadrez3d.memory.banco import Memoria
from xadrez3d.tutor import glossario
from xadrez3d.ui_3d.cena import Cena
from xadrez3d.ui_3d.painel import Balao, Dialogos, Painel
from xadrez3d.ui_3d.sons import Sons
from xadrez3d.ui_3d.telas import Escolhas, TelaFim, TelaInicial

AbrirPerfil = Callable[[perfis.Perfil], Sessao]


class Jogo:
    """Troca de telas e o que vive durante uma partida (avaliador, controlador, cena)."""

    def __init__(
        self,
        sessao: Sessao,
        tarefas: Tarefas,
        *,
        fen: str | None = None,
        config_base: Config | None = None,
        perfil: perfis.Perfil | None = None,
        abrir_perfil: AbrirPerfil | None = None,
        sons: Sons | None = None,
    ) -> None:
        """`config_base`: a configuração sem perfil (onde ficam as pastas dos perfis).
        `abrir_perfil`: cria a sessão (banco) de outro perfil, quando a pessoa troca.
        `sons`: os sons do jogo (None = sem som)."""
        self.sessao = sessao
        self.tarefas = tarefas
        self.fen = fen
        self.config = sessao.config
        self.config_base = config_base or sessao.config
        self.perfil = perfil or perfis.perfil(self.config_base, perfis.PRINCIPAL)
        self.abrir_perfil = abrir_perfil
        self.sons = sons
        self.sessoes_antigas: list[Sessao] = []
        """Sessões de perfis trocados: a análise delas pode estar rodando ao sair."""
        self.entidades: list = []
        self.avaliador = None
        """O Stockfish do modo iniciante: aberto na primeira partida que precisa dele e
        mantido entre as partidas (abrir custa uns 0,3 s); fecha só ao sair do jogo."""
        self.aviso_avaliador: str | None = None
        self.controlador: Controlador | None = None
        self.tela_fim: TelaFim | None = None

    # ------------------------------------------------------------------ telas

    def _limpar(self) -> None:
        for e in self.entidades:
            destroy(e)
        self.entidades = []
        if self.tela_fim is not None:
            destroy(self.tela_fim)
            self.tela_fim = None

    def tela_inicial(self, escolhas: Escolhas | None = None) -> None:
        self._limpar()
        self.controlador = None
        escolhas = escolhas or Escolhas(
            iniciante=self.config.iniciante.ligado, perfil=self.perfil.chave
        )
        self.inicial = TelaInicial(escolhas, self.comecar, self.config_base)
        self.entidades.append(self.inicial)

    def trocar_perfil(self, chave: str) -> None:
        """Passa a usar o banco do perfil `chave`. O banco antigo fecha na thread de
        trabalho, depois do que ainda estiver na fila (uma análise, por exemplo)."""
        if chave == self.perfil.chave or self.abrir_perfil is None:
            return
        novo = perfis.criar_perfil(self.config_base, chave)
        antiga = self.sessao
        self.sessao = self.abrir_perfil(novo)
        self.config = self.sessao.config
        self.perfil = novo
        self.sessoes_antigas.append(antiga)
        self.tarefas.enviar(antiga.memoria.fechar, lambda _: None)

    def comecar(self, escolhas: Escolhas) -> None:
        self._limpar()
        self.trocar_perfil(escolhas.perfil)
        sessao, config = self.sessao, self.config
        fen, self.fen = self.fen, None  # o --exemplo vale só para a primeira partida
        forca = sessao.forca(escolhas.nivel)
        cor = escolhas.cor
        assistente = None
        aviso = None
        if escolhas.iniciante:
            if self.avaliador is None:
                self.avaliador, self.aviso_avaliador = avaliador_do_iniciante(config)
            aviso = self.aviso_avaliador
            assistente = Assistente(self.avaliador, sessao.tutor, config.iniciante, sessao.memoria)

        def ao_terminar(partida):
            linhas = sessao.ao_terminar(partida, forca, not cor)
            if assistente is not None:
                assistente.ligar_dicas(sessao.ultima_partida_id)
            return linhas

        c = Controlador(
            forca=forca,
            cor_jogador=cor,
            tarefas=self.tarefas,
            memoria=sessao.memoria_para_motor,
            assistente=assistente,
            personalidade=sessao.personalidade(),
            ao_terminar=ao_terminar,
            resumir=lambda: (
                sessao.linhas_resumo(sessao.ultima_partida_id) if sessao.ultima_partida_id else None
            ),
            pasta_partidas=config.pasta_partidas,
            fen=fen,
            nome_jogador=self.perfil.nome_no_pgn,
            relogio=Relogio(ControleDeTempo.ler(escolhas.relogio)) if escolhas.relogio else None,
            tocar=self.sons.tocar if self.sons else None,
        )
        self.controlador = c
        if aviso:
            c.mensagens.append(Mensagem(aviso, "aviso"))
        cena = Cena(c, bloquear_clique=lambda: self.tela_fim is not None)
        self.cena = cena
        self.balao = Balao(c)
        self.painel = Painel(c, virar=cena.virar, sons=self.sons)
        self.entidades += [cena, self.painel, self.balao, Dialogos(c)]
        self.entidades.append(Vigia(self))
        c.iniciar()

    def mostrar_fim(self) -> None:
        if self.tela_fim is None and self.controlador is not None:
            escolhas = Escolhas(
                cor=self.controlador.cor_jogador,
                nivel=self.controlador.forca.nivel
                if self.controlador.forca.modo == "fixo"
                else None,
                iniciante=self.controlador.assistente is not None,
                perfil=self.perfil.chave,
                relogio=self.controlador.relogio.controle.descricao
                if self.controlador.relogio
                else None,
            )
            self.balao.enabled = False  # a tela de fim ocupa o lugar dele
            self.tela_fim = TelaFim(
                self.controlador,
                nova_partida=lambda: self.tela_inicial(escolhas),
                sair=sair_do_jogo,
                abrir_navegador=webbrowser.open,
            )

    def fechar(self) -> None:
        """Ao sair: cancela o que não começou e fecha o Stockfish do modo iniciante, o da
        análise em andamento e os bancos."""
        self.tarefas.fechar()
        for sessao in [*self.sessoes_antigas, self.sessao]:
            sessao.interromper()
            try:
                sessao.memoria.fechar()
            except Exception:  # a thread de trabalho pode estar no meio de uma consulta
                pass
        fechar = getattr(self.avaliador, "fechar", None)
        if fechar is not None:
            try:
                fechar()
            except Exception:  # pode estar no meio de uma análise; o processo morre junto
                pass
        self.avaliador = None


def sair_do_jogo() -> None:
    """Sai pelo caminho do Panda3D (`userExit`), que chama o `exitFunc` antes do `sys.exit`."""
    application.base.userExit()


class Vigia(Entity):
    """Abre a tela de fim um pouco depois de a partida acabar (para ver o último lance)."""

    def __init__(self, jogo: Jogo) -> None:
        super().__init__()
        self.jogo = jogo
        self.agendado = False

    def update(self) -> None:
        c = self.jogo.controlador
        if c is not None and c.encerrada and not self.agendado:
            self.agendado = True
            invoke(self.jogo.mostrar_fim, delay=1.2)


# ---------------------------------------------------------------------- linha de comando


def _ler_nivel(texto: str) -> int | None:
    texto = texto.strip().lower()
    if texto in ("a", "aprende"):
        return None
    if texto.isdigit() and int(texto) in NIVEIS:
        return int(texto)
    raise argparse.ArgumentTypeError("o nível é de 1 a 5, ou A")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Xadrez 3D contra a IA.")
    parser.add_argument(
        "--nivel",
        type=_ler_nivel,
        default=False,
        help="1 a 5, ou A; com --cor (ou --exemplo), pula a tela inicial",
    )
    parser.add_argument("--cor", choices=["brancas", "pretas"])
    parser.add_argument("--relogio", metavar="MIN+SEG", help="partida com relógio (ex.: 10+5)")
    parser.add_argument("--iniciante", action="store_true", help="liga o modo iniciante")
    parser.add_argument(
        "--exemplo", metavar="TERMO", help="começa na posição de exemplo do glossário"
    )
    parser.add_argument("--modelo", metavar="NOME", help="modelo do Ollama só nesta execução")
    parser.add_argument(
        "--perfil", metavar="NOME", help="começa com o perfil NOME (criado se não existir)"
    )
    parser.add_argument(
        "--dados",
        metavar="PASTA",
        help="pasta do banco e dos PGNs só nesta execução (para testar sem mexer nos seus dados)",
    )
    parser.add_argument("--janela", default="1280x800", help="tamanho da janela (ex.: 1600x1000)")
    parser.add_argument(
        "--captura",
        metavar="ARQUIVO.png",
        help="salva uma imagem da tela depois de abrir e fecha (para conferir sem olhar)",
    )
    parser.add_argument(
        "--cliques",
        default="",
        metavar="e2,e4,...",
        help="com --captura: casas clicadas antes da imagem; aceita também dica, explicar, "
        "desfazer, encerrar, resumo, sim, nao, virar, som, nova, jogar e perfil=NOME "
        "(na tela inicial)",
    )
    args = parser.parse_args(argv)

    verbete = None
    if args.exemplo:
        verbete = glossario.buscar(args.exemplo)
        if verbete is None:
            parser.error(f"--exemplo: termos são {glossario.lista_de_termos()}")

    if args.relogio:
        try:
            ControleDeTempo.ler(args.relogio)
        except ValueError as e:
            parser.error(f"--relogio: {e}")
    config_base = carregar_config()
    if args.dados:
        config_base = replace(config_base, pasta_dados=Path(args.dados).resolve())
    try:
        perfil = perfis.criar_perfil(config_base, args.perfil or perfis.PRINCIPAL)
    except ValueError as e:
        parser.error(f"--perfil: {e}")
    config = perfis.config_do_perfil(config_base, perfil)
    tutor = tutor_da_config(config, args.modelo)
    sessao = Sessao(
        config, Memoria(config.caminho_banco), tutor=tutor, embeddings=embeddings_da_config(config)
    )
    sessao.aquecer_tutor()
    tarefas = Tarefas()

    def abrir_perfil(p: perfis.Perfil) -> Sessao:
        c = perfis.config_do_perfil(config_base, p)
        return Sessao(c, Memoria(c.caminho_banco), tutor=tutor, embeddings=embeddings_da_config(c))

    largura, altura = (int(v) for v in args.janela.lower().split("x"))
    app = Ursina(
        title="Xadrez 3D",
        size=(largura, altura),
        borderless=False,
        development_mode=False,
        editor_ui_enabled=False,
    )
    window.color = color.rgb(0.13, 0.14, 0.17)
    window.fps_counter.enabled = False
    window.exit_button.enabled = False
    camera.fov = 45

    jogo = Jogo(
        sessao,
        tarefas,
        fen=verbete.fen if verbete else None,
        config_base=config_base,
        perfil=perfil,
        abrir_perfil=abrir_perfil,
        sons=Sons(config_base.sons),
    )

    # Fecha os Stockfish e os bancos antes de sair. Tem de ser antes do `sys.exit`: o
    # python-chess segura a saída do Python enquanto um motor estiver aberto.
    app.exitFunc = jogo.fechar  # chamado no userExit: botão Sair, captura e o X da janela

    escolhas = Escolhas(
        iniciante=args.iniciante or config.iniciante.ligado or verbete is not None,
        perfil=perfil.chave,
        relogio=args.relogio,
    )
    if verbete is not None:
        escolhas.cor = chess.Board(verbete.fen).turn
    if args.cor:
        escolhas.cor = chess.WHITE if args.cor == "brancas" else chess.BLACK
    nivel_dado = args.nivel is not False
    if nivel_dado:
        escolhas.nivel = args.nivel
    if nivel_dado and (args.cor or verbete):
        jogo.comecar(escolhas)
    else:
        jogo.tela_inicial(escolhas)

    if args.captura:
        _agendar_captura(jogo, Path(args.captura), [c for c in args.cliques.split(",") if c])

    app.run()


def _clicar_com_o_raio(jogo: Jogo, casa: chess.Square) -> None:
    """Clica na casa pelo mesmo caminho do mouse: projeta a casa na tela, lança o raio e
    repassa o que ele acertar (peça ou casa). Avisa se o raio acertou outra casa."""
    cena = jogo.cena
    ponto = cena.ponto_na_tela(casa)
    alvo = cena.entidade_na_tela(*ponto) if ponto else None
    acertou = cena.clicar_em(alvo)
    if acertou != casa:
        nome = chess.square_name(acertou) if acertou is not None else "nada"
        print(f"[clique] {chess.square_name(casa)}: o raio acertou {nome}")


def _agendar_captura(jogo: Jogo, arquivo: Path, cliques: list[str]) -> None:
    """Clica nas casas pedidas (esperando a IA entre elas), salva a imagem e fecha."""
    from panda3d.core import Filename

    def proximo(restantes: list[str]) -> None:
        if restantes and restantes[0].startswith("perfil=") and jogo.controlador is None:
            jogo.inicial.perfis.criar(restantes[0].removeprefix("perfil="))  # campo + Criar
            invoke(proximo, restantes[1:], delay=0.5)
            return
        if restantes and restantes[0] == "jogar" and jogo.controlador is None:
            jogo.inicial.jogar()  # o botão Jogar da tela inicial
            invoke(proximo, restantes[1:], delay=1.0)
            return
        c = jogo.controlador
        if c is not None and (c.pensando or c.verificando):
            invoke(proximo, restantes, delay=0.2)
            return
        if c is not None and (
            c.encerrada and (jogo.tela_fim is None or c.analisando) or c.preparando_resumo
        ):
            invoke(proximo, restantes, delay=0.3)  # espera a tela de fim e a análise
            return
        if restantes and c is not None:
            acao = restantes[0]
            botoes = {
                "dica": c.pedir_dica,
                "explicar": c.explicar,
                "desfazer": c.desfazer,
                "encerrar": c.encerrar,
                "resumo": c.pedir_resumo,
                "sim": lambda: c.responder_aviso(True),
                "nao": lambda: c.responder_aviso(False),
                "virar": lambda: jogo.cena.virar(),
                "som": lambda: jogo.painel._alternar_som(),  # o botão Som do painel
                "nova": lambda: jogo.tela_fim.nova_partida(),  # o botão da tela de fim
            }
            if acao in botoes:
                botoes[acao]()
            else:
                _clicar_com_o_raio(jogo, chess.parse_square(acao))
            invoke(proximo, restantes[1:], delay=0.5)
            return
        invoke(salvar, delay=1.0)

    def salvar() -> None:
        arquivo.parent.mkdir(parents=True, exist_ok=True)
        application.base.graphicsEngine.renderFrame()
        application.base.win.saveScreenshot(Filename.fromOsSpecific(str(arquivo)))
        print(f"Imagem salva em {arquivo}")
        for e in scene.entities:
            if isinstance(e, Medidor):
                print(f"[medidor] maior quadro: {e.maior:.2f} s")
        sair_do_jogo()

    invoke(proximo, cliques, delay=1.0)
    Medidor(jogo)


class Medidor(Entity):
    """Com --captura: anota os quadros lentos, para provar que a tela não congela."""

    LENTO_S = 0.25

    def __init__(self, jogo: Jogo) -> None:
        super().__init__()
        self.jogo = jogo
        self.inicio = time_module.perf_counter()
        self.anterior = self.inicio
        self.maior = 0.0

    def update(self) -> None:
        agora = time_module.perf_counter()
        quadro, self.anterior = agora - self.anterior, agora
        if agora - self.inicio < 3:  # a abertura da janela não conta
            return
        self.maior = max(self.maior, quadro)
        if quadro > self.LENTO_S:
            c = self.jogo.controlador
            estado = (
                f"pensando={c.pensando} verificando={c.verificando} "
                f"analisando={c.analisando} resumo={c.preparando_resumo} "
                f"tarefas={c.tarefas.pendentes}"
                if c
                else "sem partida"
            )
            print(f"[quadro lento] {quadro:.2f} s em t={agora - self.inicio:.1f} s ({estado})")

    def on_destroy(self) -> None:
        print(f"[medidor] maior quadro: {self.maior:.2f} s")


if __name__ == "__main__":
    main()
