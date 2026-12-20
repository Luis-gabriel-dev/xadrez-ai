import chess
import chess.pgn

from xadrez3d.aplicacao.replay import (
    DERROTA,
    EMPATE,
    INCOMPLETA,
    VITORIA,
    desfecho,
    lista_de_replays,
    replay_da_gravada,
    replay_do_tabuleiro,
)
from xadrez3d.core.aberturas import nome_da_abertura
from xadrez3d.core.partida import Partida
from xadrez3d.memory.banco import PartidaGravada


def _jogar(*sans: str, fen: str | None = None) -> Partida:
    p = Partida(fen=fen) if fen else Partida()
    for san in sans:
        p.fazer_lance(p.tabuleiro.parse_san(san))
    return p


def _gravada(partida: Partida, pid=1, cor_ia=chess.BLACK, favorita=False, **extra):
    fim = partida.fim()
    return PartidaGravada(
        id=pid,
        data=extra.get("data", "2026-12-19T14:32:05"),
        resultado=extra.get("resultado", fim.resultado if fim else "*"),
        nivel=2,
        modo="fixo",
        cor_ia=cor_ia,
        pgn=partida.pgn(),
        favorita=favorita,
    )


def test_desfecho_do_ponto_de_vista_de_quem_jogou():
    assert desfecho("1-0", chess.WHITE) == VITORIA
    assert desfecho("1-0", chess.BLACK) == DERROTA
    assert desfecho("0-1", chess.BLACK) == VITORIA
    assert desfecho("1/2-1/2", chess.WHITE) == EMPATE
    assert desfecho("*", chess.WHITE) == INCOMPLETA


def test_quadros_vao_da_posicao_inicial_ate_a_final():
    p = _jogar("f3", "e5", "g4", "Qh4#")  # mate do louco
    r = replay_do_tabuleiro(p.tabuleiro, chess.WHITE, resultado="0-1", motivo="xeque-mate")
    quadros = r.quadros()
    assert len(quadros) == 5
    assert quadros[0].lance is None and quadros[0].antes is None
    assert quadros[0].tabuleiro.fen() == chess.STARTING_FEN
    assert quadros[-1].tabuleiro.is_checkmate()
    assert quadros[-1].lance == chess.Move.from_uci("d8h4")
    assert quadros[-1].antes.san(quadros[-1].lance) == "Qh4#"
    assert r.historico() == ["1. f3 e5", "2. g4 Qh4#"]
    assert r.desfecho == DERROTA


def test_replay_da_gravada_le_o_pgn_e_os_dados():
    p = _jogar("e4", "e5", "Nf3", "Nc6", "Bc4")
    r = replay_da_gravada(_gravada(p, pid=7, cor_ia=chess.WHITE, favorita=True))
    assert r.cor_jogador == chess.BLACK
    assert r.partida_id == 7 and r.favorita is True
    assert len(r.lances) == 5 and r.inicial.fen() == chess.STARTING_FEN
    assert r.final().fen() == p.tabuleiro.fen()
    assert r.abertura is not None and r.abertura == nome_da_abertura(p.tabuleiro)
    assert r.nivel == 2 and r.modo == "fixo" and r.data.startswith("2026-12-19")


def test_replay_de_partida_que_comecou_numa_posicao_de_exemplo():
    fen = "8/4P1k1/8/8/8/8/6K1/8 w - - 0 1"
    p = _jogar("e8=Q", "Kf6", fen=fen)
    r = replay_da_gravada(_gravada(p))
    assert r.inicial.fen() == fen
    assert r.historico() == ["1. e8=Q Kf6"]
    assert r.final().piece_at(chess.E8) == chess.Piece(chess.QUEEN, chess.WHITE)


def test_pgn_quebrado_vira_replay_vazio():
    g = PartidaGravada(1, "2026-12-19", "*", 1, "fixo", chess.BLACK, "lixo sem lances")
    r = replay_da_gravada(g)
    assert r.lances == () and len(r.quadros()) == 1


def test_lista_tem_as_favoritas_antes_e_as_mais_novas_antes():
    p = _jogar("e4", "e5", "Nf3")
    gravadas = [
        _gravada(p, pid=1),
        _gravada(p, pid=2, favorita=True),
        _gravada(p, pid=3),
        _gravada(_jogar(), pid=4),  # sem lances: fica de fora
        _gravada(p, pid=5, favorita=True),
    ]
    itens = lista_de_replays(gravadas)
    assert [i.id for i in itens] == [5, 2, 3, 1]
    assert itens[0].lances == 2 and itens[0].favorita is True
    assert itens[0].cor_jogador == chess.WHITE and itens[0].desfecho == INCOMPLETA
