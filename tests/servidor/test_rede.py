"""O WebSocket de verdade, em 127.0.0.1, com um cliente no lugar da Godot."""

import asyncio
import json
from dataclasses import replace

import chess
from websockets.asyncio.client import connect

from xadrez3d.aplicacao.jogo import Jogo
from xadrez3d.aplicacao.sessao import Sessao
from xadrez3d.aplicacao.tarefas import Tarefas
from xadrez3d.config import carregar_config
from xadrez3d.memory.banco import Memoria
from xadrez3d.servidor.rede import servir
from xadrez3d.servidor.servidor import Servidor

from ..analysis.avaliador_falso import AvaliadorFalso


def criar_servidor(tmp_path, *lances_ia) -> Servidor:
    fila = [chess.Move.from_uci(u) for u in lances_ia]
    config = replace(carregar_config(), pasta_dados=tmp_path)
    sessao = Sessao(config, Memoria(":memory:"), criar_avaliador=AvaliadorFalso)
    jogo = Jogo(sessao, Tarefas(), escolher=lambda t, p, r, m: fila.pop(0))
    return Servidor(jogo)


async def proximo(ws, condicao, tempo_s=5.0):
    """Lê mensagens até uma satisfazer `condicao`."""
    async with asyncio.timeout(tempo_s):
        while True:
            msg = json.loads(await ws.recv())
            if condicao(msg):
                return msg


def test_conecta_joga_e_sai(tmp_path):
    servidor = criar_servidor(tmp_path, "e7e5")

    async def roteiro():
        porta = asyncio.get_running_loop().create_future()
        tarefa = asyncio.create_task(servir(servidor, ao_abrir=porta.set_result))
        p = await porta
        async with connect(f"ws://127.0.0.1:{p}") as ws:
            inicial = await proximo(ws, lambda m: m["tipo"] == "estado")
            assert inicial["tela"] == "inicial"

            await ws.send(json.dumps({"comando": "voar"}))
            erro = await proximo(ws, lambda m: m["tipo"] == "erro")
            assert "desconhecido" in erro["mensagem"]
            await ws.send("isto não é json")
            erro = await proximo(ws, lambda m: m["tipo"] == "erro")
            assert erro["mensagem"]

            await ws.send(json.dumps({"comando": "jogar"}))
            await proximo(ws, lambda m: m.get("tela") == "partida")
            for casa in ("e2", "e4"):
                await ws.send(json.dumps({"comando": "clicar", "casa": casa}))
            # A IA responde na hora, mas o lance do jogador chega num estado só dele.
            await proximo(ws, lambda m: m.get("partida") and m["partida"]["historico"] == ["1. e4"])
            estado = await proximo(
                ws, lambda m: m.get("partida") and m["partida"]["historico"] == ["1. e4 e5"]
            )
            assert estado["partida"]["ultimo_lance"]["uci"] == "e7e5"
            assert estado["versao"] > inicial["versao"]

            # Uma segunda tela é recusada enquanto a primeira está conectada.
            async with connect(f"ws://127.0.0.1:{p}") as outra:
                await asyncio.wait_for(outra.wait_closed(), 5)
                assert outra.close_code == 1013

            await ws.send(json.dumps({"comando": "sair"}))
        await asyncio.wait_for(tarefa, 5)  # o servidor termina sozinho

    try:
        asyncio.run(roteiro())
    finally:
        servidor.jogo.fechar()


def test_fechar_a_tela_encerra_o_servidor(tmp_path):
    servidor = criar_servidor(tmp_path)

    async def roteiro():
        porta = asyncio.get_running_loop().create_future()
        tarefa = asyncio.create_task(servir(servidor, ao_abrir=porta.set_result))
        async with connect(f"ws://127.0.0.1:{await porta}") as ws:
            await proximo(ws, lambda m: m["tipo"] == "estado")
        await asyncio.wait_for(tarefa, 5)

    try:
        asyncio.run(roteiro())
    finally:
        servidor.jogo.fechar()
