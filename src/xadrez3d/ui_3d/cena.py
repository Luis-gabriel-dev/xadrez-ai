"""O tabuleiro 3D: casas, peças, destaques e câmera. Só reflete o `Controlador`.

As peças nunca são a fonte da verdade: depois de cada lance, a cena anima o que andou e
depois confere peça por peça contra o tabuleiro do `core/` (`_conferir`), recriando o
que estiver diferente (promoção, desfazer).
"""

from __future__ import annotations

import chess
from ursina import (
    AmbientLight,
    DirectionalLight,
    Entity,
    Vec3,
    camera,
    color,
    curve,
    destroy,
    invoke,
    mouse,
    scene,
)
from ursina.shaders import lit_with_shadows_shader

from xadrez3d.aplicacao.controlador import Controlador
from xadrez3d.aplicacao.movimentos import movimentos_do_lance
from xadrez3d.ui_3d.coordenadas import casa_para_pos, pos_para_casa
from xadrez3d.ui_3d.orbita import Orbita
from xadrez3d.ui_3d.pecas import criar_peca, malha_cilindro

DURACAO = 0.3
DESLOCAMENTO_DA_IMAGEM = 0.12
"""Fração da largura da imagem: o centro do tabuleiro fica à esquerda do painel."""

CASA_CLARA = color.rgb(0.74, 0.62, 0.45)
CASA_ESCURA = color.rgb(0.42, 0.27, 0.17)
MOLDURA = color.rgb(0.25, 0.16, 0.10)
COR_SELECAO = color.rgb(0.95, 0.80, 0.25)
COR_ULTIMO = color.rgb(0.75, 0.80, 0.45)
COR_XEQUE = color.rgb(0.90, 0.25, 0.20)
COR_DESTINO = {
    "normal": color.rgba(0.20, 0.70, 0.30, 0.85),
    "captura": color.rgba(0.90, 0.25, 0.20, 0.85),
    "roque": color.rgba(0.25, 0.50, 0.95, 0.85),
    "promocao": color.rgba(0.65, 0.35, 0.90, 0.85),
}


_LUZES: list[Entity] = []


def preparar_luzes() -> None:
    """Cria as luzes uma vez só, para o jogo todo.

    Uma luz destruída junto com a cena continuava na cena do Panda3D: a partida seguinte
    ficava com luz em dobro e com as sombras congeladas da partida anterior."""
    if _LUZES:
        return
    sol = DirectionalLight(shadows=True, color=color.rgb(0.62, 0.6, 0.56))
    sol.look_at(Vec3(1, -2, 1.5))
    _LUZES.extend([sol, AmbientLight(color=color.rgba(0.34, 0.34, 0.38, 1))])


def _cor_da_casa(casa: chess.Square):
    escura = (chess.square_file(casa) + chess.square_rank(casa)) % 2 == 0
    return CASA_ESCURA if escura else CASA_CLARA


def _misturar(a, b, t: float):
    return color.rgba(*(a[i] * (1 - t) + b[i] * t for i in range(3)), 1)


class Cena(Entity):
    """Tabuleiro, peças e câmera. Lê o controlador a cada quadro e repassa os cliques."""

    def __init__(self, controlador: Controlador, *, bloquear_clique=lambda: False) -> None:
        super().__init__()
        self.controlador = controlador
        self.bloquear_clique = bloquear_clique
        """A interface (painel, diálogos) diz quando o clique não é no tabuleiro."""
        self.orbita = Orbita.para_cor(controlador.cor_jogador)

        self.casas: dict[chess.Square, Entity] = {}
        for casa in chess.SQUARES:
            x, _, z = casa_para_pos(casa)
            e = Entity(
                parent=self,
                model="cube",
                position=(x, -0.05, z),
                scale=(1, 0.1, 1),
                color=_cor_da_casa(casa),
                collider="box",
                shader=lit_with_shadows_shader,
            )
            e.casa = casa
            self.casas[casa] = e
        Entity(
            parent=self,
            model="cube",
            position=(3.5, -0.16, 3.5),
            scale=(9.0, 0.2, 9.0),
            color=MOLDURA,
            shader=lit_with_shadows_shader,
        )
        self._rotulos()

        self.marcadores: list[Entity] = []
        self.pecas: dict[chess.Square, Entity] = {}
        self._versao_vista = -1
        self._assinatura_destaques: tuple | None = None

        preparar_luzes()
        # O painel ocupa a direita da janela: a imagem do tabuleiro anda para a esquerda.
        largura, _ = camera.lens.get_film_size()
        camera.lens.set_film_offset(DESLOCAMENTO_DA_IMAGEM * largura, 0)
        self._aplicar_camera()
        self._conferir()

    # ------------------------------------------------------------------ montagem

    def _rotulos(self) -> None:
        from ursina import Text

        for i in range(8):
            letra, numero = "abcdefgh"[i], str(i + 1)
            for z, rot in ((-0.75, 0), (7.75, 180)):
                Text(
                    letra,
                    parent=self,
                    position=(i, 0.0, z),
                    rotation=(90, rot, 0),
                    scale=8,
                    origin=(0, 0),
                    color=color.rgb(0.9, 0.85, 0.75),
                )
            for x, rot in ((-0.75, 0), (7.75, 180)):
                Text(
                    numero,
                    parent=self,
                    position=(x, 0.0, i),
                    rotation=(90, rot, 0),
                    scale=8,
                    origin=(0, 0),
                    color=color.rgb(0.9, 0.85, 0.75),
                )

    # ------------------------------------------------------------------ câmera

    def _aplicar_camera(self) -> None:
        camera.position = self.orbita.posicao()
        camera.rotation = self.orbita.rotacao()

    def virar(self) -> None:
        self.orbita.virar()
        self._aplicar_camera()

    # ------------------------------------------------------------------ peças

    def _nova_peca(self, peca: chess.Piece, casa: chess.Square) -> Entity:
        return criar_peca(peca, parent=self, position=casa_para_pos(casa))

    def _conferir(self) -> None:
        """Deixa as entidades iguais ao tabuleiro de verdade, sem animação."""
        mapa = self.controlador.tabuleiro.piece_map()
        for casa in list(self.pecas):
            e = self.pecas[casa]
            if mapa.get(casa) != e.peca:
                destroy(e)
                del self.pecas[casa]
        for casa, peca in mapa.items():
            if casa not in self.pecas:
                self.pecas[casa] = self._nova_peca(peca, casa)
            else:
                self.pecas[casa].position = casa_para_pos(casa)

    def _animar(self, antes: chess.Board, lance: chess.Move) -> None:
        andam, capturada = movimentos_do_lance(antes, lance)
        if capturada is not None and capturada in self.pecas:
            vitima = self.pecas.pop(capturada)
            vitima.animate_scale(0.01, duration=DURACAO, curve=curve.in_back)
            vitima.animate_y(-0.6, duration=DURACAO)
            destroy(vitima, delay=DURACAO + 0.05)
        movidas = []
        for de, para in andam:
            e = self.pecas.pop(de, None)
            if e is not None:
                movidas.append((e, para))
        for e, para in movidas:
            self.pecas[para] = e
            x, _, z = casa_para_pos(para)
            alto = 0.5 if e.peca.piece_type == chess.KNIGHT else 0.15  # o cavalo pula
            e.animate_position(Vec3(x, alto, z), duration=DURACAO * 0.7, curve=curve.out_sine)
            invoke(
                e.animate_position,
                Vec3(x, 0, z),
                duration=DURACAO * 0.3,
                delay=DURACAO * 0.7,
            )
        # Promoção e qualquer diferença: confere depois que a animação acabar.
        invoke(self._conferir_se_igual, self.controlador.versao, delay=DURACAO + 0.02)

    def _conferir_se_igual(self, versao: int) -> None:
        if versao == self.controlador.versao:
            self._conferir()

    # ------------------------------------------------------------------ destaques

    def _destacar(self) -> None:
        c = self.controlador
        t = c.tabuleiro
        ultimo = t.move_stack[-1] if t.move_stack else None
        rei_em_xeque = t.king(t.turn) if t.is_check() else None
        destinos = c.tipos_dos_destinos()
        assinatura = (c.versao, c.selecionada, tuple(sorted(destinos.items())), rei_em_xeque)
        if assinatura == self._assinatura_destaques:
            return
        self._assinatura_destaques = assinatura

        for casa, e in self.casas.items():
            base = _cor_da_casa(casa)
            if casa == c.selecionada:
                base = _misturar(base, COR_SELECAO, 0.7)
            elif ultimo is not None and casa in (ultimo.from_square, ultimo.to_square):
                base = _misturar(base, COR_ULTIMO, 0.45)
            if casa == rei_em_xeque:
                base = _misturar(base, COR_XEQUE, 0.7)
            e.color = base

        for m in self.marcadores:
            destroy(m)
        self.marcadores = []
        for casa, tipo in destinos.items():
            x, _, z = casa_para_pos(casa)
            ocupada = t.piece_at(casa) is not None
            self.marcadores.append(
                Entity(
                    parent=self,
                    model=malha_cilindro(0.42 if ocupada else 0.16, 0.02, 32),
                    position=(x, 0.01, z),
                    color=COR_DESTINO[tipo],
                    alpha=0.45 if ocupada else 0.85,
                )
            )

    # ------------------------------------------------------------------ quadro a quadro

    def update(self) -> None:
        c = self.controlador
        c.atualizar()
        if c.versao != self._versao_vista:
            if c.ultimo is not None and c.versao == self._versao_vista + 1:
                self._animar(*c.ultimo)
            else:
                self._conferir()
            self._versao_vista = c.versao
        self._destacar()
        if mouse.right:
            self.orbita.girar(mouse.velocity[0], mouse.velocity[1])
            self._aplicar_camera()

    def input(self, key: str) -> None:
        if key == "scroll up":
            self.orbita.zoom(1)
            self._aplicar_camera()
        elif key == "scroll down":
            self.orbita.zoom(-1)
            self._aplicar_camera()
        elif key == "left mouse down" and not self.bloquear_clique():
            self.clicar_em(mouse.hovered_entity)

    def clicar_em(self, alvo: Entity | None) -> chess.Square | None:
        """Repassa ao controlador a casa da peça ou da casa clicada. Devolve a casa."""
        if alvo is None or not (alvo is self or alvo.has_ancestor(self)):
            return None
        casa = pos_para_casa(alvo.world_x, alvo.world_z)
        self.controlador.clicar(casa)
        return casa

    # ------------------------------------------------------------------ teste do clique

    def ponto_na_tela(self, casa: chess.Square, altura: float = 0.3) -> tuple[float, float] | None:
        """Onde a casa aparece na imagem, de -1 a 1 (o que a lente usa para o raio do mouse)."""
        from panda3d.core import Point2, Point3

        x, _, z = casa_para_pos(casa)
        no_mundo = Point3(x, altura, z)  # o Ursina configura o Panda3D com y para cima
        na_camera = camera.getRelativePoint(scene, no_mundo)
        na_tela = Point2()
        if not camera.lens.project(na_camera, na_tela):
            return None
        return na_tela.x, na_tela.y

    def entidade_na_tela(self, x: float, y: float) -> Entity | None:
        """O que o raio do mouse acerta no ponto (x, y) da imagem, como o Ursina faz no clique,
        mas sem mexer no cursor de verdade."""
        mouse._pickerNP.reparent_to(camera)
        mouse._pickerRay.set_from_lens(camera.lens_node, x, y)
        mouse._picker.traverse(scene)
        fila = mouse._pq
        if fila.get_num_entries() == 0:
            return None
        fila.sortEntries()
        for entrada in fila.getEntries():
            no = entrada.getIntoNodePath().parent
            for e in scene.entities:
                if no == e and e.collision:
                    return e
        return None
