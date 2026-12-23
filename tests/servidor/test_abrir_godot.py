"""O `xadrez-godot` (servidor/abrir_godot.py): a mensagem sem a Godot, o comando que abre
a tela e o ciclo inteiro com uma "Godot" falsa em Python, que fala o protocolo."""

import argparse
import asyncio
import sys
import time
from pathlib import Path

import pytest

from xadrez3d.config import ConfigGodot, ConfigSons
from xadrez3d.servidor import abrir_godot
from xadrez3d.servidor.abrir_godot import (
    argumentos_da_tela,
    comando_da_godot,
    comando_de_importar,
    opcoes_da_tela,
    precisa_importar,
    problema_com_a_godot,
    rodar,
)

from .test_rede import criar_servidor

GODOT_FALSA = """
import json, sys, time
from websockets.sync.client import connect

porta, roteiro = sys.argv[1], sys.argv[2]
with connect(f"ws://127.0.0.1:{porta}") as ws:
    def proximo(condicao):
        while True:
            m = json.loads(ws.recv(timeout=10))
            if m["tipo"] == "estado" and condicao(m):
                return m
    proximo(lambda m: m["tela"] == "inicial")
    ws.send(json.dumps({"comando": "jogar"}))
    proximo(lambda m: m["tela"] == "partida")
    if roteiro == "sair":
        ws.send(json.dumps({"comando": "sair"}))
        time.sleep(60)  # uma tela que não fecha sozinha
# "fechar": sai do with, como a janela fechando
"""


@pytest.fixture
def godot_falsa(tmp_path) -> Path:
    arquivo = tmp_path / "godot_falsa.py"
    arquivo.write_text(GODOT_FALSA, encoding="utf-8")
    return arquivo


def test_mensagem_clara_sem_a_godot(tmp_path):
    projeto = tmp_path / "godot"
    projeto.mkdir()
    (projeto / "project.godot").write_text("", encoding="utf-8")
    godot = ConfigGodot(executavel=tmp_path / "nada" / "godot.exe", projeto=projeto)
    texto = problema_com_a_godot(godot)
    assert str(godot.executavel) in texto
    assert "config.local.toml" in texto and "[godot]" in texto
    assert "terminal: xadrez" in texto  # a saída que continua funcionando

    exe = tmp_path / "godot.exe"
    exe.write_bytes(b"")
    assert problema_com_a_godot(ConfigGodot(executavel=exe, projeto=projeto)) is None
    sem_projeto = ConfigGodot(executavel=exe, projeto=tmp_path / "outro")
    assert "project.godot" in problema_com_a_godot(sem_projeto)


def test_sem_a_godot_sai_antes_de_abrir_o_jogo(tmp_path, monkeypatch, capsys):
    """Nem o Stockfish nem os bancos abrem se a Godot não existe."""
    config = abrir_godot.carregar_config()
    falta = ConfigGodot(executavel=tmp_path / "godot.exe", projeto=config.godot.projeto)
    monkeypatch.setattr(
        abrir_godot, "carregar_config", lambda: type(config)(**{**vars(config), "godot": falta})
    )

    def nao_pode(*_):
        raise AssertionError("não devia montar o jogo")

    monkeypatch.setattr(abrir_godot, "montar_servidor", nao_pode)
    with pytest.raises(SystemExit) as saida:
        abrir_godot.main([])
    assert saida.value.code == 1
    assert "Não achei a Godot" in capsys.readouterr().err


def test_comando_da_godot():
    godot = ConfigGodot(executavel=Path("C:/g/godot.exe"), projeto=Path("C:/x/godot"))
    comando = comando_da_godot(godot, 50123, ConfigSons(ligado=True, volume=0.7))
    assert comando == [
        str(Path("C:/g/godot.exe")), "--path", str(Path("C:/x/godot")), "--",
        "--porta", "50123", "--volume=0.7",
    ]
    comando = comando_da_godot(
        godot, 1, ConfigSons(ligado=False, volume=1.0), extras=["--headless"]
    )
    # As opções da Godot vêm antes do "--"; as da cena, depois.
    assert comando.index("--headless") < comando.index("--") < comando.index("--sem-som")
    assert "--volume=1" in comando
    assert comando_de_importar(godot)[-1] == "--import"


def test_tela_exportada_abre_sozinha(tmp_path):
    """No executável, a tela exportada abre sem a Godot e sem o projeto, com os sons."""
    tela = tmp_path / "tela" / "xadrez3d-tela.exe"
    godot = ConfigGodot(executavel=tmp_path / "nada.exe", projeto=tmp_path / "nada", tela=tela)
    assert not abrir_godot.exportada(godot) and problema_com_a_godot(godot) is not None
    tela.parent.mkdir()
    tela.write_bytes(b"MZ")
    assert abrir_godot.exportada(godot) and problema_com_a_godot(godot) is None
    sons = tmp_path / "assets" / "sons"
    comando = comando_da_godot(
        godot, 9, ConfigSons(ligado=True, volume=1.0), ["--resolution", "800x600"], pasta_sons=sons
    )
    assert comando == [
        str(tela), "--resolution", "800x600", "--",
        f"--sons={sons.resolve().as_posix()}", "--porta", "9", "--volume=1",
    ]  # fmt: skip


def test_main_sem_console_guarda_a_saida_e_avisa(tmp_path):
    caixas = []

    def sem_godot(argv):
        print("Não achei a Godot em X.", file=sys.stderr)
        raise SystemExit(1)

    def rodar(principal):
        return abrir_godot.main_sem_console(
            [], pasta_log=tmp_path, caixa=caixas.append, principal=principal
        )

    assert rodar(sem_godot) == 1
    assert "Não achei a Godot em X." in (tmp_path / abrir_godot.ARQUIVO_LOG).read_text("utf-8")
    assert len(caixas) == 1 and "Não achei a Godot em X." in caixas[0]
    assert sys.stderr is not None and sys.stdout is not None  # voltaram

    def quebra(argv):
        raise RuntimeError("deu ruim")

    assert rodar(quebra) == 1
    assert "RuntimeError: deu ruim" in caixas[-1]

    def opcao_errada(argv):
        raise SystemExit("uso: xadrez-godot [--nivel N]")

    assert rodar(opcao_errada) == 1
    assert "uso: xadrez-godot" in caixas[-1]

    def joga(argv):
        print("Servidor em ws://127.0.0.1:5")

    assert rodar(joga) == 0
    assert len(caixas) == 3  # sem problema, sem caixa
    assert "Servidor em" in (tmp_path / abrir_godot.ARQUIVO_LOG).read_text("utf-8")


def _args_da_tela(*argv: str):
    parser = argparse.ArgumentParser()
    argumentos_da_tela(parser)
    return parser.parse_args(argv)


def test_captura_cliques_e_janela_vao_para_a_godot(tmp_path):
    godot = ConfigGodot(executavel=Path("C:/g/godot.exe"), projeto=Path("C:/x/godot"))
    args = _args_da_tela(
        "--captura", str(tmp_path / "tela.png"), "--cliques", "e2,e4,dica", "--janela", "1600X1000"
    )
    extras, cena = opcoes_da_tela(args)
    assert extras == ["--resolution", "1600x1000"]
    # O caminho vai inteiro: a Godot não roda na pasta de quem chamou.
    assert cena == [f"--captura={(tmp_path / 'tela.png').as_posix()}", "--cliques=e2,e4,dica"]
    comando = comando_da_godot(godot, 7, ConfigSons(ligado=True, volume=1.0), extras, cena)
    assert comando.index("--resolution") < comando.index("--") < comando.index(cena[0])
    assert opcoes_da_tela(_args_da_tela()) == ([], [])


@pytest.mark.parametrize("janela", ["1600", "axb", "100x100", "1280x800x2"])
def test_janela_invalida(janela):
    with pytest.raises(SystemExit):
        _args_da_tela("--janela", janela)


def test_cliques_sem_captura_e_erro(capsys):
    with pytest.raises(SystemExit):
        abrir_godot.main(["--cliques", "e2,e4"])
    assert "--cliques só vale com --captura" in capsys.readouterr().err


def test_precisa_importar_numa_copia_nova(tmp_path):
    assert precisa_importar(tmp_path)
    (tmp_path / ".godot").mkdir()
    (tmp_path / ".godot" / "global_script_class_cache.cfg").write_text("", encoding="utf-8")
    assert not precisa_importar(tmp_path)


def test_a_janela_fecha_e_o_servidor_termina(tmp_path, godot_falsa):
    servidor = criar_servidor(tmp_path)
    try:
        codigo = asyncio.run(
            rodar(servidor, lambda p: [sys.executable, str(godot_falsa), str(p), "fechar"])
        )
    finally:
        servidor.jogo.fechar()
    assert codigo == 0
    assert servidor.jogo.controlador is not None  # o "jogar" chegou


def test_a_godot_morre_sem_conectar_e_nada_fica_preso(tmp_path):
    servidor = criar_servidor(tmp_path)
    inicio = time.monotonic()
    try:
        codigo = asyncio.run(
            rodar(servidor, lambda p: [sys.executable, "-c", "raise SystemExit(3)"], espera_s=0.5)
        )
    finally:
        servidor.jogo.fechar()
    assert codigo == 3
    assert time.monotonic() - inicio < 10


def test_o_servidor_termina_e_a_godot_e_fechada(tmp_path, godot_falsa):
    """Depois do `sair`, uma tela que não fecha sozinha é fechada pelo xadrez-godot."""
    servidor = criar_servidor(tmp_path)
    inicio = time.monotonic()
    try:
        codigo = asyncio.run(
            rodar(
                servidor,
                lambda p: [sys.executable, str(godot_falsa), str(p), "sair"],
                espera_s=0.5,
            )
        )
    finally:
        servidor.jogo.fechar()
    assert codigo != 0  # fechada à força
    assert time.monotonic() - inicio < 20
