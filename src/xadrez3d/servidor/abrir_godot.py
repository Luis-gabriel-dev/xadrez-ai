"""O `xadrez-godot`: sobe o servidor e abre a tela Godot com a porta dele.

O jogo continua todo em Python (`servidor/`); a Godot só desenha (docs/PROTOCOLO.md).
Fechar a janela fecha a conexão, e então o servidor fecha o Stockfish e os bancos. Se a
Godot morrer sem conectar, o servidor também para; se o servidor terminar primeiro, a
Godot é fechada. O caminho da Godot vem de `[godot]` no `config.toml`: no executável, a
tela exportada (`tela`); no repositório, a Godot com o projeto (`executavel`, `projeto`).
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import subprocess
import sys
import traceback
from collections.abc import Callable, Sequence
from pathlib import Path

from xadrez3d.aplicacao.sons import PASTA_SONS
from xadrez3d.config import RAIZ_PROJETO, ConfigGodot, ConfigSons, carregar_config
from xadrez3d.servidor.rede import argumentos_do_jogo, montar_servidor, saida_em_utf8, servir
from xadrez3d.servidor.servidor import Servidor

ESPERA_S = 5.0
"""Quanto um lado espera o outro terminar sozinho antes de ser fechado à força."""
IMPORTAR_S = 600
"""Limite da importação do projeto na primeira vez."""


def exportada(godot: ConfigGodot) -> bool:
    """Se a tela exportada está lá (no executável): ela abre sozinha, sem o projeto."""
    return godot.tela is not None and godot.tela.is_file()


def problema_com_a_godot(godot: ConfigGodot) -> str | None:
    """O texto para a pessoa se a Godot ou o projeto não estão onde a configuração diz."""
    if exportada(godot):
        return None
    if not godot.executavel.is_file():
        return (
            f"Não achei a Godot em {godot.executavel}.\n"
            "Baixe a Godot 4.8 (https://godotengine.org/download) e ponha o executável "
            "nesse caminho, ou aponte para a sua instalação no config.local.toml:\n"
            "  [godot]\n"
            '  executavel = "C:/caminho/para/Godot_v4.8-stable_win64.exe"\n'
            "Sem a Godot, o jogo continua no terminal: xadrez."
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
    godot: ConfigGodot,
    porta: int,
    sons: ConfigSons,
    extras: Sequence[str] = (),
    cena: Sequence[str] = (),
    pasta_sons: Path = PASTA_SONS,
) -> list[str]:
    """A linha que abre a tela. `extras` são opções da própria Godot (os testes usam
    `--headless` e `--quit-after`; a janela, `--resolution`); depois do `--` vem o que a
    cena lê (principal.gd), com `cena` no fim (a captura). A tela exportada não tem o
    projeto ao lado, então recebe a pasta dos sons."""
    if exportada(godot):
        comando = [str(godot.tela), *extras, "--", f"--sons={pasta_sons.resolve().as_posix()}"]
    else:
        comando = [str(godot.executavel), "--path", str(godot.projeto), *extras, "--"]
    comando += ["--porta", str(porta), f"--volume={sons.volume:g}"]
    if not sons.ligado:
        comando.append("--sem-som")
    return comando + list(cena)


def _ler_janela(texto: str) -> str:
    partes = texto.lower().split("x")
    if len(partes) != 2 or not all(p.isdigit() and int(p) >= 200 for p in partes):
        raise argparse.ArgumentTypeError("use LARGURAxALTURA, ex.: 1280x800")
    return f"{int(partes[0])}x{int(partes[1])}"


def opcoes_da_tela(args: argparse.Namespace) -> tuple[list[str], list[str]]:
    """As opções da Godot (tamanho da janela) e as da cena (captura e cliques)."""
    extras = ["--resolution", args.janela] if args.janela else []
    cena: list[str] = []
    if args.captura:
        cena.append(f"--captura={Path(args.captura).resolve().as_posix()}")
        if args.cliques:
            cena.append(f"--cliques={args.cliques}")
    return extras, cena


def argumentos_da_tela(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--janela", type=_ler_janela, help="tamanho da janela (ex.: 1600x1000)")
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
        "desfazer, virar, som, encerrar, dama/torre/bispo/cavalo (promoção), sim, nao "
        "(aviso), resumo, nova, jogar, perfil=NOME (na tela inicial), progresso, "
        "fechar_progresso, painel (esconde ou mostra o painel), perfis (abre a lista de "
        "perfis), minimizar e voltar (a tela de fim), replays, fechar_replays, todas, "
        "favoritas, assistir e estrela_lista (a lista de replays), replay (o da tela de fim), "
        "avancar, recuar, inicio, final, tocar, estrela e fechar_replay (no replay)",
    )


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
    argumentos_da_tela(parser)
    saida_em_utf8()
    args = parser.parse_args(argv)
    if args.cliques and not args.captura:
        parser.error("--cliques só vale com --captura")
    extras, cena = opcoes_da_tela(args)
    config = carregar_config()
    godot = config.godot
    problema = problema_com_a_godot(godot)
    if problema:
        print(problema, file=sys.stderr)
        raise SystemExit(1)
    if not exportada(godot) and precisa_importar(godot.projeto):
        print("Preparando a tela Godot (só na primeira vez, pode levar um minuto)...", flush=True)
        subprocess.run(comando_de_importar(godot), capture_output=True, timeout=IMPORTAR_S)
    jogo, servidor = montar_servidor(args, parser)
    try:
        asyncio.run(
            rodar(
                servidor,
                lambda porta: comando_da_godot(godot, porta, config.sons, extras, cena),
            )
        )
    except KeyboardInterrupt:
        pass
    finally:
        jogo.fechar()


if __name__ == "__main__":
    main()


ARQUIVO_LOG = "xadrez-godot.log"


def _caixa_do_windows(texto: str) -> None:  # pragma: no cover - abre uma janela
    import ctypes

    ctypes.windll.user32.MessageBoxW(None, texto, "Xadrez 3D", 0x10)


def main_sem_console(
    argv: list[str] | None = None,
    *,
    pasta_log: Path | None = None,
    caixa: Callable[[str], object] = _caixa_do_windows,
    principal: Callable[[list[str] | None], None] = main,
) -> int:
    """O `xadrez-godot.exe` empacotado não tem console: a saída vai para
    `data/xadrez-godot.log`, e um problema (sem a Godot, um erro inesperado) aparece numa
    caixa de mensagem, com o fim do log. Devolve o código de saída."""
    pasta = pasta_log or RAIZ_PROJETO / "data"
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / ARQUIVO_LOG
    with caminho.open("w", encoding="utf-8") as log:
        antes = sys.stdout, sys.stderr
        sys.stdout = sys.stderr = log
        codigo = 0
        try:
            principal(argv)
        except SystemExit as saida:
            if saida.code is None or isinstance(saida.code, int):
                codigo = saida.code or 0
            else:  # SystemExit("texto"), como o parser.error
                print(saida.code, file=log)
                codigo = 1
        except Exception:
            traceback.print_exc(file=log)
            codigo = 1
        finally:
            sys.stdout, sys.stderr = antes
    if codigo != 0:
        fim = caminho.read_text(encoding="utf-8").strip()[-1500:]
        caixa(f"O jogo não abriu.\n\n{fim}\n\n(Tudo em {caminho})")
    return codigo
