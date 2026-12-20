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
from xadrez3d.aplicacao.replay import lista_de_replays, replay_da_gravada, replay_do_tabuleiro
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


def _id_da_partida(msg: dict[str, Any]) -> int:
    valor = msg.get("id")
    if not isinstance(valor, int) or isinstance(valor, bool):
        raise ErroDeComando("o replay precisa do 'id' da partida (um inteiro)")
    return valor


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
        self.replays: dict[str, Any] | None = None
        """A lista de replays do perfil, aberta por cima da tela inicial, ou None."""
        self.replay: dict[str, Any] | None = None
        """O replay aberto (da lista ou da tela de fim), ou None."""
        self._pedido_replays = 0
        self._pedido_replay = 0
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
        self._completar_replay()
        extras = {"progresso": self.progresso, "replays": self.replays, "replay": self.replay}
        if self.jogo.controlador is None:
            return {
                "tela": "inicial",
                "inicial": estado.estado_inicial(
                    self.jogo.config_base, self.escolhas, self.erro_inicial
                ),
                "partida": None,
            } | extras
        return {
            "tela": "partida",
            "inicial": None,
            "partida": estado.estado_partida(self.jogo.controlador),
        } | extras

    def _completar_replay(self) -> None:
        """O replay aberto na tela de fim ganha a estrela quando a análise grava a partida."""
        c, r = self.jogo.controlador, self.replay
        if c is None or r is None or r.get("origem") != "fim" or r.get("id") is not None:
            return
        if not c.analisando and self.jogo.sessao.ultima_partida_id is not None:
            r["id"] = self.jogo.sessao.ultima_partida_id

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
        self._fechar_replays()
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
        self._fechar_replay()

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

    # replays

    def _ver_replays(self, msg: dict[str, Any] | None = None) -> None:
        """Abre a lista das partidas gravadas do perfil escolhido (lida na thread de
        trabalho, como o progresso)."""
        self.jogo.trocar_perfil(self.escolhas.perfil)
        self._pedido_replays += 1
        pedido = self._pedido_replays
        memoria = self.jogo.sessao.memoria
        perfil = self.jogo.perfil.nome
        self.replays = dict(estado.CARREGANDO)

        def pronto(itens) -> None:
            if pedido == self._pedido_replays:
                self.replays = estado.estado_replays(itens, perfil)

        def falhou(erro: BaseException) -> None:
            if pedido == self._pedido_replays:
                self.replays = {
                    "carregando": False,
                    "erro": f"Não deu para ler as partidas: {erro}",
                }

        self.jogo.tarefas.enviar(lambda: lista_de_replays(memoria.partidas()), pronto, falhou)

    def _fechar_replays(self, msg: dict[str, Any] | None = None) -> None:
        self.replays = None
        self._pedido_replays += 1
        self._fechar_replay()

    def _abrir_replay(self, msg: dict[str, Any]) -> None:
        """Na tela inicial, a partida `id` da lista; na partida, a que acabou de terminar."""
        c = self.jogo.controlador
        if c is not None:
            if not c.encerrada:
                raise ErroDeComando("o replay abre depois do fim da partida")
            if not c.partida.lances:
                raise ErroDeComando("a partida não tem lances")
            self._pedido_replay += 1
            self.replay = estado.estado_replay(self._replay_da_partida(), "fim")
            return
        partida_id = _id_da_partida(msg)
        self._pedido_replay += 1
        pedido = self._pedido_replay
        memoria = self.jogo.sessao.memoria
        self.replay = dict(estado.CARREGANDO)

        def ler():
            gravada = memoria.partida(partida_id)
            if gravada is None:
                raise LookupError(f"a partida {partida_id} não existe")
            return replay_da_gravada(gravada)

        def pronto(replay) -> None:
            if pedido == self._pedido_replay:
                self.replay = estado.estado_replay(replay, "lista")

        def falhou(erro: BaseException) -> None:
            if pedido == self._pedido_replay:
                self.replay = {"carregando": False, "erro": f"Não deu para abrir o replay: {erro}"}

        self.jogo.tarefas.enviar(ler, pronto, falhou)

    def _replay_da_partida(self):
        c = self.jogo.controlador
        return replay_do_tabuleiro(
            c.partida.tabuleiro,
            c.cor_jogador,
            resultado=c.fim.resultado if c.fim else "*",
            motivo=c.fim.motivo.value if c.fim else "",
            data=c.partida.inicio.isoformat(timespec="seconds"),
            nivel=c.forca.nivel,
            modo=c.forca.modo,
            abertura=c.abertura,
        )

    def _fechar_replay(self, msg: dict[str, Any] | None = None) -> None:
        self.replay = None
        self._pedido_replay += 1

    def _marcar_replay(self, msg: dict[str, Any]) -> None:
        """Põe ou tira a estrela. A tela muda na hora; o banco grava na thread de trabalho
        (e, se não der, a estrela volta)."""
        partida_id = _id_da_partida(msg)
        favorita = msg.get("favorita")
        if not isinstance(favorita, bool):
            raise ErroDeComando("marcar_replay precisa de 'favorita' (true ou false)")
        self._pintar_favorita(partida_id, favorita)
        memoria = self.jogo.sessao.memoria

        def pronto(existia: bool) -> None:
            if not existia:
                self._pintar_favorita(partida_id, not favorita)

        self.jogo.tarefas.enviar(
            lambda: memoria.marcar_favorita(partida_id, favorita),
            pronto,
            lambda _erro: self._pintar_favorita(partida_id, not favorita),
        )

    def _pintar_favorita(self, partida_id: int, favorita: bool) -> None:
        for item in (self.replays or {}).get("itens", []):
            if item["id"] == partida_id:
                item["favorita"] = favorita
        if self.replay is not None and self.replay.get("id") == partida_id:
            self.replay["favorita"] = favorita

    _INICIAL: dict[str, Callable[[Servidor, dict[str, Any]], None]] = {
        "escolher": _escolher,
        "criar_perfil": _criar_perfil,
        "jogar": _jogar,
        "ver_progresso": _ver_progresso,
        "fechar_progresso": _fechar_progresso,
        "ver_replays": _ver_replays,
        "fechar_replays": _fechar_replays,
        "abrir_replay": _abrir_replay,
        "fechar_replay": _fechar_replay,
        "marcar_replay": _marcar_replay,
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
        "abrir_replay": _abrir_replay,
        "fechar_replay": _fechar_replay,
        "marcar_replay": _marcar_replay,
    }
