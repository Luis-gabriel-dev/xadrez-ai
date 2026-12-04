"""Testes do laço da partida com entrada simulada e um motor falso, rápido e previsível."""

import random

import chess
import chess.pgn

from xadrez3d.core.partida import MotivoFim
from xadrez3d.ui_terminal.jogo import JogoTerminal


class Roteiro:
    """Entrada simulada: devolve as linhas em ordem; acabou o roteiro, é EOF."""

    def __init__(self, *linhas: str) -> None:
        self.linhas = list(linhas)

    def __call__(self, _prompt: str) -> str:
        if not self.linhas:
            raise EOFError
        return self.linhas.pop(0)


def motor_roteirizado(*lances_uci: str):
    fila = [chess.Move.from_uci(u) for u in lances_uci]

    def escolher(tabuleiro: chess.Board, nivel: int, rng: random.Random) -> chess.Move:
        return fila.pop(0)

    return escolher


def criar_jogo(tmp_path, entrada, escolher, cor=chess.WHITE, fen=None):
    saida: list[str] = []
    jogo = JogoTerminal(
        nivel=1,
        cor_jogador=cor,
        pasta_partidas=tmp_path,
        entrada=entrada,
        saida=saida.append,
        escolher=escolher,
        rng=random.Random(0),
        fen=fen,
    )
    return jogo, saida


def test_partida_ate_o_mate_e_salva_pgn(tmp_path):
    # Mate do pastor: o jogador (brancas) dá mate, a IA joga lances roteirizados.
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("e4", "Bc4", "Qh5", "Qxf7#"),
        motor_roteirizado("e7e5", "b8c6", "g8f6"),
    )
    fim = jogo.rodar()
    assert fim.motivo == MotivoFim.XEQUE_MATE
    assert fim.vencedor == chess.WHITE
    assert "Vitória das brancas por xeque-mate." in saida
    with open(jogo.caminho_pgn, encoding="utf-8") as f:
        pgn = chess.pgn.read_game(f)
    assert pgn.headers["Result"] == "1-0"
    assert pgn.headers["NivelIA"] == "1"
    assert pgn.headers["Black"].startswith("IA")


def test_ia_comeca_quando_jogador_e_pretas(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path, Roteiro("e5", "sair"), motor_roteirizado("e2e4", "g1f3"), cor=chess.BLACK
    )
    jogo.rodar()
    assert [m.uci() for m in jogo.partida.lances] == ["e2e4", "e7e5", "g1f3"]
    assert "IA jogou e4" in saida


def test_entrada_invalida_nao_quebra_o_jogo(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path, Roteiro("xyz", "e5", "e4", "sair"), motor_roteirizado("e7e5")
    )
    jogo.rodar()
    assert [m.uci() for m in jogo.partida.lances] == ["e2e4", "e7e5"]
    assert any("Não entendi 'xyz'" in s for s in saida)
    assert any("e5 não" in s or "Não entendi 'e5'" in s for s in saida)


def test_desfazer_volta_lance_do_jogador_e_da_ia(tmp_path):
    jogo, _ = criar_jogo(
        tmp_path,
        Roteiro("e4", "desfazer", "d4", "sair"),
        motor_roteirizado("e7e5", "d7d5"),
    )
    jogo.rodar()
    assert [m.uci() for m in jogo.partida.lances] == ["d2d4", "d7d5"]


def test_desfazer_sem_lance_do_jogador(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path, Roteiro("desfazer", "sair"), motor_roteirizado("e2e4"), cor=chess.BLACK
    )
    jogo.rodar()
    assert "Não há lance seu para desfazer." in saida
    assert [m.uci() for m in jogo.partida.lances] == ["e2e4"]


def test_comando_lances_lista_os_legais(tmp_path):
    jogo, saida = criar_jogo(tmp_path, Roteiro("lances", "sair"), motor_roteirizado())
    jogo.rodar()
    assert any(s.startswith("Lances legais (20)") for s in saida)


def test_sair_sem_lances_nao_salva(tmp_path):
    jogo, saida = criar_jogo(tmp_path, Roteiro("sair"), motor_roteirizado())
    assert jogo.rodar() is None
    assert jogo.caminho_pgn is None
    assert "Partida encerrada pelo jogador." in saida


def test_eof_encerra_e_salva_partida_em_andamento(tmp_path):
    jogo, _ = criar_jogo(tmp_path, Roteiro("e4"), motor_roteirizado("e7e5"))
    assert jogo.rodar() is None
    with open(jogo.caminho_pgn, encoding="utf-8") as f:
        assert chess.pgn.read_game(f).headers["Result"] == "*"


def test_partida_completa_contra_o_motor_de_verdade(tmp_path):
    # Jogador "burro" que sempre joga o primeiro lance da lista contra a IA nível 1.
    # Prova que o laço chega ao fim sem travar.
    class PrimeiroLegal:
        def __init__(self) -> None:
            self.jogo: JogoTerminal | None = None

        def __call__(self, _prompt: str) -> str:
            t = self.jogo.partida.tabuleiro
            return sorted(m.uci() for m in t.legal_moves)[0]

    entrada = PrimeiroLegal()
    from xadrez3d.engine.motor import escolher_lance

    jogo, _ = criar_jogo(tmp_path, entrada, escolher_lance)
    entrada.jogo = jogo
    fim = jogo.rodar()
    assert fim is not None
    assert jogo.caminho_pgn.exists()
