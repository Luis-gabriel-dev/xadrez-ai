"""Monta o executável do jogo: `python empacotar.py` cria `dist/xadrez3d/`.

A pasta fica pronta para copiar para outro computador com Windows, sem instalar Python:

    dist/xadrez3d/
        xadrez.exe            o jogo no terminal
        xadrez-3d.exe         o jogo em 3D
        config.toml           a mesma configuração do projeto (um config.local.toml ao lado
                              muda só aquela máquina)
        assets/               sons (e modelos das peças, se houver)
        tools/stockfish/      o Stockfish, com a licença dele
        data/                 criada no primeiro jogo: memória, lições e partidas
        _internal/            Python e as bibliotecas

O Ollama não vai junto: sem ele, o jogo funciona sem os textos do tutor.
Precisa do PyInstaller no venv: `pip install -e ".[empacotar]"`.
"""

from __future__ import annotations

import argparse
import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
NOME = "xadrez3d"
RECEITA = RAIZ / "pacote" / "xadrez3d.spec"

EXTRAS = (
    # (origem na raiz do projeto, destino na pasta do executável, obrigatório)
    ("config.toml", "config.toml", True),
    ("README.md", "README.md", True),
    ("assets/sons", "assets/sons", True),
    ("assets/modelos", "assets/modelos", False),
    ("tools/stockfish/stockfish.exe", "tools/stockfish/stockfish.exe", True),
    ("tools/stockfish/Copying.txt", "tools/stockfish/Copying.txt", False),
)
"""O que vai ao lado dos executáveis. `data/` e `config.local.toml` do projeto ficam de
fora: são desta máquina."""

PRESERVAR = ("data", "config.local.toml")
"""O que já estiver na pasta do executável e sobrevive a um novo empacotamento (o
PyInstaller apaga a pasta inteira): a memória, as partidas e a configuração de quem jogou."""


def problemas(raiz: Path = RAIZ, *, pyinstaller: bool = True) -> list[str]:
    """O que impede de empacotar (lista vazia = pode seguir)."""
    erros = [
        f"falta {origem} (o executável precisa dele)"
        for origem, _, obrigatorio in EXTRAS
        if obrigatorio and not (raiz / origem).exists()
    ]
    if pyinstaller and importlib.util.find_spec("PyInstaller") is None:
        erros.append('falta o PyInstaller: pip install -e ".[empacotar]"')
    return erros


def copiar_extras(destino: Path, raiz: Path = RAIZ) -> list[str]:
    """Copia os `EXTRAS` que existem para `destino` e devolve os caminhos copiados."""
    copiados = []
    for origem, alvo, _ in EXTRAS:
        de, para = raiz / origem, destino / alvo
        if not de.exists():
            continue
        para.parent.mkdir(parents=True, exist_ok=True)
        if de.is_dir():
            shutil.copytree(de, para, dirs_exist_ok=True)
        else:
            shutil.copy2(de, para)
        copiados.append(alvo)
    return copiados


def guardar(destino: Path, cofre: Path) -> list[str]:
    """Tira os `PRESERVAR` de `destino` para `cofre` antes do PyInstaller apagar a pasta."""
    guardados = []
    for nome in PRESERVAR:
        if (destino / nome).exists():
            cofre.mkdir(parents=True, exist_ok=True)
            shutil.move(destino / nome, cofre / nome)
            guardados.append(nome)
    return guardados


def devolver(cofre: Path, destino: Path) -> None:
    """Põe de volta o que `guardar` tirou (mesmo se o PyInstaller falhou)."""
    if not cofre.exists():
        return
    destino.mkdir(parents=True, exist_ok=True)
    for item in list(cofre.iterdir()):
        if (destino / item.name).exists():
            raise FileExistsError(f"{destino / item.name} já existe; o original está em {item}")
        shutil.move(item, destino / item.name)
    cofre.rmdir()


def rodar_pyinstaller(raiz: Path = RAIZ) -> None:
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            str(RECEITA),
            "--noconfirm",
            "--clean",
            "--distpath",
            str(raiz / "dist"),
            "--workpath",
            str(raiz / "build"),
        ],
        check=True,
        cwd=raiz,
    )


def conferir(destino: Path) -> list[str]:
    """Roda o `xadrez.exe` empacotado num comando que não joga (lista os perfis) e devolve
    os problemas encontrados."""
    exe = destino / "xadrez.exe"
    for nome in ("xadrez.exe", "xadrez-3d.exe"):
        if not (destino / nome).exists():
            return [f"não foi criado: {nome}"]
    r = subprocess.run(
        [str(exe), "--perfis"], capture_output=True, text=True, encoding="utf-8", timeout=120
    )
    if r.returncode != 0 or "Perfis" not in r.stdout:
        return [f"xadrez.exe --perfis falhou ({r.returncode}): {(r.stderr or r.stdout)[-500:]}"]
    return []


def tamanho_mb(pasta: Path) -> float:
    return sum(f.stat().st_size for f in pasta.rglob("*") if f.is_file()) / 1e6


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Monta dist/xadrez3d/ com o PyInstaller.")
    parser.add_argument(
        "--so-extras",
        action="store_true",
        help="não roda o PyInstaller; só copia config, assets e Stockfish de novo",
    )
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):  # o console do Windows pode não ser UTF-8
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    erros = problemas(pyinstaller=not args.so_extras)
    if erros:
        for erro in erros:
            print(f"Não dá para empacotar: {erro}.")
        return 1
    destino = RAIZ / "dist" / NOME
    if not args.so_extras:
        cofre = RAIZ / "dist" / f".guardado-{NOME}"
        if cofre.exists():  # sobrou de um empacotamento interrompido: ninguém mexe sozinho
            print(f"{cofre} existe (sobra de um empacotamento interrompido). Confira e")
            print(f"devolva o que está lá para {destino} antes de empacotar de novo.")
            return 1
        try:
            guardados = guardar(destino, cofre)
            if guardados:
                print(f"Guardando {', '.join(guardados)} da pasta do executável durante o build.")
            rodar_pyinstaller()
        finally:
            devolver(cofre, destino)  # sempre, aconteça o que acontecer no meio
    elif not destino.exists():
        print(f"{destino} não existe: rode sem --so-extras primeiro.")
        return 1
    copiados = copiar_extras(destino)
    print(f"Copiados para {destino}: {', '.join(copiados)}.")
    erros = conferir(destino)
    if erros:
        for erro in erros:
            print(f"Problema no executável: {erro}")
        return 1
    print(f"Pronto: {destino} ({tamanho_mb(destino):.0f} MB).")
    print("Para jogar: xadrez-3d.exe (3D) ou xadrez.exe (terminal).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
