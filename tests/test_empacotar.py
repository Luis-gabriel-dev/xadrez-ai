"""O script `empacotar.py` (na raiz) sem rodar o PyInstaller, e a raiz no executável."""

import importlib.util
import sys
from pathlib import Path

import pytest

from xadrez3d import config as modulo_config

RAIZ = modulo_config.RAIZ_PROJETO


def carregar_empacotar():
    spec = importlib.util.spec_from_file_location("empacotar", RAIZ / "empacotar.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


@pytest.fixture
def emp():
    return carregar_empacotar()


def projeto_falso(raiz: Path, *, stockfish: bool = True, godot: bool = True) -> Path:
    (raiz / "assets" / "sons").mkdir(parents=True)
    (raiz / "assets" / "sons" / "lance.wav").write_bytes(b"RIFF")
    (raiz / "config.toml").write_text("[dados]\n", encoding="utf-8")
    (raiz / "README.md").write_text("# xadrez\n", encoding="utf-8")
    if stockfish:
        (raiz / "tools" / "stockfish").mkdir(parents=True)
        (raiz / "tools" / "stockfish" / "stockfish.exe").write_bytes(b"MZ")
    if godot:
        emp = carregar_empacotar()
        for exe in (emp.GODOT, emp.MODELO_TELA):
            (raiz / exe).parent.mkdir(parents=True, exist_ok=True)
            (raiz / exe).write_bytes(b"MZ")
    (raiz / "data").mkdir()  # os dados desta máquina não vão
    (raiz / "config.local.toml").write_text("", encoding="utf-8")
    return raiz


def test_problemas(emp, tmp_path):
    assert emp.problemas(projeto_falso(tmp_path / "ok"), pyinstaller=False) == []
    erros = emp.problemas(projeto_falso(tmp_path / "sem", stockfish=False), pyinstaller=False)
    assert erros == ["falta tools/stockfish/stockfish.exe (o executável precisa dele)"]
    erros = emp.problemas(projeto_falso(tmp_path / "sem_godot", godot=False), pyinstaller=False)
    assert len(erros) == 2
    assert "falta a Godot" in erros[0]
    assert "modelo de exportação" in erros[1] and "export_templates.tpz" in erros[1]


def test_copiar_extras_sem_os_dados_da_maquina(emp, tmp_path):
    raiz = projeto_falso(tmp_path / "projeto")
    destino = tmp_path / "dist"
    copiados = emp.copiar_extras(destino, raiz)
    assert copiados == ["config.toml", "README.md", "assets/sons", "tools/stockfish/stockfish.exe"]
    assert (destino / "assets" / "sons" / "lance.wav").exists()
    assert not (destino / "data").exists() and not (destino / "config.local.toml").exists()


def test_guardar_e_devolver_os_dados_de_quem_jogou(emp, tmp_path):
    destino, cofre = tmp_path / "dist" / "xadrez3d", tmp_path / "dist" / ".guardado"
    (destino / "data" / "partidas").mkdir(parents=True)
    (destino / "data" / "xadrez.db").write_bytes(b"memoria")
    (destino / "config.local.toml").write_text("[sons]\nligado = false\n", encoding="utf-8")
    (destino / "xadrez.exe").write_bytes(b"velho")
    assert emp.guardar(destino, cofre) == ["data", "config.local.toml"]
    import shutil

    shutil.rmtree(destino)  # o que o PyInstaller faz
    emp.devolver(cofre, destino)
    assert (destino / "data" / "xadrez.db").read_bytes() == b"memoria"
    assert (destino / "config.local.toml").exists() and not cofre.exists()


def test_devolver_nao_sobrescreve(emp, tmp_path):
    destino, cofre = tmp_path / "d", tmp_path / "c"
    (cofre / "data").mkdir(parents=True)
    (destino / "data").mkdir(parents=True)
    with pytest.raises(FileExistsError):
        emp.devolver(cofre, destino)
    assert (cofre / "data").exists()


def test_raiz_no_executavel(monkeypatch, tmp_path):
    exe = tmp_path / "xadrez3d" / "xadrez.exe"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", str(exe))
    assert modulo_config.raiz_do_projeto() == exe.parent.resolve()
    monkeypatch.setattr(sys, "frozen", False)
    assert modulo_config.raiz_do_projeto() == RAIZ


def test_receita_e_entradas_existem():
    for arquivo in ("xadrez3d.spec", "entrada_xadrez.py", "entrada_godot.py"):
        assert (RAIZ / "pacote" / arquivo).exists()
    receita = (RAIZ / "pacote" / "xadrez3d.spec").read_text(encoding="utf-8")
    assert 'name="xadrez-godot"' in receita and "console=False" in receita


def test_icone_dos_executaveis(emp):
    receita = (RAIZ / "pacote" / "xadrez3d.spec").read_text(encoding="utf-8")
    assert 'ICONE = str(PASTA.parent / "godot" / "icone.ico")' in receita
    assert receita.count("icon=ICONE") == 2
    ico = (RAIZ / "godot" / "icone.ico").read_bytes()
    assert ico[:4] == bytes([0, 0, 1, 0])
    quantos = int.from_bytes(ico[4:6], "little")
    lados = {ico[6 + 16 * i] or 256 for i in range(quantos)}
    assert {16, 32, 48, 256} <= lados
    predefinicao = emp.predefinicao_de_exportacao(Path("modelo.exe"))
    assert "application/modify_resources=true" in predefinicao
    assert 'application/icon="res://icone.ico"' in predefinicao
    projeto = (RAIZ / "godot" / "project.godot").read_text(encoding="utf-8")
    assert 'config/icon="res://icone.svg"' in projeto


PROJECT_GODOT = """config_version=5

[application]

config/name="xadrez3d"

[autoload]

_mcp_game_helper="*res://addons/godot_ai/runtime/game_helper.gd"

[display]

window/size/viewport_width=1280

[editor_plugins]

enabled=PackedStringArray("res://addons/godot_ai/plugin.cfg")

[rendering]

anti_aliasing/quality/msaa_3d=2
"""


def test_project_godot_da_tela_sem_o_mcp(emp):
    limpo = emp.limpar_project_godot(PROJECT_GODOT)
    assert "addons" not in limpo and "[autoload]" not in limpo
    assert "[editor_plugins]" not in limpo
    for resto in ('config/name="xadrez3d"', "viewport_width=1280", "msaa_3d=2", "[rendering]"):
        assert resto in limpo
    # Um autoload do próprio jogo continua.
    outro = PROJECT_GODOT.replace("[display]", 'Meu="*res://scripts/meu.gd"\n\n[display]')
    limpo = emp.limpar_project_godot(outro)
    assert "[autoload]" in limpo and "res://scripts/meu.gd" in limpo and "addons" not in limpo


def test_projeto_da_tela_preparado(emp, tmp_path):
    origem = tmp_path / "godot"
    for pasta in ("cenas", "addons/godot_ai", "testes", "ferramentas", ".godot"):
        (origem / pasta).mkdir(parents=True)
        (origem / pasta / "x.txt").write_text("", encoding="utf-8")
    (origem / "project.godot").write_text(PROJECT_GODOT, encoding="utf-8")
    copia, modelo = tmp_path / "copia", tmp_path / "modelos" / "windows_release_x86_64.exe"
    emp.preparar_projeto_da_tela(origem, copia, modelo)
    assert sorted(p.name for p in copia.iterdir()) == [
        "cenas", "export_presets.cfg", "project.godot",
    ]  # fmt: skip
    assert "addons" not in (copia / "project.godot").read_text(encoding="utf-8")
    preset = (copia / "export_presets.cfg").read_text(encoding="utf-8")
    assert f'custom_template/release="{modelo.resolve().as_posix()}"' in preset
    assert 'platform="Windows Desktop"' in preset and "binary_format/embed_pck=true" in preset
    assert (origem / "addons" / "godot_ai" / "x.txt").exists()  # o original não muda
