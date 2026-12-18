"""Tela inicial (perfil, cor, nível, modo iniciante) e tela de fim de partida (análise e
resumo)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import chess
from ursina import Button, Entity, InputField, camera, color, destroy

from xadrez3d.aplicacao.controlador import Controlador
from xadrez3d.aplicacao.exportar import url_lichess
from xadrez3d.aplicacao.perfis import PRINCIPAL, TAMANHO_MAXIMO, criar_perfil, listar_perfis
from xadrez3d.config import Config
from xadrez3d.engine.niveis import NIVEIS, NOMES_NIVEIS
from xadrez3d.ui_3d.painel import COR_BOTAO, botao, fundo, texto, trocar_texto

COR_ESCOLHIDA = color.rgb(0.75, 0.55, 0.20)


@dataclass
class Escolhas:
    cor: chess.Color = chess.WHITE
    nivel: int | None = 1
    """None = IA que aprende."""
    iniciante: bool = False
    perfil: str = PRINCIPAL
    """Chave do perfil (pasta de dados) de quem joga."""
    relogio: str | None = None
    """Controle de tempo ("10+5"), ou None para jogar sem relógio."""


RELOGIOS = [("Sem", None), ("5+3", "5+3"), ("10+5", "10+5"), ("15+10", "15+10")]


class Opcoes(Entity):
    """Uma fila de botões em que só um fica escolhido."""

    def __init__(
        self,
        rotulo: str,
        opcoes: list[tuple[str, object]],
        valor,
        ao_mudar,
        *,
        y: float,
        largura_total: float = 0.98,
        x: float = -0.5,
    ):
        super().__init__(parent=camera.ui)
        texto(rotulo, parent=self, position=(x, y + 0.035), scale=1.1)
        self.botoes: list[tuple[Button, object]] = []
        self.ao_mudar = ao_mudar
        largura = min(0.16, largura_total / len(opcoes) - 0.01)
        for i, (nome, v) in enumerate(opcoes):
            b = botao(
                nome,
                lambda v=v: self.escolher(v),
                parent=self,
                position=(x + largura / 2 + i * (largura + 0.01), y - 0.02),
                scale=(largura, 0.05),
            )
            self.botoes.append((b, v))
        self.escolher(valor)

    def escolher(self, valor) -> None:
        for b, v in self.botoes:
            b.color = COR_ESCOLHIDA if v == valor else COR_BOTAO
            b.highlight_color = b.color.tint(0.2)
        self.ao_mudar(valor)


class LinhaPerfis(Entity):
    """Escolha do perfil, com um campo para criar um novo."""

    MAXIMO = 4
    """Quantos perfis cabem na linha (o principal e o escolhido sempre aparecem)."""

    def __init__(self, config: Config, escolhas: Escolhas, *, y: float) -> None:
        super().__init__(parent=camera.ui)
        self.config = config
        self.escolhas = escolhas
        self.linha_y = y  # (não é self.y: no Ursina, y é a posição da entidade)
        self.opcoes: Opcoes | None = None
        self.campo = InputField(
            parent=self,
            position=(0.26, y - 0.02),
            scale=(0.2, 0.05),
            character_limit=TAMANHO_MAXIMO,
        )
        self.campo.submit_on = ["enter"]
        self.campo.on_submit = self.criar
        botao("Criar", self.criar, parent=self, position=(0.42, y - 0.02), scale=(0.1, 0.05))
        texto(
            "Novo perfil:",
            parent=self,
            position=(0.16, y + 0.035),
            scale=0.85,
            color=color.light_gray,
        )
        self.erro = texto(
            parent=self,
            position=(0.16, y - 0.055),
            scale=0.75,
            wordwrap=34,
            color=color.rgb(0.95, 0.5, 0.45),
        )
        self._montar()

    def _montar(self) -> None:
        if self.opcoes is not None:
            destroy(self.opcoes)
        todos = listar_perfis(self.config)
        escolhido = [p for p in todos if p.chave == self.escolhas.perfil]
        if not escolhido:
            self.escolhas.perfil = PRINCIPAL
        mostrados = [todos[0], *(p for p in escolhido if not p.principal)]
        for p in todos[1:]:
            if len(mostrados) >= self.MAXIMO:
                break
            if p not in mostrados:
                mostrados.append(p)
        self.opcoes = Opcoes(
            "Perfil",
            [(p.nome[:12], p.chave) for p in mostrados],
            self.escolhas.perfil,
            lambda v: setattr(self.escolhas, "perfil", v),
            y=self.linha_y,
            largura_total=0.64,
        )
        self.opcoes.parent = self

    def criar(self, nome: str | None = None) -> None:
        """Cria o perfil com o nome digitado (ou `nome`) e já o escolhe."""
        nome = self.campo.text if nome is None else nome
        try:
            p = criar_perfil(self.config, nome)
        except ValueError as e:
            trocar_texto(self.erro, str(e).capitalize() + ".")
            return
        trocar_texto(self.erro, "")
        self.campo.text = ""
        self.escolhas.perfil = p.chave
        self._montar()


class TelaInicial(Entity):
    def __init__(
        self, escolhas: Escolhas, ao_jogar: Callable[[Escolhas], None], config: Config
    ) -> None:
        super().__init__(parent=camera.ui)
        self.escolhas = escolhas
        self.jogar = lambda: ao_jogar(self.escolhas)
        """O que o botão Jogar faz."""
        fundo(parent=self, scale=(1.2, 0.86), color=color.rgba(0.08, 0.07, 0.07, 0.9))
        texto("Xadrez 3D", parent=self, position=(-0.5, 0.39), scale=2.4)
        texto(
            "Uma IA que começa fraca, guarda os próprios erros e melhora de verdade.",
            parent=self,
            position=(-0.5, 0.31),
            scale=0.95,
            color=color.light_gray,
        )
        self.perfis = LinhaPerfis(config, escolhas, y=0.2)
        self.perfis.parent = self
        Opcoes(
            "Sua cor",
            [("Brancas", chess.WHITE), ("Pretas", chess.BLACK)],
            escolhas.cor,
            lambda v: setattr(escolhas, "cor", v),
            y=0.08,
        ).parent = self
        Opcoes(
            "Relógio (minutos + segundos por lance)",
            RELOGIOS,
            escolhas.relogio,
            lambda v: setattr(escolhas, "relogio", v),
            y=0.08,
            x=0.0,
            largura_total=0.48,
        ).parent = self
        niveis = [(f"{n} {NOMES_NIVEIS[n]}", n) for n in sorted(NIVEIS)]
        Opcoes(
            "Nível da IA",
            [*niveis, ("IA que aprende", None)],
            escolhas.nivel,
            lambda v: setattr(escolhas, "nivel", v),
            y=-0.04,
        ).parent = self
        Opcoes(
            "Modo iniciante (destinos, avisos, dicas, táticas)",
            [("Ligado", True), ("Desligado", False)],
            escolhas.iniciante,
            lambda v: setattr(escolhas, "iniciante", v),
            y=-0.16,
        ).parent = self
        texto(
            "Mouse: clique na peça e depois no destino. Botão direito gira a câmera; "
            "a roda dá zoom.",
            parent=self,
            position=(-0.5, -0.25),
            scale=0.85,
            wordwrap=95,
            color=color.light_gray,
        )
        botao(
            "Jogar",
            self.jogar,
            parent=self,
            position=(0, -0.345),
            scale=(0.3, 0.07),
            color=color.rgb(0.18, 0.42, 0.24),
            text_size=1.2,
        )


class TelaFim(Entity):
    """Resultado, a análise do Stockfish e o resumo explicado (se pedido)."""

    def __init__(
        self,
        controlador: Controlador,
        *,
        nova_partida: Callable[[], None],
        sair: Callable[[], None],
        abrir_navegador: Callable[[str], object] | None = None,
    ) -> None:
        """`abrir_navegador`: abre a análise no Lichess (sem ele, o botão não aparece)."""
        super().__init__(parent=camera.ui)
        self.c = controlador
        self.nova_partida = nova_partida
        fundo(
            parent=self,
            scale=(1.2, 0.9),
            position=(-0.2, 0),
            color=color.rgba(0.08, 0.07, 0.07, 0.93),
        )
        c = controlador
        titulo = c.fim.descricao() if c.fim else "Partida encerrada."
        texto(titulo, parent=self, position=(-0.76, 0.42), scale=1.6, wordwrap=60)
        self.analise = texto(parent=self, position=(-0.76, 0.33), scale=0.85, wordwrap=110)
        self.resumo = texto(parent=self, position=(-0.76, 0.05), scale=0.8, wordwrap=115)
        self.botao_resumo = botao(
            "Ver resumo explicado",
            c.pedir_resumo,
            parent=self,
            position=(-0.55, -0.39),
            scale=(0.3, 0.055),
        )
        botao(
            "Nova partida",
            nova_partida,
            parent=self,
            position=(-0.2, -0.39),
            scale=(0.25, 0.055),
            color=color.rgb(0.18, 0.42, 0.24),
        )
        botao("Sair", sair, parent=self, position=(0.04, -0.39), scale=(0.15, 0.055))
        self.abrir_navegador = abrir_navegador
        self.botao_lichess = botao(
            "Abrir no Lichess",
            self.abrir_lichess,
            parent=self,
            position=(0.25, -0.39),
            scale=(0.24, 0.055),
        )
        self.botao_lichess.enabled = abrir_navegador is not None and bool(c.partida.lances)
        self._assinatura: tuple | None = None

    def abrir_lichess(self) -> None:
        """Abre a análise da partida no Lichess (vão só os lances)."""
        if self.abrir_navegador is None:
            return
        url, completa = url_lichess(self.c.partida.pgn(), self.c.cor_jogador)
        self.abrir_navegador(url)
        self.botao_lichess.text = "Aberto no navegador" if completa else "Aberto (só o começo)"

    def update(self) -> None:
        c = self.c
        assinatura = (c.analisando, tuple(c.linhas_fim), c.preparando_resumo, c.resumo)
        if assinatura == self._assinatura:
            return
        self._assinatura = assinatura
        if c.analisando:
            trocar_texto(self.analise, "Analisando a partida com o Stockfish...")
        elif c.linhas_fim:
            trocar_texto(self.analise, "\n".join(c.linhas_fim[:8]))
        else:
            vazia = not c.partida.lances
            trocar_texto(
                self.analise,
                "Partida sem lances: nada para analisar."
                if vazia
                else "A IA não chegou a jogar: não há lances dela para analisar.",
            )
        self.botao_resumo.enabled = (
            c.resumir is not None and bool(c.linhas_fim) and not c.analisando and c.resumo is None
        )
        if c.preparando_resumo:
            trocar_texto(self.resumo, "Preparando o resumo...")
        elif c.resumo is not None:
            trocar_texto(self.resumo, "\n".join(c.resumo[:14]))
