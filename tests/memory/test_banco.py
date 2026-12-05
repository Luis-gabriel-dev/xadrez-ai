import chess
import pytest

from xadrez3d.memory.banco import Memoria, RegistroErro

M = chess.Move.from_uci


@pytest.fixture
def mem():
    with Memoria(":memory:") as m:
        yield m


def nova_partida(mem: Memoria, modo: str = "aprende") -> int:
    return mem.registrar_partida(
        pgn="1. e4 *", resultado="*", nivel=1, modo=modo, cor_ia=chess.BLACK
    )


def erro(lance="d1d5", perda=500, categoria="erro_grave", tipo="peca_pendurada", chave="k1"):
    return RegistroErro(
        chave_posicao=chave,
        fen=chave + " 0 1",
        lance_jogado=M(lance),
        melhor_lance=M("d1d2"),
        perda_cp=perda,
        categoria=categoria,
        tipo=tipo,
    )


def test_migracao_cria_tabelas_e_versao(mem):
    assert mem.versao == 1
    mem.migrar()  # rodar de novo não faz nada
    assert mem.versao == 1


def test_banco_em_arquivo_persiste(tmp_path):
    caminho = tmp_path / "sub" / "xadrez.db"
    with Memoria(caminho) as m:
        pid = nova_partida(m)
        m.registrar_erro(pid, erro())
    with Memoria(caminho) as m:
        assert m.total_partidas() == 1
        assert len(m.erros_na_posicao("k1")) == 1


def test_erro_novo_e_repetido(mem):
    p1, p2 = nova_partida(mem), nova_partida(mem)
    assert mem.registrar_erro(p1, erro(perda=350)) is True
    assert mem.registrar_erro(p2, erro(perda=600)) is False
    [e] = mem.erros_na_posicao("k1")
    assert e.vezes_visto == 2
    assert e.perda_cp == 600  # guarda a maior perda
    assert e.lance == M("d1d5") and e.melhor_lance == M("d1d2")
    assert e.grave


def test_erros_de_outra_posicao_nao_aparecem(mem):
    pid = nova_partida(mem)
    mem.registrar_erro(pid, erro(chave="k1"))
    mem.registrar_erro(pid, erro(chave="k2", lance="e2e4"))
    assert [e.lance for e in mem.erros_na_posicao("k2")] == [M("e2e4")]
    assert mem.erros_na_posicao("nada") == []


def test_categoria_invalida(mem):
    with pytest.raises(ValueError):
        mem.registrar_erro(nova_partida(mem), erro(categoria="catastrofe"))


def test_dados_com_aspas_nao_quebram_sql(mem):
    pid = mem.registrar_partida(
        pgn="'); DROP TABLE erros; --", resultado="*", nivel=1, modo="fixo", cor_ia=chess.WHITE
    )
    mem.registrar_erro(pid, erro(chave="x' OR '1'='1"))
    assert mem.erros_na_posicao("k1") == []
    assert mem.total_erros() == 1


def test_estatisticas(mem):
    pid = nova_partida(mem)
    mem.registrar_estatisticas(
        pid, lances_ia=30, erros_graves=2, erros_graves_repetidos=1, perda_media_cp=42.5
    )
    [s] = mem.estatisticas()
    assert (s.partida_id, s.erros_graves, s.erros_graves_repetidos) == (pid, 2, 1)
    assert s.cor_ia == "pretas" and s.modo == "aprende"


def test_erros_por_partida_filtra_modo_e_so_partidas_analisadas(mem):
    a = nova_partida(mem, "aprende")
    b = nova_partida(mem, "fixo")
    c = nova_partida(mem, "aprende")  # sem estatísticas: não foi analisada
    for pid in (a, b):
        mem.registrar_erro(pid, erro(lance="a2a3" if pid == a else "b2b3"))
        mem.registrar_estatisticas(
            pid, lances_ia=1, erros_graves=1, erros_graves_repetidos=0, perda_media_cp=1
        )
    resultado = mem.erros_por_partida(modo="aprende")
    assert [r.partida_id for r in resultado] == [a]
    assert resultado[0].erros == [("peca_pendurada", "erro_grave")]
    assert mem.erros_por_partida(modo="aprende", depois_de=a) == []
    assert c not in [r.partida_id for r in resultado]


def test_progressao(mem):
    assert mem.progressao_atual() is None
    pid = nova_partida(mem)
    mem.registrar_progressao(nivel=1, ajustes={"fator_ruido": 0.5}, motivo="x", partida_id=pid)
    mem.registrar_progressao(nivel=2, ajustes={}, motivo="subiu", partida_id=pid)
    atual = mem.progressao_atual()
    assert (atual.nivel, atual.ajustes, atual.motivo) == (2, {}, "subiu")
    assert [e.nivel for e in mem.historico_progressao()] == [1, 2]
