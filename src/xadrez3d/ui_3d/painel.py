"""Painel lateral, balão de mensagens e as caixas de promoção e de aviso.

Tudo aqui só lê o `Controlador` e chama os métodos dele; nenhuma regra de jogo.
"""

from __future__ import annotations

from collections.abc import Callable

import chess
from ursina import Button, Entity, Text, camera, color, destroy, time

from xadrez3d.aplicacao.controlador import Controlador
from xadrez3d.core.relogio import formatar
from xadrez3d.ui_3d.sons import Sons

FUNDO = color.rgba(0.08, 0.07, 0.07, 0.82)
COR_BOTAO = color.rgb(0.30, 0.22, 0.16)
COR_MENSAGEM = {
    "ia": color.rgb(0.60, 0.80, 1.00),
    "tutor": color.rgb(0.95, 0.95, 0.92),
    "aviso": color.rgb(1.00, 0.65, 0.30),
    "tatica": color.rgb(1.00, 0.88, 0.40),
    "info": color.rgb(0.75, 0.75, 0.75),
    "abertura": color.rgb(0.75, 0.75, 0.75),
    "erro": color.rgb(1.00, 0.45, 0.40),
}
NOME_PROMOCAO = {
    chess.QUEEN: "Dama",
    chess.ROOK: "Torre",
    chess.BISHOP: "Bispo",
    chess.KNIGHT: "Cavalo",
}


def fundo(**kwargs) -> Entity:
    kwargs.setdefault("parent", camera.ui)
    kwargs.setdefault("color", FUNDO)
    return Entity(model="quad", **kwargs)


def botao(texto: str, ao_clicar: Callable[[], None], **kwargs) -> Button:
    b = Button(
        texto,
        parent=kwargs.pop("parent", camera.ui),
        color=kwargs.pop("color", COR_BOTAO),
        scale=kwargs.pop("scale", (0.17, 0.045)),
        text_size=kwargs.pop("text_size", 0.8),
        **kwargs,
    )
    b.on_click = ao_clicar
    return b


def texto(conteudo: str = "", **kwargs) -> Text:
    """Texto alinhado pelo canto de cima à esquerda. Com `wordwrap`, use `trocar_texto` para
    mudar o conteúdo depois (o Ursina só quebra as linhas quando o `wordwrap` é definido)."""
    wordwrap = kwargs.pop("wordwrap", None)
    t = Text(conteudo, parent=kwargs.pop("parent", camera.ui), origin=(-0.5, 0.5), **kwargs)
    t.raw_text = conteudo  # o Ursina não guarda o texto vazio, e o wordwrap precisa dele
    if wordwrap:
        t.wordwrap = wordwrap
    return t


def trocar_texto(t: Text, conteudo: str) -> None:
    t.text = conteudo
    largura = getattr(t, "_wordwrap", None)
    if largura:
        t.wordwrap = largura


class Painel(Entity):
    """Lado direito: quem joga, situação, botões, histórico e os destinos (modo iniciante)."""

    def __init__(
        self, controlador: Controlador, *, virar: Callable[[], None], sons: Sons | None = None
    ) -> None:
        super().__init__(parent=camera.ui)
        self.c = controlador
        x0 = 0.43
        fundo(parent=self, position=(0.615, 0), scale=(0.39, 1.0))
        c = controlador
        cor = "brancas" if c.cor_jogador == chess.WHITE else "pretas"
        modo = " · modo iniciante" if c.assistente else ""
        texto(
            f"Você: {cor}{modo}\n{c.forca.descricao}",
            parent=self,
            position=(x0, 0.48),
            scale=0.85,
            wordwrap=34,
        )
        self.situacao = texto(parent=self, position=(x0, 0.4), scale=1.0, wordwrap=30)
        self.relogios = texto(parent=self, position=(x0, 0.36), scale=0.9)
        self._relogios = ""

        botoes = [
            ("Dica", c.pedir_dica),
            ("Explicar", c.explicar),
            ("Desfazer", c.desfazer),
            ("Virar", virar),
        ]
        self.botoes_da_partida: list[Button] = []
        """Somem quando a partida acaba (o Virar fica)."""
        for i, (nome, acao) in enumerate(botoes):
            linha, coluna = divmod(i, 2)
            b = botao(
                nome,
                acao,
                parent=self,
                position=(x0 + 0.09 + coluna * 0.185, 0.31 - linha * 0.055),
            )
            if nome != "Virar":
                self.botoes_da_partida.append(b)
        self.sons = sons
        self.botao_som: Button | None = None
        if sons is not None:
            self.botao_som = botao(
                # Na coluna do Virar: os dois ficam quando a partida acaba.
                self._texto_som(),
                self._alternar_som,
                parent=self,
                position=(x0 + 0.275, 0.20),
            )
        encerrar = botao(
            "Encerrar" if sons is not None else "Encerrar partida",
            c.encerrar,
            parent=self,
            position=(x0 + 0.09, 0.20) if sons is not None else (x0 + 0.182, 0.20),
            scale=(0.17, 0.045) if sons is not None else (0.355, 0.045),
            color=color.rgb(0.45, 0.18, 0.15),
        )
        self.botoes_da_partida.append(encerrar)
        texto("Lances", parent=self, position=(x0, 0.155), scale=0.9, color=color.light_gray)
        self.historico = texto(parent=self, position=(x0, 0.12), scale=0.85, line_height=1.1)
        self.selecao = texto(
            parent=self, position=(x0, -0.2), scale=0.72, wordwrap=40, color=color.light_gray
        )
        self._assinatura: tuple | None = None
        self._situacao = ""
        self._pontos = 0.0

    def _texto_som(self) -> str:
        return "Som: ligado" if self.sons and self.sons.ligado else "Som: mudo"

    def _alternar_som(self) -> None:
        if self.sons is not None and self.botao_som is not None:
            self.sons.alternar()
            self.botao_som.text = self._texto_som()

    def _texto_situacao(self) -> str:
        c = self.c
        if c.encerrada:
            return c.fim.descricao() if c.fim else "Partida encerrada."
        if c.pensando:
            pontos = "." * (1 + int(self._pontos * 3) % 3)
            return f"IA pensando{pontos}"
        if c.verificando:
            return "Conferindo o lance..."
        if c.promocao is not None:
            return "Escolha a peça da promoção"
        if c.confirmacao is not None:
            return "Confirme o lance"
        texto_vez = "Sua vez"
        if c.tabuleiro.is_check():
            texto_vez += " (xeque!)"
        return texto_vez

    def _texto_relogios(self) -> str:
        tempos = self.c.tempos()
        if tempos is None:
            return ""
        voce, ia = tempos
        return f"Você {formatar(voce)}    IA {formatar(ia)}"

    def update(self) -> None:
        self._pontos += time.dt
        c = self.c
        relogios = self._texto_relogios()
        if relogios != self._relogios:
            self._relogios = relogios
            trocar_texto(self.relogios, relogios)
        situacao = self._texto_situacao()
        if situacao != self._situacao:
            self._situacao = situacao
            trocar_texto(self.situacao, situacao)
            # O relógio fica logo abaixo da situação, que pode quebrar em duas linhas.
            altura = self.situacao.height * self.situacao.scale_y
            self.relogios.y = self.situacao.y - altura - 0.01
            for b in self.botoes_da_partida:
                b.enabled = not c.encerrada
        assinatura = (c.versao, tuple(c.texto_selecao))
        if assinatura == self._assinatura:
            return
        self._assinatura = assinatura
        linhas = c.historico
        mostradas = linhas[-12:]
        inicio = "...\n" if len(linhas) > 12 else ""
        self.historico.text = inicio + "\n".join(mostradas)
        trocar_texto(self.selecao, "\n".join(linha.strip() for linha in c.texto_selecao))


class Balao(Entity):
    """As últimas falas da IA, do tutor e os avisos, embaixo, à esquerda.

    Monta de baixo para cima: a mensagem mais nova fica embaixo, e as antigas só entram
    se couberem."""

    MAXIMO = 3
    BASE = -0.485
    TOPO = -0.2
    ESQUERDA = -0.775

    def __init__(self, controlador: Controlador) -> None:
        super().__init__(parent=camera.ui)
        self.c = controlador
        self.fundo = fundo(parent=self, enabled=False)
        self.textos: list[Text] = []
        self._vistas: tuple | None = None

    def update(self) -> None:
        mensagens = self.c.mensagens
        # A última fala pode ser trocada (o nome da abertura), sem mudar a quantidade.
        vistas = (len(mensagens), mensagens[-1] if mensagens else None)
        if vistas == self._vistas:
            return
        self._vistas = vistas
        for t in self.textos:
            destroy(t)
        self.textos = []
        y = self.BASE + 0.012
        for m in reversed(mensagens[-self.MAXIMO :]):
            prefixo = "IA: " if m.tipo == "ia" else ""
            t = texto(
                prefixo + m.texto,
                parent=self,
                scale=0.78,
                wordwrap=105,
                color=COR_MENSAGEM.get(m.tipo, color.white),
            )
            altura = t.height * t.scale_y
            if self.textos and y + altura > self.TOPO:
                destroy(t)
                break
            t.position = (self.ESQUERDA, y + altura)
            self.textos.append(t)
            y += altura + 0.012
        self.fundo.enabled = bool(self.textos)
        if self.textos:
            self.fundo.scale = (1.17, y - self.BASE)
            self.fundo.position = (self.ESQUERDA + 0.575, (self.BASE + y) / 2)


class Dialogos(Entity):
    """Escolha da peça na promoção e o "Jogar mesmo assim?" do modo iniciante."""

    def __init__(self, controlador: Controlador) -> None:
        super().__init__(parent=camera.ui)
        self.c = controlador

        self.promocao = Entity(parent=self, enabled=False)
        fundo(parent=self.promocao, scale=(0.5, 0.22), position=(-0.2, 0.05))
        texto(
            "Promoção: o peão vira qual peça?",
            parent=self.promocao,
            position=(-0.42, 0.14),
            scale=1,
        )
        for i, (tipo, nome) in enumerate(NOME_PROMOCAO.items()):
            botao(
                nome,
                lambda tipo=tipo: controlador.escolher_promocao(tipo),
                parent=self.promocao,
                position=(-0.375 + i * 0.117, 0.06),
                scale=(0.11, 0.05),
            )
        botao(
            "Cancelar",
            controlador.cancelar_promocao,
            parent=self.promocao,
            position=(-0.2, -0.01),
            scale=(0.16, 0.04),
        )

        self.aviso = Entity(parent=self, enabled=False)
        fundo(parent=self.aviso, scale=(0.8, 0.24), position=(-0.2, 0.05))
        self.texto_aviso = texto(
            parent=self.aviso,
            position=(-0.58, 0.15),
            scale=0.95,
            wordwrap=62,
            color=COR_MENSAGEM["aviso"],
        )
        botao(
            "Jogar mesmo assim",
            lambda: controlador.responder_aviso(True),
            parent=self.aviso,
            position=(-0.31, -0.02),
            scale=(0.21, 0.05),
            color=color.rgb(0.45, 0.18, 0.15),
        )
        botao(
            "Escolher outro lance",
            lambda: controlador.responder_aviso(False),
            parent=self.aviso,
            position=(-0.08, -0.02),
            scale=(0.21, 0.05),
            color=color.rgb(0.18, 0.38, 0.22),
        )

    def update(self) -> None:
        c = self.c
        self.promocao.enabled = c.promocao is not None
        mostrar_aviso = c.confirmacao is not None
        if mostrar_aviso and not self.aviso.enabled:
            trocar_texto(self.texto_aviso, c.confirmacao[1])
        self.aviso.enabled = mostrar_aviso
