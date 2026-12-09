import chess
import pytest

from xadrez3d.analysis.avaliador import MATE_CP
from xadrez3d.tutor.fatos import (
    descrever_lance,
    fatos_do_lance,
    nota_em_texto,
    numero_do_lance,
    perda_em_texto,
)

M = chess.Move.from_uci


@pytest.mark.parametrize(
    "cp,texto",
    [
        (0, "+0,0 (posição equilibrada)"),
        (80, "+0,8 (pequena vantagem)"),
        (250, "+2,5 (vantagem clara)"),
        (-400, "-4,0 (desvantagem decisiva)"),
        (MATE_CP - 3, "mate em 3 a favor"),
        (-(MATE_CP - 1), "leva mate em 1"),
        (MATE_CP, "xeque-mate a favor"),
        (-MATE_CP, "levou xeque-mate"),
    ],
)
def test_nota_em_texto(cp, texto):
    assert nota_em_texto(cp) == texto


def test_perda_em_texto():
    assert perda_em_texto(100) == "1,0 peão"
    assert perda_em_texto(320) == "3,2 peões"


def test_numero_do_lance():
    b = chess.Board()
    assert numero_do_lance(b.fen()) == "1."
    b.push_san("e4")
    assert numero_do_lance(b.fen()) == "1..."


def test_descrever_lances():
    b = chess.Board("r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1")
    assert descrever_lance(b, M("e1g1")) == "roque pequeno"
    assert descrever_lance(b, M("e1c1")) == "roque grande"
    assert descrever_lance(b, M("a1a8")) == "torre de a1 para a8, capturando uma torre, com xeque"

    b = chess.Board("7k/1P6/8/8/8/8/8/K7 w - - 0 1")
    assert descrever_lance(b, M("b7b8q")) == "peão de b7 para b8, promovendo a dama, com xeque"

    b = chess.Board()
    for s in ("f3", "e5", "g4"):
        b.push_san(s)
    assert descrever_lance(b, M("d8h4")) == "dama de d8 para h4, com xeque-mate"


def test_fatos_de_peca_pendurada():
    fen = "4k3/8/8/3p4/8/8/8/4KB2 w - - 0 1"
    f = fatos_do_lance(
        fen,
        M("f1c4"),
        autor="a IA (brancas)",
        perda_cp=320,
        categoria="erro_grave",
        tipo="peca_pendurada",
        melhor=M("f1d3"),
        resposta=M("d5c4"),
        nota_antes=0,
        nota_depois=-320,
    )
    assert f.lance_san == "Bc4" and f.melhor_san == "Bd3" and f.resposta_san == "dxc4"
    assert f.motivo == (
        "O lance deixou o bispo em c4 sem defesa: o adversário captura com dxc4 e ganha material."
    )
    assert f.lances == {"Bc4", "Bd3", "dxc4"}
    assert {"f1", "c4", "d3", "d5"} <= f.casas
    assert f.sujeito == "a IA"
    texto = f.em_texto()
    assert "Quem jogou: a IA (brancas)." in texto
    assert "antes +0,0 (posição equilibrada); depois -3,2 (desvantagem decisiva)" in texto
    assert "Melhor lance era: Bd3 (bispo de f1 para d3)." in texto
    assert f.texto_padrao().endswith("O melhor era Bd3 (bispo de f1 para d3).")


def test_fatos_de_garfo_listam_as_pecas_atacadas():
    fen = "6k1/8/8/8/3n4/8/7P/2R3K1 w - - 0 1"
    f = fatos_do_lance(
        fen,
        M("h2h3"),
        autor="você (brancas)",
        perda_cp=500,
        categoria="erro_grave",
        tipo="garfo_sofrido",
        resposta=M("d4e2"),
    )
    assert "Ne2+" in f.motivo and "garfo" in f.motivo
    assert "o rei em g1" in f.motivo and "a torre em c1" in f.motivo
    assert {"g1", "c1"} <= f.casas
    assert f.sujeito == "você"


def test_fatos_de_mate_permitido():
    b = chess.Board()
    b.push_san("f3")
    b.push_san("e5")
    f = fatos_do_lance(
        b.fen(),
        M("g2g4"),
        autor="a IA (brancas)",
        perda_cp=1050,
        categoria="erro_grave",
        tipo="mate_permitido",
        melhor=M("e2e4"),
        resposta=M("d8h4"),
    )
    assert (
        f.motivo == "O lance permitiu que o adversário forçasse o xeque-mate, começando com Qh4#."
    )
    assert f.lances == {"g4", "e4", "Qh4#"}


def test_resposta_ilegal_e_ignorada():
    f = fatos_do_lance(
        chess.STARTING_FEN,
        M("e2e4"),
        autor="a IA (brancas)",
        perda_cp=60,
        categoria="imprecisao",
        tipo="posicional",
        resposta=M("e2e4"),  # não é lance das pretas
    )
    assert f.resposta_san is None
    assert f.motivo == "O lance não deixa nenhuma peça pendurada, mas piora a posição."


def test_fatos_dizem_quem_e_o_adversario():
    from xadrez3d.tutor.fatos import FatosLance

    def com_autor(autor):
        return FatosLance("", "1.", autor, "e4", "", 0, "erro", "posicional", "")

    assert com_autor("a IA (pretas)").adversario == "você (brancas)"
    assert com_autor("você (brancas)").adversario == "a IA (pretas)"
    assert com_autor("a IA").adversario is None
    assert "- Adversário: você (brancas)." in com_autor("a IA (pretas)").em_texto()
    assert "Adversário" not in com_autor("a IA").em_texto()
