"""Ponto de entrada do `xadrez-godot.exe` (a tela 3D), para o PyInstaller. Ele não tem
console: a saída vai para data/xadrez-godot.log e um problema aparece numa caixa."""

import sys

from xadrez3d.servidor.abrir_godot import main_sem_console

sys.exit(main_sem_console())
