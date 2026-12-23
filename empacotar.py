"""Monta o executável do jogo: `python empacotar.py` cria `dist/xadrez3d/`.

A pasta fica pronta para copiar para outro computador com Windows, sem instalar Python:

    dist/xadrez3d/
        xadrez-godot.exe      o jogo em 3D (sem console; a saída vai para
                              data/xadrez-godot.log)
        xadrez.exe            o jogo no terminal
        tela/                 a tela Godot exportada (xadrez3d-tela.exe, com tudo dentro)
        config.toml           a mesma configuração do projeto (um config.local.toml ao lado
                              muda só aquela máquina)
        assets/               sons
        tools/stockfish/      o Stockfish, com a licença dele
        data/                 criada no primeiro jogo: memória, lições e partidas
        _internal/            Python e as bibliotecas

O Ollama não vai junto: sem ele, o jogo funciona sem os textos do tutor.
Precisa do PyInstaller no venv (`pip install -e ".[empacotar]"`), da Godot em tools/godot
e do modelo de exportação para Windows da mesma versão (ver `MODELO_TELA`).
"""

from __future__ import annotations

import argparse
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
NOME = "xadrez3d"
RECEITA = RAIZ / "pacote" / "xadrez3d.spec"

EXTRAS = (
    # (origem na raiz do projeto, destino na pasta do executável, obrigatório)
    ("config.toml", "config.toml", True),
    ("README.md", "README.md", True),
    ("assets/sons", "assets/sons", True),
    ("tools/stockfish/stockfish.exe", "tools/stockfish/stockfish.exe", True),
    ("tools/stockfish/Copying.txt", "tools/stockfish/Copying.txt", False),
)
"""O que vai ao lado do executável. `data/` e `config.local.toml` do projeto ficam de
fora: são desta máquina."""

GODOT = Path("tools/godot/Godot_v4.8-stable_win64_console.exe")
"""A Godot que exporta a tela (a versão de console, que escreve o andamento)."""
MODELO_TELA = Path("tools/godot/modelos/windows_release_x86_64.exe")
"""O modelo de exportação para Windows da Godot 4.8 (o executável que vira a tela). Vem
do arquivo oficial de modelos (Godot_v4.8-stable_export_templates.tpz, um zip), onde
está em templates/windows_release_x86_64.exe."""
PROJETO_TELA = Path("godot")
TELA = Path("tela/xadrez3d-tela.exe")
"""Onde a tela exportada fica na pasta do executável (o mesmo `[godot] tela` do config)."""
FORA_DA_TELA = ("addons", "testes", "ferramentas", ".godot")
"""O que fica fora da cópia do projeto exportada: o plugin do MCP (com o autoload dele),
os testes, as ferramentas e o cache do editor (a cópia é importada do zero)."""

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
    if not (raiz / GODOT).is_file():
        erros.append(f"falta a Godot em {GODOT.as_posix()} (ela exporta a tela)")
    if not (raiz / MODELO_TELA).is_file():
        erros.append(
            f"falta o modelo de exportação em {MODELO_TELA.as_posix()}: tire o "
            "templates/windows_release_x86_64.exe do Godot_v4.8-stable_export_templates.tpz "
            "(https://godotengine.org/download/archive/4.8-stable)"
        )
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


def limpar_project_godot(texto: str) -> str:
    """O project.godot da tela exportada: sem os autoloads e plugins de `addons/` (o MCP
    godot-ai, que só serve no editor). Uma seção que fica vazia sai inteira."""
    secoes: list[tuple[str, list[str]]] = [("", [])]  # (nome, linhas), o começo sem nome
    for linha in texto.splitlines():
        if linha.startswith("[") and linha.rstrip().endswith("]"):
            secoes.append((linha.strip()[1:-1], [linha]))
        else:
            secoes[-1][1].append(linha)
    saida: list[str] = []
    for nome, linhas in secoes:
        if nome == "editor_plugins":
            continue
        if nome == "autoload":
            linhas = [linha for linha in linhas if "res://addons/" not in linha]
            if not any("=" in linha for linha in linhas):
                continue
        saida += linhas
    return "\n".join(saida) + "\n"


def predefinicao_de_exportacao(modelo: Path) -> str:
    """O export_presets.cfg da cópia: Windows, com o modelo de `modelo` e a tela inteira
    dentro do executável (embed_pck)."""
    return f"""[preset.0]

name="Windows"
platform="Windows Desktop"
runnable=true
dedicated_server=false
custom_features=""
export_filter="all_resources"
include_filter=""
exclude_filter=""
export_path=""

[preset.0.options]

custom_template/debug=""
custom_template/release="{modelo.resolve().as_posix()}"
debug/export_console_wrapper=0
binary_format/embed_pck=true
binary_format/architecture="x86_64"
application/modify_resources=true
application/icon="res://icone.ico"
application/product_name="Xadrez 3D"
application/file_description="Xadrez 3D: a tela do jogo"
"""


def preparar_projeto_da_tela(origem: Path, copia: Path, modelo: Path) -> None:
    """Copia o projeto Godot para `copia`, sem `FORA_DA_TELA`, com o project.godot limpo e
    a predefinição de exportação."""
    if copia.exists():
        shutil.rmtree(copia)
    shutil.copytree(origem, copia, ignore=shutil.ignore_patterns(*FORA_DA_TELA))
    projeto = copia / "project.godot"
    projeto.write_text(limpar_project_godot(projeto.read_text(encoding="utf-8")), encoding="utf-8")
    (copia / "export_presets.cfg").write_text(predefinicao_de_exportacao(modelo), encoding="utf-8")


def exportar_tela(destino: Path, raiz: Path = RAIZ) -> Path:
    """Exporta a tela Godot para `destino/TELA`: copia o projeto (sem o MCP), importa a
    cópia e exporta com o modelo de Windows. Devolve o executável da tela."""
    godot = raiz / GODOT
    (raiz / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="tela-", dir=raiz / "build") as pasta:
        copia = Path(pasta) / "godot"
        preparar_projeto_da_tela(raiz / PROJETO_TELA, copia, raiz / MODELO_TELA)
        base = [str(godot), "--headless", "--path", str(copia)]
        subprocess.run([*base, "--import"], check=True, capture_output=True, timeout=900)
        saida = destino / TELA
        saida.parent.mkdir(parents=True, exist_ok=True)
        r = subprocess.run(
            [*base, "--export-release", "Windows", str(saida)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=900,
        )
        if r.returncode != 0 or not saida.is_file():
            raise RuntimeError(f"a Godot não exportou a tela: {(r.stderr or r.stdout)[-1500:]}")
    return saida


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
    """Roda o que foi empacotado e devolve os problemas encontrados: o `xadrez.exe` num
    comando que não joga (lista os perfis) e o `xadrez-godot.exe` de verdade, numa partida
    que abre a tela, tira uma captura e fecha (com os dados numa pasta temporária)."""
    faltam = [nome for nome in ("xadrez.exe", "xadrez-godot.exe") if not (destino / nome).exists()]
    if not (destino / TELA).exists():
        faltam.append(TELA.as_posix())
    if faltam:
        return [f"não foi criado: {nome}" for nome in faltam]
    erros = []
    r = subprocess.run(
        [str(destino / "xadrez.exe"), "--perfis"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=120,
    )
    if r.returncode != 0 or "Perfis" not in r.stdout:
        saida = (r.stderr or r.stdout)[-500:]
        erros.append(f"xadrez.exe --perfis falhou ({r.returncode}): {saida}")
    with tempfile.TemporaryDirectory(prefix="conferir-") as pasta:
        captura = Path(pasta) / "tela.png"
        comando = [
            str(destino / "xadrez-godot.exe"), "--dados", str(Path(pasta) / "dados"),
            "--nivel", "1", "--cor", "brancas", "--captura", str(captura), "--cliques", "e2,e4",
        ]  # fmt: skip
        r = subprocess.run(comando, timeout=300)
        if r.returncode != 0 or not captura.is_file():
            log = destino / "data" / "xadrez-godot.log"
            texto = log.read_text(encoding="utf-8")[-800:] if log.is_file() else ""
            erros.append(f"xadrez-godot.exe não abriu a tela ({r.returncode}): {texto}")
    return erros


def tamanho_mb(pasta: Path) -> float:
    return sum(f.stat().st_size for f in pasta.rglob("*") if f.is_file()) / 1e6


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Monta dist/xadrez3d/ com o PyInstaller.")
    parser.add_argument(
        "--so-extras",
        action="store_true",
        help="não roda o PyInstaller; só copia config, assets e Stockfish e exporta a tela",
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
    print("Exportando a tela Godot (importa o projeto do zero; leva um minuto)...", flush=True)
    print(f"Tela exportada: {exportar_tela(destino).relative_to(destino).as_posix()}.")
    erros = conferir(destino)
    if erros:
        for erro in erros:
            print(f"Problema no executável: {erro}")
        return 1
    print(f"Pronto: {destino} ({tamanho_mb(destino):.0f} MB).")
    print("Para jogar: xadrez-godot.exe (3D) ou xadrez.exe (terminal).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
