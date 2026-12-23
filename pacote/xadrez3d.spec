# Receita do PyInstaller: `python empacotar.py` roda isto e completa a pasta (os extras e
# a tela Godot exportada). Dois executáveis numa pasta só (dist/xadrez3d/), dividindo as
# bibliotecas:
#   xadrez-godot.exe  o jogo em 3D: sobe o servidor e abre a tela (sem console)
#   xadrez.exe        o jogo no terminal (com console)
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

PASTA = Path(SPECPATH)

# Dados do próprio pacote: lista de aberturas e prompts do tutor.
dados_xadrez3d = collect_data_files("xadrez3d")

FORA = ["tkinter", "pytest", "ruff", "PyInstaller"]

# O ícone dos dois executáveis (e da tela exportada), gerado do godot/icone.svg pela
# godot/ferramentas/gerar_icone.gd.
ICONE = str(PASTA.parent / "godot" / "icone.ico")

terminal = Analysis(
    [str(PASTA / "entrada_xadrez.py")],
    datas=dados_xadrez3d,
    excludes=FORA,
)
tela = Analysis(
    [str(PASTA / "entrada_godot.py")],
    datas=dados_xadrez3d,
    excludes=FORA,
)

exe_terminal = EXE(
    PYZ(terminal.pure),
    terminal.scripts,
    exclude_binaries=True,
    name="xadrez",
    icon=ICONE,
    console=True,
)
exe_tela = EXE(
    PYZ(tela.pure),
    tela.scripts,
    exclude_binaries=True,
    name="xadrez-godot",
    icon=ICONE,
    console=False,
)
COLLECT(
    exe_terminal,
    exe_tela,
    terminal.binaries,
    terminal.datas,
    tela.binaries,
    tela.datas,
    name="xadrez3d",
)
