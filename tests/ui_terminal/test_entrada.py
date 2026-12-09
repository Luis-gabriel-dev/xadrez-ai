import chess
import pytest

from xadrez3d.ui_terminal.entrada import Comando, EntradaInvalida, casa_digitada, interpretar

INICIO = chess.Board()


@pytest.mark.parametrize(
    "texto,uci",
    [
        ("e4", "e2e4"),
        ("Nf3", "g1f3"),
        ("nf3", "g1f3"),
        ("g1f3", "g1f3"),
        ("  e2e4  ", "e2e4"),
        ("E2E4", "e2e4"),
    ],
)
def test_lances_na_posicao_inicial(texto, uci):
    assert interpretar(INICIO, texto) == chess.Move.from_uci(uci)


@pytest.mark.parametrize("texto", ["O-O", "0-0", "o-o", "e1g1"])
def test_roque(texto):
    b = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    assert interpretar(b, texto) == chess.Move.from_uci("e1g1")


@pytest.mark.parametrize("texto", ["b8", "b8=Q", "b7b8", "b7b8q"])
def test_promocao_sem_peca_vira_dama(texto):
    b = chess.Board("7k/1P6/8/8/8/8/8/K7 w - - 0 1")
    assert interpretar(b, texto) == chess.Move.from_uci("b7b8q")


def test_subpromocao():
    b = chess.Board("7k/1P6/8/8/8/8/8/K7 w - - 0 1")
    assert interpretar(b, "b8=N") == chess.Move.from_uci("b7b8n")
    assert interpretar(b, "b7b8n") == chess.Move.from_uci("b7b8n")


def test_b_minusculo_e_peao_quando_possivel_senao_bispo():
    # Peão de b2 pode capturar em c3; o bispo de d2 também.
    b = chess.Board("4k3/8/8/8/8/2n5/1P1B4/4K3 w - - 0 1")
    assert interpretar(b, "bxc3") == chess.Move.from_uci("b2c3")
    assert interpretar(b, "Bxc3") == chess.Move.from_uci("d2c3")
    assert interpretar(b, "be3") == chess.Move.from_uci("d2e3")


def test_en_passant():
    b = chess.Board("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 2")
    assert interpretar(b, "exd6") == chess.Move.from_uci("e5d6")


@pytest.mark.parametrize("nome", ["desfazer", "lances", "ajuda", "sair", "SAIR"])
def test_comandos(nome):
    assert interpretar(INICIO, nome) == Comando(nome.lower())


@pytest.mark.parametrize("texto", ["", "e5", "e2e5", "xyz", "Qh5", "a1a1"])
def test_entradas_invalidas(texto):
    with pytest.raises(EntradaInvalida):
        interpretar(INICIO, texto)


def test_lance_ambiguo_explica():
    b = chess.Board("4k3/8/8/8/8/8/8/1N2KN2 w - - 0 1")  # dois cavalos podem ir a d2
    with pytest.raises(EntradaInvalida, match="ambíguo"):
        interpretar(b, "Nd2")
    assert interpretar(b, "Nbd2") == chess.Move.from_uci("b1d2")


def test_bispo_com_fileira_de_origem_nao_e_uci():
    # Bispos em a1 e a5 podem ir a c3: "B1c3" é o da fileira 1 (SAN), não a casa b1 (UCI).
    b = chess.Board("4k3/8/8/B7/8/8/8/BN2K3 w - - 0 1")
    assert interpretar(b, "B1c3") == chess.Move.from_uci("a1c3")
    assert interpretar(b, "b1c3") == chess.Move.from_uci("b1c3")  # minúsculo: UCI (cavalo)


def test_bxc8_e_promocao_do_peao_e_nao_o_bispo():
    b = chess.Board("2r1k3/1P6/4B3/8/8/8/8/4K3 w - - 0 1")
    assert interpretar(b, "bxc8") == chess.Move.from_uci("b7c8q")
    assert interpretar(b, "Bxc8") == chess.Move.from_uci("e6c8")


@pytest.mark.parametrize(
    "texto,comando",
    [
        ("dica", Comando("dica")),
        ("dicas", Comando("dica")),
        ("explicar", Comando("explicar")),
        ("glossario", Comando("glossario")),
        ("glossário en passant", Comando("glossario", "en passant")),
        ("Glossario  roque ", Comando("glossario", "roque")),
    ],
)
def test_comandos_do_modo_iniciante(texto, comando):
    assert interpretar(INICIO, texto) == comando


def test_comando_que_nao_aceita_argumento():
    with pytest.raises(EntradaInvalida):
        interpretar(INICIO, "dica agora")


@pytest.mark.parametrize(
    "texto,casa",
    [
        ("e2", chess.E2),
        (" G1 ", chess.G1),
        ("h8", chess.H8),
        ("e2e4", None),
        ("i1", None),
        ("Nf3", None),
        ("e9", None),
    ],
)
def test_casa_digitada(texto, casa):
    assert casa_digitada(texto) == casa
