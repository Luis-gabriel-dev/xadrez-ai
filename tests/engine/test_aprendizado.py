import chess
import pytest

from xadrez3d.engine.aprendizado import (
    Ajustes,
    aplicar_ajustes,
    atualizar_progressao,
    parametros_atuais,
)
from xadrez3d.engine.niveis import NIVEIS, parametros_do_nivel
from xadrez3d.memory.banco import Memoria, RegistroErro

M = chess.Move.from_uci


@pytest.fixture
def mem():
    with Memoria(":memory:") as m:
        yield m


_contador = 0


def partida_com_erros(mem: Memoria, erros: list[tuple[str, str]], modo: str = "aprende") -> int:
    """Grava uma partida já analisada com os erros (tipo, categoria) dados."""
    global _contador
    pid = mem.registrar_partida(pgn="", resultado="*", nivel=1, modo=modo, cor_ia=chess.WHITE)
    for tipo, categoria in erros:
        _contador += 1
        mem.registrar_erro(
            pid,
            RegistroErro(
                chave_posicao=f"posicao {_contador}",
                fen="",
                lance_jogado=M("a2a3"),
                melhor_lance=None,
                perda_cp=400 if categoria == "erro_grave" else 150,
                categoria=categoria,
                tipo=tipo,
            ),
        )
    graves = sum(c == "erro_grave" for _, c in erros)
    mem.registrar_estatisticas(
        pid, lances_ia=20, erros_graves=graves, erros_graves_repetidos=0, perda_media_cp=10
    )
    return pid


GRAVE_MATE = ("mate_permitido", "erro_grave")
GRAVE_PECA = ("peca_pendurada", "erro_grave")


def test_comeca_no_nivel_1(mem):
    nivel, params = parametros_atuais(mem)
    assert nivel == 1 and params == parametros_do_nivel(1)


def test_sem_partidas_nao_muda(mem):
    assert atualizar_progressao(mem) is None


def test_sobe_quando_taxa_por_100_lances_fica_no_limite(mem):
    # Cada partida tem 20 lances da IA: 1 grave em 60 lances = 1,7 por 100.
    partida_com_erros(mem, [GRAVE_MATE])
    partida_com_erros(mem, [])
    pid = partida_com_erros(mem, [])
    motivo = atualizar_progressao(
        mem, partidas_para_subir=3, max_graves_por_100=3.0, limiar_padrao=99
    )
    assert motivo and "nível 2" in motivo and "1.7 erros graves por 100 lances" in motivo
    estado = mem.progressao_atual()
    assert estado.nivel == 2 and estado.partida_id == pid
    assert parametros_atuais(mem) == (2, parametros_do_nivel(2))


def test_taxa_acima_do_limite_nao_sobe(mem):
    partida_com_erros(mem, [GRAVE_MATE])
    partida_com_erros(mem, [GRAVE_PECA])
    partida_com_erros(mem, [])  # 2 em 60 = 3,3 por 100
    assert (
        atualizar_progressao(mem, partidas_para_subir=3, max_graves_por_100=3.0, limiar_padrao=99)
        is None
    )


def test_taxa_usa_so_as_ultimas_n(mem):
    partida_com_erros(mem, [GRAVE_MATE] * 5)  # partida antiga e ruim
    for _ in range(3):
        partida_com_erros(mem, [])
    assert "nível 2" in atualizar_progressao(
        mem, partidas_para_subir=3, max_graves_por_100=3.0, limiar_padrao=99
    )


def test_precisa_de_n_partidas(mem):
    partida_com_erros(mem, [])
    partida_com_erros(mem, [])
    assert atualizar_progressao(mem, partidas_para_subir=3, limiar_padrao=99) is None


def test_partidas_de_nivel_fixo_nao_contam(mem):
    for _ in range(5):
        partida_com_erros(mem, [], modo="fixo")
    assert atualizar_progressao(mem, partidas_para_subir=3) is None


def test_contagem_recomeca_depois_de_cada_mudanca(mem):
    for _ in range(3):
        partida_com_erros(mem, [])
    assert "nível 2" in atualizar_progressao(mem, partidas_para_subir=3)
    assert atualizar_progressao(mem, partidas_para_subir=3) is None  # nada novo
    for _ in range(3):
        partida_com_erros(mem, [])
    assert "nível 3" in atualizar_progressao(mem, partidas_para_subir=3)


def test_nao_passa_do_nivel_maximo(mem):
    mem.registrar_progressao(nivel=max(NIVEIS), ajustes={}, motivo="", partida_id=None)
    for _ in range(3):
        partida_com_erros(mem, [])
    assert atualizar_progressao(mem, partidas_para_subir=3) is None


def test_erros_de_material_aumentam_a_quiescencia(mem):
    partida_com_erros(mem, [GRAVE_PECA, ("troca_ruim", "erro")])
    partida_com_erros(mem, [GRAVE_PECA])
    motivo = atualizar_progressao(mem, partidas_para_subir=10, limiar_padrao=3)
    assert "quiescência" in motivo
    _, params = parametros_atuais(mem)
    assert params.profundidade_quiescencia == parametros_do_nivel(1).profundidade_quiescencia + 2


def test_outros_erros_reduzem_ruido(mem):
    partida_com_erros(mem, [GRAVE_MATE, ("posicional", "erro"), ("posicional", "erro")])
    motivo = atualizar_progressao(mem, partidas_para_subir=10, limiar_padrao=3)
    assert "ruído" in motivo
    _, params = parametros_atuais(mem)
    base = parametros_do_nivel(1)
    assert params.ruido_cp == base.ruido_cp / 2
    assert params.chance_aleatorio == base.chance_aleatorio / 2


def test_imprecisoes_nao_disparam_ajuste(mem):
    partida_com_erros(mem, [("posicional", "imprecisao")] * 5)
    assert atualizar_progressao(mem, partidas_para_subir=10, limiar_padrao=3) is None


def test_ajustes_tem_limite(mem):
    for _ in range(6):
        partida_com_erros(mem, [GRAVE_PECA] * 3)
        atualizar_progressao(mem, partidas_para_subir=10, limiar_padrao=3)
    _, params = parametros_atuais(mem)
    assert params.profundidade_quiescencia == parametros_do_nivel(1).profundidade_quiescencia + 4


def test_aplicar_ajustes():
    base = parametros_do_nivel(2)
    p = aplicar_ajustes(base, Ajustes(quiescencia_extra=2, fator_ruido=0.5))
    assert p.profundidade == base.profundidade
    assert p.profundidade_quiescencia == base.profundidade_quiescencia + 2
    assert p.ruido_cp == base.ruido_cp / 2


def test_usa_o_outro_ajuste_quando_o_do_padrao_esta_no_maximo(mem):
    mem.registrar_progressao(
        nivel=1, ajustes={"quiescencia_extra": 4, "fator_ruido": 1.0}, motivo="", partida_id=None
    )
    partida_com_erros(mem, [GRAVE_PECA] * 3)  # pede quiescência, que já está no máximo
    motivo = atualizar_progressao(mem, partidas_para_subir=10, limiar_padrao=3)
    assert "ruído" in motivo
    assert mem.progressao_atual().ajustes == {"quiescencia_extra": 4, "fator_ruido": 0.5}


def test_sobe_quando_os_ajustes_se_esgotam(mem):
    mem.registrar_progressao(
        nivel=1, ajustes={"quiescencia_extra": 4, "fator_ruido": 0.25}, motivo="", partida_id=None
    )
    partida_com_erros(mem, [GRAVE_PECA] * 3)
    motivo = atualizar_progressao(mem, partidas_para_subir=10, limiar_padrao=3)
    assert "nível 2" in motivo and "no máximo" in motivo
    assert parametros_atuais(mem) == (2, parametros_do_nivel(2))


def test_subir_ao_esgotar_desligado(mem):
    mem.registrar_progressao(
        nivel=1, ajustes={"quiescencia_extra": 4, "fator_ruido": 0.25}, motivo="", partida_id=None
    )
    partida_com_erros(mem, [GRAVE_PECA] * 3)
    assert (
        atualizar_progressao(mem, partidas_para_subir=10, limiar_padrao=3, subir_ao_esgotar=False)
        is None
    )


def test_nivel_sem_ruido_nao_gasta_ajuste_de_ruido(mem):
    # Nível 4 não tem ruído: erros "posicionais" levam direto à quiescência.
    mem.registrar_progressao(nivel=4, ajustes={}, motivo="", partida_id=None)
    partida_com_erros(mem, [("posicional", "erro")] * 3)
    motivo = atualizar_progressao(mem, partidas_para_subir=10, limiar_padrao=3)
    assert "quiescência" in motivo
