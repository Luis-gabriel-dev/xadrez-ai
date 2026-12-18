# Receita do PyInstaller: `python empacotar.py` roda isto e completa a pasta.
# Dois executáveis numa pasta só (dist/xadrez3d/), dividindo as bibliotecas:
#   xadrez.exe     o jogo no terminal (com console)
#   xadrez-3d.exe  o jogo em 3D (sem console)
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs, collect_submodules

PASTA = Path(SPECPATH)

# Dados do próprio pacote: lista de aberturas e prompts do tutor.
dados_xadrez3d = collect_data_files("xadrez3d")

# Panda3D e Ursina não têm hooks prontos. O Panda3D carrega plugins (OpenGL, janela,
# áudio OpenAL) pelo nome e lê o etc/Config.prc ao lado das próprias DLLs, então a pasta
# panda3d/ vai inteira, com a mesma estrutura. O Ursina traz modelos, fontes e shaders.
dados_3d = collect_data_files("panda3d") + collect_data_files("ursina")
binarios_3d = collect_dynamic_libs("panda3d")
ocultos_3d = collect_submodules("ursina") + collect_submodules("panda3d")

FORA = ["tkinter", "pytest", "ruff", "PyInstaller"]

terminal = Analysis(
    [str(PASTA / "entrada_xadrez.py")],
    datas=dados_xadrez3d,
    excludes=[*FORA, "ursina", "panda3d", "direct"],
)
jogo_3d = Analysis(
    [str(PASTA / "entrada_3d.py")],
    binaries=binarios_3d,
    datas=dados_xadrez3d + dados_3d,
    hiddenimports=ocultos_3d,
    excludes=FORA,
)

exe_terminal = EXE(
    PYZ(terminal.pure),
    terminal.scripts,
    exclude_binaries=True,
    name="xadrez",
    console=True,
)
exe_3d = EXE(
    PYZ(jogo_3d.pure),
    jogo_3d.scripts,
    exclude_binaries=True,
    name="xadrez-3d",
    console=False,
)
COLLECT(
    exe_terminal,
    terminal.binaries,
    terminal.datas,
    exe_3d,
    jogo_3d.binaries,
    jogo_3d.datas,
    name="xadrez3d",
)
