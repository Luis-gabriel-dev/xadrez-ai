import chess
import pytest

from xadrez3d.core.partida import MotivoFim, Partida
from xadrez3d.core.relogio import ControleDeTempo, Relogio, formatar


class Hora:
    """Hora falsa: só anda quando o teste manda."""

    def __init__(self) -> None:
        self.agora = 1000.0

    def __call__(self) -> float:
        return self.agora

    def passar(self, s: float) -> None:
        self.agora += s


@pytest.mark.parametrize(
    "texto,inicial,incremento",
    [("10+5", 600, 5), ("3", 180, 0), (" 2,5 + 1 ", 150, 1), ("1.5+0", 90, 0)],
)
def test_ler_controle(texto, inicial, incremento):
    c = ControleDeTempo.ler(texto)
    assert (c.inicial_s, c.incremento_s) == (inicial, incremento)


@pytest.mark.parametrize("texto", ["", "dez", "10+", "+5", "0+5", "10-5"])
def test_controle_invalido(texto):
    with pytest.raises(ValueError):
        ControleDeTempo.ler(texto)


def test_descricao_e_pgn():
    c = ControleDeTempo.ler("10+5")
    assert c.descricao == "10+5" and c.pgn == "600+5"


def test_relogio_corre_so_para_quem_tem_a_vez():
    hora = Hora()
    r = Relogio(ControleDeTempo.ler("1+2"), agora=hora)
    assert r.restante(chess.WHITE) == 60 and r.vez is None
    r.iniciar(chess.WHITE)
    hora.passar(10)
    assert r.restante(chess.WHITE) == 50 and r.restante(chess.BLACK) == 60
    r.apertar()  # brancas jogaram: ganham 2 s e o relógio das pretas começa
    assert r.vez == chess.BLACK and r.restante(chess.WHITE) == 52
    hora.passar(5)
    assert r.restante(chess.BLACK) == 55 and r.restante(chess.WHITE) == 52


def test_estourou_e_parar():
    hora = Hora()
    r = Relogio(ControleDeTempo(30), agora=hora)
    r.iniciar(chess.WHITE)
    hora.passar(29.9)
    assert r.estourou() is None
    hora.passar(0.2)
    assert r.estourou() == chess.WHITE and r.restante(chess.WHITE) == 0
    r.parar()
    hora.passar(100)
    assert r.vez is None and r.estourou() is None and r.restante(chess.BLACK) == 30


def test_apertar_parado_nao_faz_nada():
    r = Relogio(ControleDeTempo(30, 5))
    r.apertar()
    assert r.vez is None and r.restante(chess.WHITE) == 30


@pytest.mark.parametrize(
    "segundos,texto", [(605, "10:05"), (60, "1:00"), (10, "0:10"), (7.34, "0:07.3"), (0, "0:00.0")]
)
def test_formatar(segundos, texto):
    assert formatar(segundos) == texto


def test_perder_por_tempo():
    p = Partida()
    p.fazer_lance(chess.Move.from_uci("e2e4"))
    fim = p.encerrar_por_tempo(chess.BLACK)
    assert fim.motivo == MotivoFim.TEMPO and fim.vencedor == chess.WHITE
    assert fim.resultado == "1-0" and p.terminou and p.fim() == fim
    assert fim.descricao() == "Vitória das brancas: o tempo do adversário acabou."
    assert '[Termination "tempo"]' in p.pgn() and '[Result "1-0"]' in p.pgn()
    assert p.desfazer() is None  # depois do fim por tempo, não volta


def test_tempo_acaba_mas_o_adversario_so_tem_o_rei_e_empate():
    p = Partida("4k3/8/8/8/8/8/4P3/4K3 w - - 0 1")  # pretas só com o rei
    fim = p.encerrar_por_tempo(chess.WHITE)
    assert fim.vencedor is None and fim.resultado == "1/2-1/2"
    assert fim.descricao().startswith("Empate: o tempo acabou")
