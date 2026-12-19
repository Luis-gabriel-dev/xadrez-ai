"""O servidor montado pela linha de comando (as opções do xadrez-servidor e do xadrez-godot)."""

import argparse

import chess
import pytest

from xadrez3d.aplicacao.sessao import Sessao
from xadrez3d.servidor.rede import argumentos_do_jogo, montar_servidor
from xadrez3d.tutor import glossario


@pytest.fixture
def montar(tmp_path, monkeypatch):
    monkeypatch.setattr(Sessao, "aquecer_tutor", lambda self: None)  # sem carregar o Ollama
    abertos = []

    def montar(*opcoes):
        parser = argparse.ArgumentParser()
        argumentos_do_jogo(parser)
        args = parser.parse_args(["--dados", str(tmp_path), *opcoes])
        jogo, servidor = montar_servidor(args, parser)
        abertos.append(jogo)
        return servidor

    yield montar
    for jogo in abertos:
        jogo.fechar()


def test_exemplo_comeca_na_posicao_do_glossario(montar):
    verbete = glossario.buscar("en_passant")
    servidor = montar("--nivel", "1", "--exemplo", "en_passant")
    estado = servidor.estado()
    assert servidor.tela == "partida"  # com o nível, nem passa pela tela inicial
    assert estado["partida"]["fen"] == verbete.fen
    assert servidor.escolhas.iniciante
    assert servidor.escolhas.cor == chess.Board(verbete.fen).turn


def test_exemplo_sem_nivel_para_na_tela_inicial(montar):
    servidor = montar("--exemplo", "en_passant")
    assert servidor.tela == "inicial"
    assert servidor.escolhas.iniciante
    assert servidor.jogo.fen == glossario.buscar("en_passant").fen  # vale para a 1ª partida


def test_exemplo_desconhecido_lista_os_termos(montar, capsys):
    with pytest.raises(SystemExit):
        montar("--exemplo", "voar")
    assert "En passant" in capsys.readouterr().err
