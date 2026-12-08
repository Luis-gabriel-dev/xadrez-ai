import itertools

import chess
import pytest

from xadrez3d.tutor.bancada import (
    CASOS,
    Amostra,
    ResultadoModelo,
    _cita,
    avaliar_modelo,
    relatorio,
)

from .cliente_falso import ClienteFalso

TAREFAS = 8 + 1 + 1 + 2  # explicações, lição, saudação, comentários


def relogio_fixo(passo=1.0):
    contador = itertools.count()
    return lambda: next(contador) * passo


@pytest.mark.parametrize("caso", CASOS, ids=lambda c: c.tipo)
def test_casos_sao_lances_legais_com_fatos_completos(caso):
    tabuleiro = chess.Board(caso.fen)
    for uci in (caso.lance, caso.melhor):
        assert chess.Move.from_uci(uci) in tabuleiro.legal_moves
    tabuleiro.push_uci(caso.lance)
    assert chess.Move.from_uci(caso.resposta) in tabuleiro.legal_moves
    fatos = caso.fatos()
    assert fatos.melhor_san and fatos.resposta_san and fatos.nota_antes
    assert caso.perda_cp >= 100  # todos são "erro" ou "erro grave"


def test_casos_cobrem_todos_os_tipos_e_as_duas_cores():
    assert {c.tipo for c in CASOS} == {
        "peca_pendurada",
        "troca_ruim",
        "garfo_sofrido",
        "mate_nao_visto",
        "mate_permitido",
        "posicional",
    }
    assert {c.da_ia for c in CASOS} == {True, False}


def test_modelo_que_responde_bem():
    cliente = ClienteFalso(padrao="Foi um lance ruim, e havia coisa melhor.")
    r = avaliar_modelo("bom", cliente, relogio=relogio_fixo())
    assert len(r.amostras) == TAREFAS and r.aceitas == TAREFAS and r.erro is None
    assert r.citou_melhor == (0, 8)
    assert r.primeira_s == 1.0 and r.tempo_medio_s == 1.0


def test_respostas_recusadas_aparecem_com_o_motivo():
    cliente = ClienteFalso(padrao="Jogue Nf3 e c3 depois.")  # lances inventados
    r = avaliar_modelo("inventa", cliente, relogio=relogio_fixo())
    assert r.aceitas == 0
    assert all(a.situacao.startswith("recusada:") for a in r.amostras)


def test_modelo_que_nao_roda_para_na_primeira_tarefa():
    class NaoRoda(ClienteFalso):
        fora_do_ar = True
        ultimo_erro = "modelo x não está instalado no Ollama"

    r = avaliar_modelo("x", NaoRoda(), relogio=relogio_fixo())
    assert len(r.amostras) == 1
    assert r.erro == "modelo x não está instalado no Ollama"
    assert r.amostras[0].situacao.startswith("sem resposta:")


def test_cita_o_melhor_lance():
    assert _cita("O melhor era Qd7+, protegendo a dama.", "Qd7")
    assert not _cita("O melhor era proteger a dama.", "Qd7")
    assert not _cita("qualquer coisa", None)


def amostras(aceitas, total, segundos=1.0, cita=0):
    return [
        Amostra(f"explicação {i}", "texto" if i <= aceitas else None, segundos,
                "aceita" if i <= aceitas else "recusada: lance", i <= cita)
        for i in range(1, total + 1)
    ]  # fmt: skip


def test_relatorio_poe_o_melhor_primeiro_e_quem_nao_rodou_no_fim():
    resultados = [
        ResultadoModelo("lento", amostras(5, 5, segundos=3.0)),
        ResultadoModelo("nao-roda", [], erro="sem memória"),
        ResultadoModelo("rapido", amostras(5, 5, segundos=1.0)),
        ResultadoModelo("recusa", amostras(2, 5)),
    ]
    linhas = relatorio(resultados)
    ordem = [linha.split()[0] for linha in linhas[1:5]]
    assert ordem == ["rapido", "lento", "recusa", "nao-roda"]
    assert "não rodou: sem memória" in linhas[4]
    assert any("explicação 3: recusada: lance" in linha for linha in linhas)


def test_descarrega_o_modelo_no_fim():
    class Descarrega(ClienteFalso):
        descarregado = False

        def descarregar(self):
            self.descarregado = True

    cliente = Descarrega(padrao="Foi um lance ruim.")
    avaliar_modelo("x", cliente, relogio=relogio_fixo())
    assert cliente.descarregado
