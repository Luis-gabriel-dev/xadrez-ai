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
    assert mem.versao == 5
    mem.migrar()  # rodar de novo não faz nada
    assert mem.versao == 5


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


# ---------------------------------------------------------------------- Fase 3


def test_migra_banco_da_versao_1_sem_perder_dados(tmp_path):
    import sqlite3

    from xadrez3d.memory import banco

    caminho = tmp_path / "v1.db"
    con = sqlite3.connect(caminho)
    con.executescript(banco._MIGRACOES[0])
    con.execute("PRAGMA user_version = 1")
    con.execute(
        "INSERT INTO partidas (data, pgn, resultado, nivel, modo, cor_ia)"
        " VALUES ('2026-12-01', '', '*', 1, 'fixo', 'brancas')"
    )
    con.execute(
        "INSERT INTO erros (partida_id, chave_posicao, fen, lance_jogado, melhor_lance,"
        " perda_cp, categoria, tipo) VALUES (1, 'k1', 'k1 0 1', 'd1d5', NULL, 500,"
        " 'erro_grave', 'peca_pendurada')"
    )
    con.commit()
    con.close()
    with Memoria(caminho) as mem:
        assert mem.versao == 5
        [e] = mem.erros_na_posicao("k1")
        assert e.lance == M("d1d5") and e.resposta is None
        assert mem.lances_da_partida(1) == []
        assert mem.partida(1).favorita is False  # a partida antiga entra sem estrela


def test_resposta_do_adversario_fica_guardada(mem):
    pid = nova_partida(mem)
    r = erro()
    mem.registrar_erro(pid, RegistroErro(**{**r.__dict__, "resposta": M("e8e7")}))
    [e] = mem.erros_na_posicao("k1")
    assert e.resposta == M("e8e7")
    [g] = mem.erros_sem_licao()
    assert g.resposta == M("e8e7") and g.fen == "k1 0 1"


def test_licoes_e_erros_sem_licao(mem):
    pid = nova_partida(mem)
    mem.registrar_erro(pid, erro(chave="k1"))
    mem.registrar_erro(pid, erro(chave="k2", categoria="erro"))
    mem.registrar_erro(pid, erro(chave="k3", categoria="imprecisao", perda=60))
    ids = [e.id for e in mem.erros_sem_licao()]
    assert len(ids) == 2  # imprecisões ficam de fora
    licao_id = mem.registrar_licao(tipo="peca_pendurada", texto="Eu costumo...", erro_ids=ids[:1])
    [licao] = mem.licoes()
    assert (licao.id, licao.tipo, licao.texto, licao.erro_ids) == (
        licao_id,
        "peca_pendurada",
        "Eu costumo...",
        ids[:1],
    )
    assert [e.id for e in mem.erros_sem_licao()] == ids[1:]


def test_lances_da_partida_ida_e_volta(mem):
    from xadrez3d.memory.banco import LanceDaPartida

    pid = nova_partida(mem)
    x = LanceDaPartida(
        meio_lance=3,
        cor=chess.BLACK,
        da_ia=False,
        fen=chess.STARTING_FEN,
        lance=M("e2e4"),
        melhor_lance=None,
        resposta=M("e7e5"),
        nota_antes=10,
        nota_depois=-200,
        perda_cp=210,
        categoria="erro",
        tipo="posicional",
    )
    mem.registrar_lances_partida(pid, [x])
    assert mem.lances_da_partida(pid) == [x]
    assert mem.lances_da_partida(pid + 1) == []


def test_estatisticas_de_uma_partida(mem):
    pid = nova_partida(mem)
    mem.registrar_estatisticas(
        pid, lances_ia=10, erros_graves=1, erros_graves_repetidos=0, perda_media_cp=40
    )
    [s] = mem.estatisticas(pid)
    assert s.partida_id == pid
    assert mem.estatisticas(pid + 1) == []
    assert mem.total_ocorrencias(pid) == 0


def test_dicas_usadas(mem):
    d1 = mem.registrar_dica(fen="f1 w", nivel=1, lance=M("g1f3"))
    d2 = mem.registrar_dica(fen="f1 w", nivel=2, lance=M("g1f3"))
    d3 = mem.registrar_dica(fen="f2 w", nivel=3, lance=M("e2e4"))
    pid = mem.registrar_partida(pgn="", resultado="*", nivel=1, modo="fixo", cor_ia=chess.BLACK)
    mem.ligar_dicas([d1, d2], pid)
    assert mem.dicas_por_nivel(pid) == {1: 1, 2: 1}
    assert mem.dicas_por_nivel() == {1: 1, 2: 1, 3: 1}
    assert d3 > d2 > d1


def test_vetores_das_licoes_por_modelo(mem):
    a = mem.registrar_licao(tipo="posicional", texto="Eu jogo devagar.", erro_ids=[])
    b = mem.registrar_licao(tipo="troca_ruim", texto="Eu troco mal.", erro_ids=[])
    mem.guardar_vetor_licao(a, "bge-m3", [0.5, -1.25, 2.0])
    mem.guardar_vetor_licao(b, "outro", [1.0])
    assert mem.vetores_licoes("bge-m3") == {a: [0.5, -1.25, 2.0]}
    mem.guardar_vetor_licao(a, "bge-m3", [1.0, 0.0, 0.0])  # refazer troca o antigo
    assert mem.vetores_licoes("bge-m3") == {a: [1.0, 0.0, 0.0]}
    assert mem.vetores_licoes("nenhum") == {}


def test_marcar_partida_favorita(mem):
    p1, p2 = nova_partida(mem), nova_partida(mem)
    assert mem.partida(p1).favorita is False
    assert mem.marcar_favorita(p1, True) is True
    assert mem.partida(p1).favorita is True
    assert [p.favorita for p in mem.partidas()] == [True, False]
    assert mem.marcar_favorita(p1, False) is True
    assert mem.partida(p1).favorita is False and mem.partida(p2).favorita is False
    assert mem.marcar_favorita(999, True) is False
