"""O WebSocket entre o Python e a Godot (`xadrez-servidor`).

Escuta só em 127.0.0.1, numa porta livre escolhida na hora (ou `--porta`), e avisa a
porta numa linha `PORTA <n>` na saída, para quem abriu o servidor (o `xadrez-godot`)
saber onde a Godot deve conectar. Aceita uma tela por vez. A cada volta do laço, traz os
resultados da thread de trabalho e manda o estado se ele mudou. Quando a tela fecha a
conexão (ou manda `sair`), o servidor fecha o Stockfish e os bancos e termina.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import chess
from websockets.asyncio.server import ServerConnection, serve
from websockets.exceptions import ConnectionClosed

from xadrez3d.aplicacao import perfis
from xadrez3d.aplicacao.jogo import Jogo, abrir_sessoes
from xadrez3d.aplicacao.tarefas import Tarefas
from xadrez3d.config import carregar_config
from xadrez3d.core.relogio import ControleDeTempo
from xadrez3d.engine.niveis import NIVEIS
from xadrez3d.servidor.servidor import ErroDeComando, Servidor
from xadrez3d.tutor import glossario

ENDERECO = "127.0.0.1"
INTERVALO_S = 1 / 30
"""Uma volta do laço: traz resultados e manda o estado se mudou."""


def _erro(texto: str) -> str:
    return json.dumps({"tipo": "erro", "mensagem": texto}, ensure_ascii=False)


async def servir(
    servidor: Servidor,
    *,
    porta: int = 0,
    ao_abrir: Callable[[int], None] | None = None,
    intervalo_s: float = INTERVALO_S,
) -> None:
    """Atende telas até a primeira que conectou sair. `ao_abrir(porta)` avisa onde escuta."""
    fim = asyncio.Event()
    ocupado = False

    async def atender(ws: ServerConnection) -> None:
        nonlocal ocupado
        if ocupado:
            await ws.close(1013, "já há uma tela conectada")
            return
        ocupado = True
        servidor.reenviar()  # a tela nova recebe o estado inteiro na hora

        async def receber() -> None:
            async for texto in ws:
                try:
                    servidor.comando(json.loads(texto))
                except (ErroDeComando, json.JSONDecodeError) as e:
                    await ws.send(_erro(str(e)))
                if servidor.saindo:
                    return

        async def enviar() -> None:
            # Manda antes de processar a fila: o estado com o lance do jogador sai antes de
            # a resposta da IA (que pode vir na hora, do livro) ser aplicada. Assim cada
            # lance chega num estado próprio, e a Godot anima os dois.
            while not servidor.saindo:
                mensagem = servidor.mensagem()
                if mensagem is not None:
                    await ws.send(mensagem)
                servidor.atualizar()
                await asyncio.sleep(intervalo_s)

        tarefas = [asyncio.create_task(receber()), asyncio.create_task(enviar())]
        try:
            await asyncio.wait(tarefas, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for t in tarefas:
                t.cancel()
            for t in tarefas:
                try:
                    await t
                except (asyncio.CancelledError, ConnectionClosed):
                    pass
            fim.set()

    async with serve(atender, ENDERECO, porta) as srv:
        porta_real = srv.sockets[0].getsockname()[1] if srv.sockets else porta
        if ao_abrir is not None:
            ao_abrir(porta_real)
        await fim.wait()


# ---------------------------------------------------------------------- linha de comando


def _ler_nivel(texto: str) -> int | None:
    texto = texto.strip().lower()
    if texto in ("a", "aprende"):
        return None
    if texto.isdigit() and int(texto) in NIVEIS:
        return int(texto)
    raise argparse.ArgumentTypeError("o nível é de 1 a 5, ou A")


def argumentos_do_jogo(parser: argparse.ArgumentParser) -> None:
    """Os argumentos da partida, iguais no `xadrez-servidor` e no `xadrez-godot`."""
    parser.add_argument("--perfil", metavar="NOME", help="perfil (criado se não existir)")
    parser.add_argument("--modelo", metavar="NOME", help="modelo do Ollama só nesta execução")
    parser.add_argument(
        "--dados", metavar="PASTA", help="pasta do banco e dos PGNs só nesta execução"
    )
    parser.add_argument(
        "--nivel",
        type=_ler_nivel,
        default=False,
        help="com --cor (ou --exemplo), começa já na partida",
    )
    parser.add_argument("--cor", choices=["brancas", "pretas"])
    parser.add_argument("--relogio", metavar="MIN+SEG")
    parser.add_argument("--iniciante", action="store_true")
    parser.add_argument(
        "--exemplo",
        metavar="TERMO",
        help="a primeira partida começa na posição de exemplo do glossário (modo iniciante)",
    )


def montar_servidor(
    args: argparse.Namespace, parser: argparse.ArgumentParser
) -> tuple[Jogo, Servidor]:
    """Abre a sessão do perfil e monta o jogo e o servidor com as escolhas da linha de
    comando. Quem chama fecha o `Jogo` no fim."""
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
    sessao, abrir_perfil = abrir_sessoes(config_base, perfil, args.modelo)
    sessao.aquecer_tutor()
    jogo = Jogo(
        sessao,
        Tarefas(),
        fen=verbete.fen if verbete else None,
        config_base=config_base,
        perfil=perfil,
        abrir_perfil=abrir_perfil,
    )
    escolhas = jogo.escolhas_iniciais()
    escolhas.iniciante = escolhas.iniciante or args.iniciante or verbete is not None
    escolhas.relogio = args.relogio
    if verbete is not None:  # quem joga é quem tem a vez na posição do exemplo
        escolhas.cor = chess.Board(verbete.fen).turn
    if args.cor:
        escolhas.cor = chess.WHITE if args.cor == "brancas" else chess.BLACK
    if args.nivel is not False:
        escolhas.nivel = args.nivel
    servidor = Servidor(
        jogo,
        escolhas=escolhas,
        partida_ja=args.nivel is not False and bool(args.cor or verbete),
    )
    return jogo, servidor


def saida_em_utf8() -> None:
    """Acentos na saída e na ajuda (--help) mesmo num console em outra codificação."""
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            fluxo.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Servidor da tela Godot: o jogo em Python, falando JSON por WebSocket."
    )
    parser.add_argument("--porta", type=int, default=0, help="porta (padrão: uma livre)")
    argumentos_do_jogo(parser)
    saida_em_utf8()
    args = parser.parse_args(argv)
    jogo, servidor = montar_servidor(args, parser)

    def avisar(porta: int) -> None:
        print(f"PORTA {porta}", flush=True)

    try:
        asyncio.run(servir(servidor, porta=args.porta, ao_abrir=avisar))
    except KeyboardInterrupt:
        pass
    finally:
        jogo.fechar()


if __name__ == "__main__":
    main()
