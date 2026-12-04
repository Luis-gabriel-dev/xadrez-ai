import chess
import chess.pgn
import pytest

from xadrez3d.core.partida import LanceIlegal, MotivoFim, Partida


def uci(texto: str) -> chess.Move:
    return chess.Move.from_uci(texto)


def jogar(partida: Partida, *lances: str) -> None:
    for lance in lances:
        partida.fazer_lance(uci(lance))


def perft(tabuleiro: chess.Board, profundidade: int) -> int:
    if profundidade == 0:
        return 1
    total = 0
    for lance in tabuleiro.legal_moves:
        tabuleiro.push(lance)
        total += perft(tabuleiro, profundidade - 1)
        tabuleiro.pop()
    return total


@pytest.mark.parametrize("profundidade,esperado", [(1, 20), (2, 400), (3, 8902)])
def test_perft_posicao_inicial(profundidade, esperado):
    assert perft(Partida().tabuleiro, profundidade) == esperado


def test_perft_kiwipete():
    # Posição clássica que exercita roque, en passant e promoção.
    fen = "r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1"
    assert perft(Partida(fen).tabuleiro, 2) == 2039


def test_fazer_lance_devolve_san():
    p = Partida()
    assert p.fazer_lance(uci("g1f3")) == "Nf3"
    assert p.vez == chess.BLACK


def test_lance_ilegal_levanta_erro():
    p = Partida()
    with pytest.raises(LanceIlegal):
        p.fazer_lance(uci("e2e5"))


def test_desfazer():
    p = Partida()
    jogar(p, "e2e4", "e7e5")
    assert p.desfazer() == uci("e7e5")
    assert p.vez == chess.BLACK
    assert len(p.lances) == 1


def test_desfazer_sem_lances():
    assert Partida().desfazer() is None


def test_tabuleiro_e_uma_copia():
    p = Partida()
    t = p.tabuleiro
    t.push(uci("e2e4"))
    assert p.lances == []


def test_roque_pequeno_e_grande():
    p = Partida("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    assert p.fazer_lance(uci("e1g1")) == "O-O"
    assert p.fazer_lance(uci("e8c8")) == "O-O-O"
    t = p.tabuleiro
    assert t.piece_at(chess.F1) == chess.Piece(chess.ROOK, chess.WHITE)
    assert t.piece_at(chess.D8) == chess.Piece(chess.ROOK, chess.BLACK)


def test_roque_proibido_atravessando_xeque():
    # A torre preta em f8 ataca f1: o roque pequeno das brancas é ilegal.
    p = Partida("5r1k/8/8/8/8/8/8/4K2R w K - 0 1")
    assert uci("e1g1") not in p.lances_legais()


def test_en_passant():
    p = Partida()
    jogar(p, "e2e4", "a7a6", "e4e5", "d7d5")
    assert p.fazer_lance(uci("e5d6")) == "exd6"
    assert p.tabuleiro.piece_at(chess.D5) is None


def test_en_passant_so_no_lance_seguinte():
    p = Partida()
    jogar(p, "e2e4", "a7a6", "e4e5", "d7d5", "h2h3", "h7h6")
    assert uci("e5d6") not in p.lances_legais()


def test_promocao_para_dama_e_subpromocao():
    p = Partida("8/P6k/8/8/8/8/8/K7 w - - 0 1")
    assert p.fazer_lance(uci("a7a8q")) == "a8=Q"
    p.desfazer()
    assert p.fazer_lance(uci("a7a8n")) == "a8=N"
    assert p.tabuleiro.piece_at(chess.A8) == chess.Piece(chess.KNIGHT, chess.WHITE)


def test_xeque_mate():
    p = Partida()
    jogar(p, "f2f3", "e7e5", "g2g4", "d8h4")  # mate do louco
    fim = p.fim()
    assert fim.motivo == MotivoFim.XEQUE_MATE
    assert fim.vencedor == chess.BLACK
    assert fim.resultado == "0-1"
    assert "pretas" in fim.descricao()


def test_afogamento():
    p = Partida("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
    assert p.fim().motivo == MotivoFim.AFOGAMENTO
    assert p.fim().vencedor is None


def test_material_insuficiente():
    assert Partida("8/8/4k3/8/8/3K4/8/8 w - - 0 1").fim().motivo == (
        MotivoFim.MATERIAL_INSUFICIENTE
    )


def test_repeticao_tripla_encerra():
    p = Partida()
    jogar(p, "g1f3", "g8f6", "f3g1", "f6g8", "g1f3", "g8f6", "f3g1")
    assert p.fim() is None  # as pretas ainda podem fugir da repetição
    jogar(p, "f6g8")
    assert p.fim().motivo == MotivoFim.REPETICAO


def test_regra_dos_50_lances():
    p = Partida("8/8/4k3/8/8/3K4/8/R7 w - - 99 80")
    assert p.fim() is None
    jogar(p, "a1a2")
    assert p.fim().motivo == MotivoFim.CINQUENTA_LANCES


def test_mate_no_lance_100_vale_mais_que_os_50_lances():
    p = Partida("7k/8/6K1/8/8/8/8/R7 w - - 99 80")
    jogar(p, "a1a8")
    assert p.fim().motivo == MotivoFim.XEQUE_MATE


def test_nao_aceita_lance_depois_do_fim():
    p = Partida("7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")
    with pytest.raises(LanceIlegal):
        p.fazer_lance(uci("h8h7"))


def test_salvar_pgn(tmp_path):
    p = Partida(brancas="Gabriel", pretas="IA", cabecalhos={"NivelIA": "3"})
    jogar(p, "f2f3", "e7e5", "g2g4", "d8h4")
    caminho = p.salvar_pgn(tmp_path / "partidas")
    assert caminho.exists()
    with open(caminho, encoding="utf-8") as f:
        jogo = chess.pgn.read_game(f)
    assert jogo.headers["Result"] == "0-1"
    assert jogo.headers["White"] == "Gabriel"
    assert jogo.headers["NivelIA"] == "3"
    assert [m.uci() for m in jogo.mainline_moves()] == ["f2f3", "e7e5", "g2g4", "d8h4"]


def test_salvar_pgn_duas_vezes_nao_sobrescreve(tmp_path):
    p = Partida()
    a = p.salvar_pgn(tmp_path)
    b = p.salvar_pgn(tmp_path)
    assert a != b


def test_pgn_de_posicao_inicial_personalizada():
    p = Partida("8/P6k/8/8/8/8/8/K7 w - - 0 1")
    jogar(p, "a7a8q")
    assert '[FEN "8/P6k/8/8/8/8/8/K7 w - - 0 1"]' in p.pgn()
