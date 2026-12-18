"""A troca de perfil no jogo 3D, sem abrir janela (só a parte que não cria entidades)."""

from dataclasses import replace

import pytest

from xadrez3d import config as modulo_config
from xadrez3d.aplicacao import perfis
from xadrez3d.aplicacao.sessao import Sessao
from xadrez3d.aplicacao.tarefas import Tarefas
from xadrez3d.memory.banco import Memoria
from xadrez3d.ui_3d.app import Jogo


@pytest.fixture
def tarefas():
    t = Tarefas()
    yield t
    t.fechar()


def test_trocar_perfil_abre_o_banco_novo_e_fecha_o_antigo(tmp_path, tarefas):
    base = replace(modulo_config.carregar_config(), pasta_dados=tmp_path)
    principal = perfis.perfil(base, perfis.PRINCIPAL)
    sessao = Sessao(base, Memoria(base.caminho_banco))

    def abrir(p):
        c = perfis.config_do_perfil(base, p)
        return Sessao(c, Memoria(c.caminho_banco))

    jogo = Jogo(sessao, tarefas, config_base=base, perfil=principal, abrir_perfil=abrir)
    jogo.trocar_perfil("principal")  # o mesmo: nada muda
    assert jogo.sessao is sessao

    jogo.trocar_perfil("ana")
    tarefas.esperar()
    assert jogo.perfil.chave == "ana"
    assert jogo.config.pasta_dados == tmp_path / "perfis" / "ana"
    assert jogo.sessao.memoria.total_partidas() == 0
    with pytest.raises(Exception, match="closed"):
        sessao.memoria.total_partidas()  # o banco antigo fechou na thread de trabalho

    jogo.fechar()
    with pytest.raises(Exception, match="closed"):
        jogo.sessao.memoria.total_partidas()
