from dataclasses import replace

import chess
import pytest

from xadrez3d import config as modulo_config
from xadrez3d.aplicacao import perfis
from xadrez3d.memory.banco import Memoria, RegistroErro
from xadrez3d.memory.chave import chave_posicao


@pytest.fixture
def config(tmp_path):
    return replace(modulo_config.carregar_config(), pasta_dados=tmp_path)


@pytest.mark.parametrize(
    "nome,chave",
    [
        ("Maria Clara", "maria-clara"),
        ("  João  ", "joao"),
        ("Ana_Beatriz!!", "ana-beatriz"),
        ("Principal", "principal"),
        ("Zé 2", "ze-2"),
    ],
)
def test_chave_do_nome(nome, chave):
    assert perfis.chave_do_nome(nome) == chave


@pytest.mark.parametrize("nome", ["", "   ", "!!!", "x" * 31])
def test_nome_invalido(nome):
    with pytest.raises(ValueError):
        perfis.chave_do_nome(nome)


def test_principal_e_a_pasta_de_dados_de_sempre(config):
    p = perfis.perfil(config, "principal")
    assert p.principal and p.pasta == config.pasta_dados and p.nome_no_pgn == "Jogador"
    assert perfis.config_do_perfil(config, p) == config


def test_criar_perfil_guarda_o_nome_escrito(config):
    p = perfis.criar_perfil(config, "Maria Clara")
    assert p.pasta == config.pasta_dados / "perfis" / "maria-clara"
    assert p.pasta.is_dir() and p.nome == "Maria Clara" and p.nome_no_pgn == "Maria Clara"
    # Escrito de outro jeito, é o mesmo perfil, com o nome da primeira vez.
    assert perfis.perfil(config, "maria clara").nome == "Maria Clara"
    assert perfis.existe(config, "MARIA CLARA")
    assert not perfis.existe(config, "Pedro")


def test_listar_perfis_principal_primeiro(config):
    assert [p.chave for p in perfis.listar_perfis(config)] == ["principal"]
    perfis.criar_perfil(config, "Zeca")
    perfis.criar_perfil(config, "Ana")
    (config.pasta_dados / "perfis" / "___").mkdir()  # pasta estranha, criada à mão
    assert [p.nome for p in perfis.listar_perfis(config)] == ["Principal", "Ana", "Zeca"]


def test_config_do_perfil_separa_banco_e_partidas(config):
    p = perfis.criar_perfil(config, "Ana")
    c = perfis.config_do_perfil(config, p)
    assert c.caminho_banco == p.pasta / "xadrez.db"
    assert c.pasta_partidas == p.pasta / "partidas"


def test_memoria_de_um_perfil_nao_aparece_no_outro(config):
    ana = perfis.config_do_perfil(config, perfis.criar_perfil(config, "Ana"))
    b = chess.Board()
    erro = RegistroErro(
        chave_posicao(b), b.fen(), chess.Move.from_uci("f2f3"), None, 400, "erro_grave", "x"
    )
    with Memoria(ana.caminho_banco) as m:
        pid = m.registrar_partida(pgn="*", resultado="*", nivel=1, modo="fixo", cor_ia=chess.BLACK)
        m.registrar_erro(pid, erro)
    with Memoria(config.caminho_banco) as principal:
        assert principal.erros_na_posicao(chave_posicao(b)) == []
    with Memoria(ana.caminho_banco) as m:
        assert len(m.erros_na_posicao(chave_posicao(b))) == 1


def test_linhas_perfis(config):
    ana = perfis.config_do_perfil(config, perfis.criar_perfil(config, "Ana"))
    with Memoria(ana.caminho_banco) as m:
        m.registrar_partida(pgn="*", resultado="*", nivel=1, modo="fixo", cor_ia=chess.BLACK)
    linhas = perfis.linhas_perfis(config)
    assert "  Principal: nenhuma partida ainda" in linhas
    esperado = "  Ana: 1 partida(s), IA que aprende no nível 1"
    assert any(linha.startswith(esperado) for linha in linhas)
