import chess
import pytest

from xadrez3d.aplicacao.progresso import (
    PontoProgresso,
    dados_do_progresso,
    frase_da_tendencia,
    grafico_barras,
    linhas_progresso,
)
from xadrez3d.memory.banco import Memoria


def _partida(m: Memoria, *, graves: int, lances: int = 40, modo: str = "aprende", nivel=1):
    pid = m.registrar_partida(
        pgn="*", resultado="0-1", nivel=nivel, modo=modo, cor_ia=chess.BLACK, data="2026-12-10"
    )
    m.registrar_estatisticas(
        pid,
        lances_ia=lances,
        erros_graves=graves,
        erros_graves_repetidos=0,
        perda_media_cp=50.0,
    )
    return pid


@pytest.fixture
def memoria():
    with Memoria(":memory:") as m:
        yield m


def test_sem_partidas(memoria):
    assert linhas_progresso(memoria) == [
        "Nenhuma partida analisada ainda: jogue uma partida para ver o progresso da IA."
    ]


def test_relatorio_completo(memoria):
    for graves in (4, 4, 2, 0):
        ultima = _partida(memoria, graves=graves)
    _partida(memoria, graves=1, modo="fixo", nivel=3)
    memoria.registrar_progressao(
        nivel=2, ajustes={}, motivo="Subiu para o nível 2: poucos erros.", partida_id=ultima
    )
    memoria.registrar_licao(tipo="peca_pendurada", texto="Eu deixo peças soltas.", erro_ids=[])

    linhas = linhas_progresso(memoria)
    texto = "\n".join(linhas)
    assert "últimas 5 de 5 partidas" in texto
    barras = [linha for linha in linhas if "2026-12-10" in linha]
    assert len(barras) == 5
    assert barras[0].count("█") == 30  # a maior taxa ocupa a largura toda
    assert barras[2].count("█") == 15  # metade dos erros, metade da barra
    assert barras[3].count("█") == 0
    assert " A1 " in barras[0] and "  3 " in barras[4]  # IA que aprende x nível fixo
    assert "Tendência: 10,0 na primeira metade das partidas, 2,5 na segunda" in texto
    assert "a IA está errando menos" in texto
    assert "IA que aprende: hoje no nível 2 (Casual)." in texto
    assert "nível 2: Subiu para o nível 2: poucos erros." in texto
    assert '(peça pendurada): "Eu deixo peças soltas."' in texto


def test_ascii_usa_cerquilha(memoria):
    _partida(memoria, graves=2)
    linhas = linhas_progresso(memoria, ascii=True)
    assert any("#" * 30 in linha for linha in linhas)
    assert not any("█" in linha for linha in linhas)


def test_um_erro_grave_nunca_some_do_grafico():
    pontos = [
        PontoProgresso(1, "2026-12-10", "fixo", 1, "*", 10, 9, 0),
        PontoProgresso(2, "2026-12-10", "fixo", 1, "*", 200, 1, 0),
    ]
    barras = grafico_barras(pontos)
    assert barras[1].count("█") == 1


def test_tendencia_precisa_de_quatro_partidas(memoria):
    for _ in range(3):
        _partida(memoria, graves=1)
    assert dados_do_progresso(memoria).tendencia() is None
    assert "Tendência" not in "\n".join(linhas_progresso(memoria))
    _partida(memoria, graves=1)
    assert dados_do_progresso(memoria).tendencia() == (2.5, 2.5)


def test_partida_sem_lances_da_ia_nao_divide_por_zero():
    assert PontoProgresso(1, "x", "fixo", 1, "*", 0, 0, 0).por_100 == 0.0


def test_main_progresso(tmp_path, monkeypatch, capsys):
    from dataclasses import replace

    from xadrez3d import config as modulo_config
    from xadrez3d.tutor import Tutor
    from xadrez3d.ui_terminal import jogo as modulo_jogo

    config = replace(modulo_config.carregar_config(), pasta_dados=tmp_path)
    monkeypatch.setattr(modulo_jogo, "carregar_config", lambda: config)
    monkeypatch.setattr(modulo_jogo, "tutor_da_config", lambda c, m=None: Tutor(None))
    with Memoria(config.caminho_banco) as m:
        _partida(m, graves=3)
    modulo_jogo.main(["--progresso", "--ascii"])
    saida = capsys.readouterr().out
    assert "Erros graves da IA por 100 lances dela" in saida and "#" * 30 in saida


@pytest.mark.parametrize(
    "antes,depois,frase",
    [
        (4.0, 2.0, "a IA está errando menos"),
        (2.0, 4.0, "a IA está errando mais (talvez os níveis jogados tenham mudado)"),
        (3.0, 3.0, "sem mudança"),
    ],
)
def test_frase_da_tendencia(antes, depois, frase):
    assert frase_da_tendencia(antes, depois) == frase
