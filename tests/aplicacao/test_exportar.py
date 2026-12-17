import io
from urllib.parse import unquote

import chess
import chess.pgn
import pytest

from xadrez3d.aplicacao.exportar import (
    LIMITE_LICHESS,
    URL_LICHESS,
    exportar,
    linhas_partidas,
    nome_da_abertura_no_pgn,
    url_da_partida,
    url_lichess,
)
from xadrez3d.core.partida import Partida
from xadrez3d.memory.banco import Memoria

PASTOR = "e4 e5 Bc4 Nc6 Qh5 Nf6 Qxf7#"


def _pgn(sans: str, fen: str | None = None) -> str:
    p = Partida(fen, brancas="Ana", pretas="IA")
    for san in sans.split():
        p.fazer_lance(p.tabuleiro.parse_san(san))
    return p.pgn()


def _caminho(url: str) -> str:
    return unquote(url.removeprefix(URL_LICHESS).split("?")[0])


@pytest.fixture
def memoria():
    with Memoria(":memory:") as m:
        yield m


def _gravar(m: Memoria, sans: str, *, cor_ia=chess.BLACK, resultado="*") -> int:
    return m.registrar_partida(
        pgn=_pgn(sans), resultado=resultado, nivel=2, modo="fixo", cor_ia=cor_ia
    )


def test_url_lichess_so_com_os_lances_e_sem_sinais_de_xeque():
    url, completa = url_lichess(_pgn(PASTOR), chess.WHITE)
    assert completa and url.startswith(URL_LICHESS) and url.endswith("?color=white")
    caminho = _caminho(url)
    assert caminho == "1. e4 e5 2. Bc4 Nc6 3. Qh5 Nf6 4. Qxf7"
    assert "Ana" not in caminho  # nada de nomes
    assert "+" not in url.split("?")[0] and " " not in url  # espaços codificados


def test_url_lichess_do_lado_das_pretas():
    url, _ = url_lichess(_pgn("e4 e5"), chess.BLACK)
    assert url.endswith("?color=black")


def test_url_lichess_com_posicao_inicial_e_pretas_comecando():
    fen = "4k3/8/8/8/8/8/4P3/4K3 b - - 0 1"
    url, _ = url_lichess(_pgn("Kd7 e4", fen))
    caminho = _caminho(url)
    assert caminho.startswith(f'[FEN "{fen}"]\n[SetUp "1"]\n\n')
    assert caminho.endswith("1... Kd7 2. e4")


def test_partida_longa_e_cortada_em_lances_inteiros():
    p = Partida()
    for _ in range(300):  # vaivém de cavalos (1200 meios-lances) até passar do limite da URL
        for san in ("Nf3", "Nf6", "Ng1", "Ng8"):
            p._tabuleiro.push_san(san)  # direto no tabuleiro: sem o fim por repetição
    url, completa = url_lichess(p.pgn())
    assert not completa
    assert len(url.removeprefix(URL_LICHESS).split("?")[0]) <= LIMITE_LICHESS
    assert _caminho(url).split()[-1] in {"Nf3", "Nf6", "Ng1", "Ng8"}


def test_nome_da_abertura_no_pgn():
    assert nome_da_abertura_no_pgn(_pgn("e4 c5")) == "Defesa Siciliana"
    sem_cabecalho = "1. d4 d5 2. c4 *"
    assert nome_da_abertura_no_pgn(sem_cabecalho) == "Gambito da Dama"
    assert nome_da_abertura_no_pgn("1. a3 *") is None


def test_partidas_do_banco(memoria):
    assert memoria.partidas() == [] and memoria.partida(1) is None
    pid = _gravar(memoria, "e4 c5", cor_ia=chess.WHITE, resultado="0-1")
    p = memoria.partida(pid)
    assert p.cor_ia == chess.WHITE and p.resultado == "0-1" and "1. e4 c5" in p.pgn
    assert [x.id for x in memoria.partidas()] == [pid]


def test_linhas_partidas(memoria):
    assert linhas_partidas(memoria) == ["Nenhuma partida gravada ainda."]
    _gravar(memoria, PASTOR, resultado="1-0")
    _gravar(memoria, "e4", cor_ia=chess.WHITE, resultado="1-0")
    _gravar(memoria, "d4 d5", resultado="1/2-1/2")
    linhas = linhas_partidas(memoria)
    assert "vitória" in linhas[1] and "de brancas" in linhas[1] and "4 lances" in linhas[1]
    assert "derrota" in linhas[2] and "de pretas" in linhas[2] and "1 lance," in linhas[2]
    assert "empate" in linhas[3] and "Jogo Fechado" in linhas[3]


def test_exportar_todas_e_uma(memoria, tmp_path):
    a = _gravar(memoria, PASTOR)
    _gravar(memoria, "d4 d5")
    destino = tmp_path / "saida" / "todas.pgn"
    assert exportar(memoria, destino) == 2
    with open(destino, encoding="utf-8") as f:
        jogos = [chess.pgn.read_game(f), chess.pgn.read_game(f), chess.pgn.read_game(f)]
    assert jogos[2] is None
    assert jogos[0].end().board().is_checkmate() and jogos[1].headers["Opening"] == "Jogo Fechado"

    assert exportar(memoria, tmp_path / "uma.pgn", a) == 1
    jogo = chess.pgn.read_game(io.StringIO((tmp_path / "uma.pgn").read_text(encoding="utf-8")))
    assert jogo.headers["White"] == "Ana"


def test_exportar_sem_partidas_ou_partida_que_nao_existe(memoria, tmp_path):
    with pytest.raises(ValueError, match="não há partidas"):
        exportar(memoria, tmp_path / "x.pgn")
    _gravar(memoria, "e4")
    with pytest.raises(ValueError, match="partida 9"):
        exportar(memoria, tmp_path / "x.pgn", 9)


def test_url_da_partida(memoria):
    with pytest.raises(ValueError):
        url_da_partida(memoria)
    primeira = _gravar(memoria, "e4 e5")
    _gravar(memoria, "d4", cor_ia=chess.WHITE)
    url, _ = url_da_partida(memoria)  # a última, jogada de pretas
    assert _caminho(url) == "1. d4" and url.endswith("?color=black")
    url, _ = url_da_partida(memoria, primeira)
    assert _caminho(url) == "1. e4 e5" and url.endswith("?color=white")
    with pytest.raises(ValueError):
        url_da_partida(memoria, 99)


def test_main_partidas_exportar_lichess(tmp_path, monkeypatch, capsys):
    from dataclasses import replace

    from xadrez3d import config as modulo_config
    from xadrez3d.tutor import Tutor
    from xadrez3d.ui_terminal import jogo as modulo_jogo

    config = replace(modulo_config.carregar_config(), pasta_dados=tmp_path)
    monkeypatch.setattr(modulo_jogo, "carregar_config", lambda: config)
    monkeypatch.setattr(modulo_jogo, "tutor_da_config", lambda c, m=None: Tutor(None))
    abertas: list[str] = []
    monkeypatch.setattr(modulo_jogo, "abrir_navegador", abertas.append)

    modulo_jogo.main(["--lichess"])
    assert "Não deu para abrir no Lichess: não há partidas gravadas." in capsys.readouterr().out
    with Memoria(config.caminho_banco) as m:
        _gravar(m, PASTOR, resultado="1-0")

    modulo_jogo.main(["--partidas"])
    assert "vitória" in capsys.readouterr().out
    destino = tmp_path / "exportadas.pgn"
    modulo_jogo.main(["--exportar", str(destino)])
    assert "1 partida(s) exportada(s)" in capsys.readouterr().out and destino.exists()
    modulo_jogo.main(["--exportar", str(destino), "--partida", "5"])
    assert "Nada exportado: a partida 5 não existe." in capsys.readouterr().out
    modulo_jogo.main(["--lichess", "1"])
    assert len(abertas) == 1 and abertas[0].startswith(URL_LICHESS)
    assert "Abrindo no navegador" in capsys.readouterr().out
