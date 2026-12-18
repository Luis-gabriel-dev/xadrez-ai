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


def projeto_falso(raiz: Path, *, stockfish: bool = True) -> Path:
    (raiz / "assets" / "sons").mkdir(parents=True)
    (raiz / "assets" / "sons" / "lance.wav").write_bytes(b"RIFF")
    (raiz / "config.toml").write_text("[dados]\n", encoding="utf-8")
    (raiz / "README.md").write_text("# xadrez\n", encoding="utf-8")
    if stockfish:
        (raiz / "tools" / "stockfish").mkdir(parents=True)
        (raiz / "tools" / "stockfish" / "stockfish.exe").write_bytes(b"MZ")
    (raiz / "data").mkdir()  # os dados desta máquina não vão
    (raiz / "config.local.toml").write_text("", encoding="utf-8")
    return raiz


def test_problemas(emp, tmp_path):
    assert emp.problemas(projeto_falso(tmp_path / "ok"), pyinstaller=False) == []
    erros = emp.problemas(projeto_falso(tmp_path / "sem", stockfish=False), pyinstaller=False)
    assert erros == ["falta tools/stockfish/stockfish.exe (o executável precisa dele)"]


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
    for arquivo in ("xadrez3d.spec", "entrada_xadrez.py", "entrada_3d.py"):
        assert (RAIZ / "pacote" / arquivo).exists()
