"""O lado Python da tela Godot, sem rede: recebe comandos (dicionários) e diz qual estado
mandar. `rede.py` só passa isso pelo WebSocket; os testes usam esta classe direto.

O protocolo está em docs/PROTOCOLO.md.
"""

from __future__ import annotations

import json
import webbrowser
from collections.abc import Callable
from typing import Any

import chess

from xadrez3d.aplicacao import perfis
from xadrez3d.aplicacao.exportar import url_lichess
from xadrez3d.aplicacao.jogo import OPCOES_RELOGIO, Escolhas, Jogo, opcoes_de_nivel
from xadrez3d.aplicacao.progresso import dados_do_progresso
from xadrez3d.servidor import estado

VERSAO_PROTOCOLO = 1


class ErroDeComando(ValueError):
    """Comando que não existe, sem um campo, ou com um valor inválido."""


def _casa(valor: Any) -> chess.Square | None:
    if valor is None:
        return None
    try:
        return chess.parse_square(str(valor))
    except ValueError:
        raise ErroDeComando(f"casa inválida: {valor!r}") from None


class Servidor:
    """Uma tela Godot conectada: a tela inicial ou a partida, e o que muda entre as duas."""

    def __init__(
        self,
        jogo: Jogo,
        *,
        escolhas: Escolhas | None = None,
        abrir_navegador: Callable[[str], object] = webbrowser.open,
        partida_ja: bool = False,
    ) -> None:
        """`partida_ja`: começa direto na partida com as `escolhas` (sem a tela inicial)."""
        self.jogo = jogo
        self.escolhas = escolhas or jogo.escolhas_iniciais()
        self.abrir_navegador = abrir_navegador
        self.erro_inicial: str | None = None
        """Erro da tela inicial (nome de perfil inválido)."""
        self.saindo = False
        self.progresso: dict[str, Any] | None = None
        """A tela de progresso da IA, aberta por cima da tela atual, ou None."""
        self._pedido_progresso = 0
        self.versao = 0
        self._ultimo: str | None = None
        self._sons: list[str] = []
        jogo.tocar = self._sons.append  # os sons vão junto do próximo estado
        if partida_ja:
            self._jogar()

    # ------------------------------------------------------------------ estado

    @property
    def tela(self) -> str:
        return "partida" if self.jogo.controlador is not None else "inicial"

    def atualizar(self) -> None:
        """Uma volta do laço: traz os resultados da thread de trabalho e confere o relógio."""
        if self.jogo.controlador is not None:
            self.jogo.controlador.atualizar()
        else:
            self.jogo.tarefas.processar()  # o progresso pedido na tela inicial

    def estado(self) -> dict[str, Any]:
        """O estado inteiro agora (sem a versão e os sons, que dependem do envio)."""
        if self.jogo.controlador is None:
            return {
                "tela": "inicial",
                "inicial": estado.estado_inicial(
                    self.jogo.config_base, self.escolhas, self.erro_inicial
                ),
                "partida": None,
                "progresso": self.progresso,
            }
        return {
            "tela": "partida",
            "inicial": None,
            "partida": estado.estado_partida(self.jogo.controlador),
            "progresso": self.progresso,
        }

    def reenviar(self) -> None:
        """A próxima `mensagem()` vem mesmo sem mudança (uma tela acabou de conectar)."""
        self._ultimo = None

    def mensagem(self) -> str | None:
        """O JSON a mandar agora, ou None se nada mudou desde o último envio."""
        atual = json.dumps(self.estado(), ensure_ascii=False, sort_keys=True)
        if atual == self._ultimo and not self._sons:
            return None
        self._ultimo = atual
        self.versao += 1
        sons = list(self._sons)
        self._sons.clear()
        corpo = json.loads(atual)
        return json.dumps(
            {"tipo": "estado", "protocolo": VERSAO_PROTOCOLO, "versao": self.versao, "sons": sons}
            | corpo,
            ensure_ascii=False,
        )

    # ------------------------------------------------------------------ comandos

    def comando(self, msg: dict[str, Any]) -> None:
        """Aplica um comando da Godot. Levanta `ErroDeComando` se ele não vale."""
        if not isinstance(msg, dict) or not isinstance(msg.get("comando"), str):
            raise ErroDeComando('a mensagem precisa ser {"comando": "...", ...}')
        nome = msg["comando"]
        if nome == "sair":
            self.saindo = True
            return
        da_tela = self._INICIAL if self.tela == "inicial" else self._PARTIDA
        acao = da_tela.get(nome)
        if acao is None:
            outros = self._PARTIDA if self.tela == "inicial" else self._INICIAL
            if nome in outros:
                raise ErroDeComando(f"{nome} não vale na tela {self.tela}")
            raise ErroDeComando(f"comando desconhecido: {nome}")
        acao(self, msg)

    # tela inicial

    def _escolher(self, msg: dict[str, Any]) -> None:
        e = self.escolhas
        for campo, valor in msg.items():
            if campo == "comando":
                continue
            if campo == "cor":
                if valor not in ("brancas", "pretas"):
                    raise ErroDeComando("cor é 'brancas' ou 'pretas'")
                e.cor = chess.WHITE if valor == "brancas" else chess.BLACK
            elif campo == "nivel":
                if valor not in [v for _, v in opcoes_de_nivel()]:
                    raise ErroDeComando(f"nível inválido: {valor!r}")
                e.nivel = valor
            elif campo == "iniciante":
                e.iniciante = bool(valor)
            elif campo == "relogio":
                if valor not in [v for _, v in OPCOES_RELOGIO]:
                    raise ErroDeComando(f"relógio inválido: {valor!r}")
                e.relogio = valor
            elif campo == "perfil":
                try:
                    existe = perfis.existe(self.jogo.config_base, str(valor))
                except ValueError:
                    existe = False
                if not existe:
                    raise ErroDeComando(f"perfil inexistente: {valor!r}")
                e.perfil = perfis.chave_do_nome(str(valor))
            else:
                raise ErroDeComando(f"escolha desconhecida: {campo}")

    def _criar_perfil(self, msg: dict[str, Any]) -> None:
        try:
            p = perfis.criar_perfil(self.jogo.config_base, str(msg.get("nome", "")))
        except ValueError as e:
            # aparece na tela inicial; não é erro de protocolo
            self.erro_inicial = str(e).capitalize() + "."
            return
        self.erro_inicial = None
        self.escolhas.perfil = p.chave

    def _jogar(self, msg: dict[str, Any] | None = None) -> None:
        self.erro_inicial = None
        self._fechar_progresso()
        self.jogo.criar_partida(self.escolhas).iniciar()

    # partida

    def _c(self):
        return self.jogo.controlador

    def _clicar(self, msg: dict[str, Any]) -> None:
        if "casa" not in msg:
            raise ErroDeComando("clicar precisa de 'casa' (ou null para limpar)")
        self._c().clicar(_casa(msg["casa"]))

    def _promover(self, msg: dict[str, Any]) -> None:
        tipo = estado.PECA_DO_NOME.get(msg.get("peca"))
        if tipo is None:
            raise ErroDeComando(f"peça da promoção: {', '.join(estado.PECA_DO_NOME)}")
        self._c().escolher_promocao(tipo)

    def _nova_partida(self, msg: dict[str, Any]) -> None:
        """Volta para a tela inicial com as escolhas da partida que acabou."""
        if not self._c().encerrada:
            raise ErroDeComando("encerre a partida antes (a análise roda no fim)")
        self.escolhas = self.jogo.escolhas_da_partida()
        self.jogo.controlador = None
        self._fechar_progresso()

    def _lichess(self, msg: dict[str, Any]) -> None:
        c = self._c()
        if not c.partida.lances:
            raise ErroDeComando("a partida não tem lances")
        url, _ = url_lichess(c.partida.pgn(), c.cor_jogador)
        self.abrir_navegador(url)

    # nas duas telas

    def _ver_progresso(self, msg: dict[str, Any] | None = None) -> None:
        """Abre o progresso da IA do perfil escolhido (na partida, só depois do fim). Os
        dados são lidos na thread de trabalho: assim vêm depois da análise que estiver na
        fila e nunca no meio dela."""
        if self.jogo.controlador is None:
            self.jogo.trocar_perfil(self.escolhas.perfil)
        elif not self.jogo.controlador.encerrada:
            raise ErroDeComando("o progresso abre na tela inicial ou depois do fim da partida")
        self._pedido_progresso += 1
        pedido = self._pedido_progresso
        memoria = self.jogo.sessao.memoria
        perfil = self.jogo.perfil.nome
        self.progresso = dict(estado.PROGRESSO_CARREGANDO)

        def pronto(prog) -> None:
            if pedido == self._pedido_progresso:
                self.progresso = estado.estado_progresso(prog, perfil)

        def falhou(erro: BaseException) -> None:
            if pedido == self._pedido_progresso:
                self.progresso = {
                    "carregando": False,
                    "erro": f"Não deu para ler o progresso: {erro}",
                }

        self.jogo.tarefas.enviar(lambda: dados_do_progresso(memoria), pronto, falhou)

    def _fechar_progresso(self, msg: dict[str, Any] | None = None) -> None:
        self.progresso = None
        self._pedido_progresso += 1  # um pedido que ainda não voltou fica sem efeito

    _INICIAL: dict[str, Callable[[Servidor, dict[str, Any]], None]] = {
        "escolher": _escolher,
        "criar_perfil": _criar_perfil,
        "jogar": _jogar,
        "ver_progresso": _ver_progresso,
        "fechar_progresso": _fechar_progresso,
    }
    _PARTIDA: dict[str, Callable[[Servidor, dict[str, Any]], None]] = {
        "clicar": _clicar,
        "promover": _promover,
        "cancelar_promocao": lambda s, m: s._c().cancelar_promocao(),
        "responder_aviso": lambda s, m: s._c().responder_aviso(bool(m.get("jogar"))),
        "dica": lambda s, m: s._c().pedir_dica(),
        "explicar": lambda s, m: s._c().explicar(),
        "desfazer": lambda s, m: s._c().desfazer(),
        "encerrar": lambda s, m: s._c().encerrar(),
        "resumo": lambda s, m: s._c().pedir_resumo(),
        "lichess": _lichess,
        "nova_partida": _nova_partida,
        "ver_progresso": _ver_progresso,
        "fechar_progresso": _fechar_progresso,
    }
