# Receita do PyInstaller: `python empacotar.py` roda isto e completa a pasta.
# Por enquanto um executável só (dist/xadrez3d/): xadrez.exe, o jogo no terminal (com
# console). A tela Godot entra no pacote numa tarefa da Fase 5b (docs/PLANO.md).
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

PASTA = Path(SPECPATH)

# Dados do próprio pacote: lista de aberturas e prompts do tutor.
dados_xadrez3d = collect_data_files("xadrez3d")

FORA = ["tkinter", "pytest", "ruff", "PyInstaller"]

terminal = Analysis(
    [str(PASTA / "entrada_xadrez.py")],
    datas=dados_xadrez3d,
    excludes=FORA,
)

exe_terminal = EXE(
    PYZ(terminal.pure),
    terminal.scripts,
    exclude_binaries=True,
    name="xadrez",
    console=True,
)
COLLECT(
    exe_terminal,
    terminal.binaries,
    terminal.datas,
    name="xadrez3d",
)
