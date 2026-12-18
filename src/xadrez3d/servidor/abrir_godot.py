"""O `xadrez-godot`: sobe o servidor e abre a tela Godot com a porta dele.

O jogo continua todo em Python (`servidor/`); a Godot só desenha (docs/PROTOCOLO.md).
Fechar a janela fecha a conexão, e então o servidor fecha o Stockfish e os bancos. Se a
Godot morrer sem conectar, o servidor também para; se o servidor terminar primeiro, a
Godot é fechada. O caminho da Godot vem de `[godot]` no `config.toml`.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from xadrez3d.config import ConfigGodot, ConfigSons, carregar_config
from xadrez3d.servidor.rede import argumentos_do_jogo, montar_servidor, saida_em_utf8, servir
from xadrez3d.servidor.servidor import Servidor

ESPERA_S = 5.0
"""Quanto um lado espera o outro terminar sozinho antes de ser fechado à força."""
IMPORTAR_S = 600
"""Limite da importação do projeto na primeira vez."""


def problema_com_a_godot(godot: ConfigGodot) -> str | None:
    """O texto para a pessoa se a Godot ou o projeto não estão onde a configuração diz."""
    if not godot.executavel.is_file():
        return (
            f"Não achei a Godot em {godot.executavel}.\n"
            "Baixe a Godot 4.8 (https://godotengine.org/download) e ponha o executável "
            "nesse caminho, ou aponte para a sua instalação no config.local.toml:\n"
            "  [godot]\n"
            '  executavel = "C:/caminho/para/Godot_v4.8-stable_win64.exe"\n'
            "Sem a Godot, a tela 3D antiga continua disponível: xadrez-3d."
        )
    if not (godot.projeto / "project.godot").is_file():
        return (
            f"Não achei o projeto Godot em {godot.projeto} (falta o project.godot).\n"
            "Confira [godot] projeto no config.toml."
        )
    return None


def precisa_importar(projeto: Path) -> bool:
    """Numa cópia nova do repositório a Godot ainda não registrou as classes do GDScript
    (ficam em .godot/, fora do git); sem isso a cena não carrega."""
    return not (projeto / ".godot" / "global_script_class_cache.cfg").is_file()


def comando_de_importar(godot: ConfigGodot) -> list[str]:
    return [str(godot.executavel), "--headless", "--path", str(godot.projeto), "--import"]


def comando_da_godot(
    godot: ConfigGodot, porta: int, sons: ConfigSons, extras: Sequence[str] = ()
) -> list[str]:
    """A linha que abre a tela. `extras` são opções da própria Godot (os testes usam
    `--headless` e `--quit-after`); depois do `--` vem o que a cena lê (principal.gd)."""
    comando = [str(godot.executavel), "--path", str(godot.projeto), *extras, "--"]
    comando += ["--porta", str(porta), f"--volume={sons.volume:g}"]
    if not sons.ligado:
        comando.append("--sem-som")
    return comando


async def rodar(
    servidor: Servidor,
    abrir: Callable[[int], list[str]],
    *,
    espera_s: float = ESPERA_S,
) -> int | None:
    """Sobe o servidor, abre a tela com `abrir(porta)` e espera os dois terminarem.
    Devolve o código de saída da tela."""
    loop = asyncio.get_running_loop()
    porta: asyncio.Future[int] = loop.create_future()
    tarefa = asyncio.create_task(servir(servidor, ao_abrir=porta.set_result))
    await asyncio.wait({tarefa, porta}, return_when=asyncio.FIRST_COMPLETED)
    if not porta.done():
        tarefa.result()  # o servidor nem abriu: mostra o porquê
        return None
    processo = await asyncio.create_subprocess_exec(*abrir(porta.result()))
    espera = asyncio.create_task(processo.wait())
    try:
        await asyncio.wait({tarefa, espera}, return_when=asyncio.FIRST_COMPLETED)
        if not tarefa.done():
            # A janela fechou. Se ela conectou, a conexão caiu e o servidor já está
            # terminando; se morreu antes de conectar, ninguém mais vai chegar.
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(asyncio.shield(tarefa), espera_s)
            if not tarefa.done():
                tarefa.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await tarefa
        elif not espera.done():
            # O servidor terminou (o `sair`): a Godot fecha sozinha; senão, fecha-se aqui.
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(asyncio.shield(espera), espera_s)
            if not espera.done():
                processo.terminate()
        return await espera
    finally:
        if processo.returncode is None:
            processo.kill()
            await processo.wait()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Xadrez 3D na tela Godot (o jogo e a IA rodam em Python)."
    )
    argumentos_do_jogo(parser)
    saida_em_utf8()
    args = parser.parse_args(argv)
    config = carregar_config()
    godot = config.godot
    problema = problema_com_a_godot(godot)
    if problema:
        print(problema, file=sys.stderr)
        raise SystemExit(1)
    if precisa_importar(godot.projeto):
        print("Preparando a tela Godot (só na primeira vez, pode levar um minuto)...", flush=True)
        subprocess.run(comando_de_importar(godot), capture_output=True, timeout=IMPORTAR_S)
    jogo, servidor = montar_servidor(args, parser)
    try:
        asyncio.run(rodar(servidor, lambda porta: comando_da_godot(godot, porta, config.sons)))
    except KeyboardInterrupt:
        pass
    finally:
        jogo.fechar()


if __name__ == "__main__":
    main()
