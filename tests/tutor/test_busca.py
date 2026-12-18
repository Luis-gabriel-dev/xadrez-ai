import chess
import pytest

from xadrez3d.memory.banco import Memoria
from xadrez3d.tutor.busca import (
    BuscaLicoes,
    buscar_por_palavras,
    cosseno,
    texto_do_erro,
)
from xadrez3d.tutor.fatos import autor, fatos_do_lance

from .embeddings_falso import EmbeddingsFalso


@pytest.fixture
def mem():
    m = Memoria(":memory:")
    yield m
    m.fechar()


def licoes(mem):
    mem.registrar_licao(tipo="peca_pendurada", texto="Eu deixo o cavalo sem defesa.", erro_ids=[])
    mem.registrar_licao(tipo="troca_ruim", texto="Eu aceito uma troca ruim.", erro_ids=[])
    mem.registrar_licao(tipo="mate_nao_visto", texto="Eu não vejo o mate.", erro_ids=[])
    return mem.licoes()


def test_cosseno():
    assert cosseno([1, 0], [1, 0]) == pytest.approx(1)
    assert cosseno([1, 0], [0, 1]) == 0
    assert cosseno([0, 0], [1, 1]) == 0


def test_busca_pelo_significado_e_guarda_os_vetores(mem):
    cavalo, troca, mate = licoes(mem)
    emb = EmbeddingsFalso()
    busca = BuscaLicoes(mem, emb)
    r = busca.buscar("perdi meu cavalo", 2)
    assert r.por_significado and r.motivo is None
    assert [a.licao.id for a in r.achados][0] == cavalo.id
    assert r.achados[0].similaridade > r.achados[1].similaridade
    assert set(mem.vetores_licoes("falso")) == {cavalo.id, troca.id, mate.id}
    # a segunda busca não refaz os vetores das lições: só o da consulta
    emb.chamadas.clear()
    busca.buscar("mate", 1)
    assert emb.chamadas == [(["mate"], True)]


def test_minimo_e_lista_de_licoes(mem):
    cavalo, troca, mate = licoes(mem)
    busca = BuscaLicoes(mem, EmbeddingsFalso())
    assert busca.buscar("pizza", 3, minimo=0.5).achados == []
    so_duas = busca.buscar("mate", 3, licoes=[cavalo, troca]).achados
    assert {a.licao.id for a in so_duas} <= {cavalo.id, troca.id}
    assert busca.mais_parecida("o mate", 0.9).licao.id == mate.id
    assert busca.mais_parecida("pizza", 0.9) is None


def test_sem_modelo_cai_para_as_palavras(mem):
    cavalo, *_ = licoes(mem)
    for busca in (BuscaLicoes(mem, None), BuscaLicoes(mem, EmbeddingsFalso(modelo=""))):
        r = busca.buscar("Cavalo SEM defesa", 3)
        assert not r.por_significado and r.motivo
        assert r.achados[0].licao.id == cavalo.id and r.achados[0].similaridade == 1.0
        # sem o significado, não afirma que uma lição é parecida
        assert busca.mais_parecida("cavalo sem defesa", 0.1) is None
        assert busca.indexar() == 0


def test_palavras_sem_acento_e_curtas_ignoradas(mem):
    nao_vejo = licoes(mem)[2]
    achados = buscar_por_palavras(mem.licoes(), "NAO vejo o mate")
    assert achados[0].licao.id == nao_vejo.id and achados[0].similaridade == 1.0
    assert buscar_por_palavras(mem.licoes(), "o a e") == []


def test_indexar_so_o_que_falta_e_por_modelo(mem):
    licoes(mem)
    emb = EmbeddingsFalso()
    busca = BuscaLicoes(mem, emb)
    assert busca.indexar() == 3
    assert busca.indexar() == 0
    emb.modelo = "outro"  # trocou de modelo: os vetores antigos não servem
    assert busca.indexar() == 3
    assert len(mem.vetores_licoes("outro")) == 3


def test_modelo_que_muda_no_meio_nao_grava(mem):
    licoes(mem)

    class Trocando(EmbeddingsFalso):
        def vetores(self, textos, *, consulta):
            modelo, vetores = super().vetores(textos, consulta=consulta)
            self.modelo = "reserva"  # depois da primeira chamada, passou para a reserva
            return modelo, vetores

    busca = BuscaLicoes(mem, Trocando())
    assert busca.indexar() == 0
    assert mem.vetores_licoes("falso") == mem.vetores_licoes("reserva") == {}


def test_texto_do_erro_sem_fen_nem_numeros():
    b = chess.Board()
    for san in ("e4", "e5", "Nf3", "Nc6", "Bc4", "Nd4"):
        b.push_san(san)
    fatos = fatos_do_lance(
        b.fen(),
        chess.Move.from_uci("f3e5"),
        autor=autor(chess.WHITE, True),
        perda_cp=350,
        categoria="erro_grave",
        tipo="peca_pendurada",
    )
    texto = texto_do_erro(fatos)
    assert texto.startswith("peça pendurada: cavalo de f3 para e5")
    assert "/" not in texto and "3,5" not in texto


def test_plural_conta_como_a_mesma_palavra(mem):
    licoes(mem)
    achados = buscar_por_palavras(mem.licoes(), "cavalos sem defesa")
    assert achados[0].similaridade == 1.0 and "cavalo" in achados[0].licao.texto
