"""Uma execução das telas 3D (Ursina e Godot), sem nada de tela: as escolhas da tela
inicial, o perfil em uso, criar cada partida e fechar tudo ao sair.

As telas só desenham: o Ursina herda o `Jogo` daqui e põe as entidades em volta; o
servidor da Godot o usa direto.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import chess

from xadrez3d.aplicacao import perfis
from xadrez3d.aplicacao.assistente import Assistente, avaliador_do_iniciante
from xadrez3d.aplicacao.controlador import Controlador, EscolherLance, Mensagem
from xadrez3d.aplicacao.modelos import embeddings_da_config
from xadrez3d.aplicacao.sessao import Sessao, tutor_da_config
from xadrez3d.aplicacao.tarefas import Tarefas
from xadrez3d.config import Config
from xadrez3d.core.relogio import ControleDeTempo, Relogio
from xadrez3d.engine.motor import escolher_lance
from xadrez3d.engine.niveis import NIVEIS, NOMES_NIVEIS
from xadrez3d.memory.banco import Memoria

AbrirPerfil = Callable[[perfis.Perfil], Sessao]

OPCOES_RELOGIO: list[tuple[str, str | None]] = [
    ("Sem", None),
    ("5+3", "5+3"),
    ("10+5", "10+5"),
    ("15+10", "15+10"),
]
"""(rótulo, controle de tempo) da tela inicial."""


def abrir_sessoes(
    config_base: Config, perfil: perfis.Perfil, modelo: str | None = None
) -> tuple[Sessao, AbrirPerfil]:
    """A sessão do perfil (banco, tutor, busca nas lições) e como abrir a de outro perfil,
    com o mesmo tutor. `modelo`: o modelo do Ollama só nesta execução."""
    config = perfis.config_do_perfil(config_base, perfil)
    tutor = tutor_da_config(config, modelo)

    def abrir(p: perfis.Perfil) -> Sessao:
        c = perfis.config_do_perfil(config_base, p)
        return Sessao(c, Memoria(c.caminho_banco), tutor=tutor, embeddings=embeddings_da_config(c))

    return abrir(perfil), abrir


def opcoes_de_nivel() -> list[tuple[str, int | None]]:
    """(rótulo, nível) da tela inicial; None é a IA que aprende."""
    return [*((f"{n} {NOMES_NIVEIS[n]}", n) for n in sorted(NIVEIS)), ("IA que aprende", None)]


@dataclass
class Escolhas:
    cor: chess.Color = chess.WHITE
    nivel: int | None = 1
    """None = IA que aprende."""
    iniciante: bool = False
    perfil: str = perfis.PRINCIPAL
    """Chave do perfil (pasta de dados) de quem joga."""
    relogio: str | None = None
    """Controle de tempo ("10+5"), ou None para jogar sem relógio."""


class Jogo:
    """O que vive entre as partidas de uma execução: sessão do perfil, Stockfish do modo
    iniciante e a partida atual."""

    def __init__(
        self,
        sessao: Sessao,
        tarefas: Tarefas,
        *,
        fen: str | None = None,
        config_base: Config | None = None,
        perfil: perfis.Perfil | None = None,
        abrir_perfil: AbrirPerfil | None = None,
        tocar: Callable[[str], None] | None = None,
        escolher: EscolherLance = escolher_lance,
    ) -> None:
        """`config_base`: a configuração sem perfil (onde ficam as pastas dos perfis).
        `abrir_perfil`: cria a sessão (banco) de outro perfil, quando a pessoa troca.
        `tocar`: recebe os sons da partida (None = sem som). `escolher`: o motor (os
        testes passam um roteirizado)."""
        self.sessao = sessao
        self.tarefas = tarefas
        self.fen = fen
        self.config = sessao.config
        self.config_base = config_base or sessao.config
        self.perfil = perfil or perfis.perfil(self.config_base, perfis.PRINCIPAL)
        self.abrir_perfil = abrir_perfil
        self.tocar = tocar
        self.escolher = escolher
        self.sessoes_antigas: list[Sessao] = []
        """Sessões de perfis trocados: a análise delas pode estar rodando ao sair."""
        self.avaliador = None
        """O Stockfish do modo iniciante: aberto na primeira partida que precisa dele e
        mantido entre as partidas (abrir custa uns 0,3 s); fecha só ao sair do jogo."""
        self.aviso_avaliador: str | None = None
        self.controlador: Controlador | None = None

    def escolhas_iniciais(self) -> Escolhas:
        return Escolhas(iniciante=self.config.iniciante.ligado, perfil=self.perfil.chave)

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

    def criar_partida(self, escolhas: Escolhas) -> Controlador:
        """O Controlador da partida pedida, ainda sem `iniciar()` (a tela monta o que
        precisa antes)."""
        self.trocar_perfil(escolhas.perfil)
        sessao, config = self.sessao, self.config
        fen, self.fen = self.fen, None  # a posição de exemplo vale só para a primeira partida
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
            escolher=self.escolher,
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
            tocar=self.tocar,
        )
        if aviso:
            c.mensagens.append(Mensagem(aviso, "aviso"))
        self.controlador = c
        return c

    def escolhas_da_partida(self) -> Escolhas:
        """As escolhas da partida atual, para a próxima começar igual."""
        c = self.controlador
        if c is None:
            return self.escolhas_iniciais()
        return Escolhas(
            cor=c.cor_jogador,
            nivel=c.forca.nivel if c.forca.modo == "fixo" else None,
            iniciante=c.assistente is not None,
            perfil=self.perfil.chave,
            relogio=c.relogio.controle.descricao if c.relogio else None,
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
