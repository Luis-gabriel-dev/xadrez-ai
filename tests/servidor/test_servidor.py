"""O servidor da Godot sem rede: comandos entram como dicionários e o estado sai em JSON.

A IA é roteirizada e a análise usa um avaliador falso; `tarefas.esperar()` faz o papel do
laço do servidor."""

import json
from dataclasses import replace

import chess
import pytest

from xadrez3d.aplicacao.controlador import Mensagem
from xadrez3d.aplicacao.jogo import Escolhas, Jogo
from xadrez3d.aplicacao.sessao import Sessao
from xadrez3d.aplicacao.tarefas import Tarefas
from xadrez3d.config import carregar_config
from xadrez3d.memory.banco import Memoria
from xadrez3d.servidor.servidor import ErroDeComando, Servidor

from ..analysis.avaliador_falso import AvaliadorFalso


def roteiro(*lances_uci):
    fila = [chess.Move.from_uci(u) for u in lances_uci]
    return lambda tabuleiro, params, rng, memoria: fila.pop(0)


@pytest.fixture
def criar(tmp_path):
    abertos = []

    def fazer(*lances_ia, fen=None, **extra):
        config = replace(carregar_config(), pasta_dados=tmp_path)
        mem = Memoria(":memory:")
        sessao = Sessao(config, mem, criar_avaliador=AvaliadorFalso)
        jogo = Jogo(sessao, Tarefas(), fen=fen, escolher=roteiro(*lances_ia))
        abertos.append(jogo)
        return Servidor(jogo, **extra)

    yield fazer
    for jogo in abertos:
        jogo.fechar()


def enviar(s: Servidor, comando: str, **campos) -> None:
    s.comando({"comando": comando, **campos})
    s.jogo.tarefas.esperar()
    s.atualizar()


def ler(s: Servidor) -> dict:
    texto = s.mensagem()
    assert texto is not None, "o estado devia ter mudado"
    return json.loads(texto)


def test_tela_inicial_com_as_opcoes(criar):
    s = criar()
    e = ler(s)
    assert e["tipo"] == "estado" and e["protocolo"] == 1 and e["versao"] == 1
    assert e["tela"] == "inicial" and e["partida"] is None
    ini = e["inicial"]
    assert ini["escolhas"] == {
        "cor": "brancas",
        "nivel": 1,
        "iniciante": False,
        "perfil": "principal",
        "relogio": None,
    }
    assert [n["valor"] for n in ini["niveis"]] == [1, 2, 3, 4, 5, None]
    assert ini["niveis"][-1]["nome"] == "IA que aprende"
    assert [r["valor"] for r in ini["relogios"]] == [None, "5+3", "10+5", "15+10"]
    assert ini["perfis"][0]["chave"] == "principal"
    assert s.mensagem() is None  # nada mudou: nada a mandar
    s.reenviar()
    assert ler(s)["versao"] == 2


def test_escolher_e_criar_perfil(criar):
    s = criar()
    enviar(s, "escolher", cor="pretas", nivel=None, relogio="10+5", iniciante=True)
    assert s.escolhas == Escolhas(cor=chess.BLACK, nivel=None, iniciante=True, relogio="10+5")
    enviar(s, "criar_perfil", nome="Maria Clara")
    ini = ler(s)["inicial"]
    assert ini["escolhas"]["perfil"] == "maria-clara" and ini["erro"] is None
    assert any(p["nome"] == "Maria Clara" for p in ini["perfis"])
    enviar(s, "criar_perfil", nome="!!!")
    assert ler(s)["inicial"]["erro"].startswith("O nome do perfil precisa")
    enviar(s, "escolher", perfil="principal")
    assert s.escolhas.perfil == "principal"


@pytest.mark.parametrize(
    "campos,erro",
    [
        ({"cor": "azul"}, "cor"),
        ({"nivel": 9}, "nível"),
        ({"relogio": "3+2"}, "relógio"),
        ({"perfil": "ninguem"}, "perfil inexistente"),
        ({"perfil": "!!"}, "perfil inexistente"),
        ({"tema": "escuro"}, "escolha desconhecida"),
    ],
)
def test_escolhas_invalidas(criar, campos, erro):
    with pytest.raises(ErroDeComando, match=erro):
        criar().comando({"comando": "escolher", **campos})


def test_comandos_invalidos(criar):
    s = criar()
    with pytest.raises(ErroDeComando, match="precisa ser"):
        s.comando(["clicar"])
    with pytest.raises(ErroDeComando, match="desconhecido"):
        s.comando({"comando": "voar"})
    with pytest.raises(ErroDeComando, match="não vale na tela inicial"):
        s.comando({"comando": "clicar", "casa": "e2"})
    enviar(s, "jogar")
    with pytest.raises(ErroDeComando, match="não vale na tela partida"):
        s.comando({"comando": "jogar"})
    with pytest.raises(ErroDeComando, match="casa inválida"):
        s.comando({"comando": "clicar", "casa": "z9"})
    with pytest.raises(ErroDeComando, match="precisa de 'casa'"):
        s.comando({"comando": "clicar"})
    with pytest.raises(ErroDeComando, match="encerre a partida"):
        s.comando({"comando": "nova_partida"})


def test_partida_inteira_pelo_protocolo(criar):
    abertos = []
    s = criar("e7e5", "b8c6", "g8f6", abrir_navegador=abertos.append)
    ler(s)
    enviar(s, "jogar")
    p = ler(s)["partida"]
    assert p["fen"] == chess.STARTING_FEN and p["cor_jogador"] == "brancas"
    assert p["situacao"] == "Sua vez" and p["ultimo_lance"] is None and p["fim"] is None

    enviar(s, "clicar", casa="e2")
    p = ler(s)["partida"]
    assert p["selecionada"] == "e2" and p["destinos"] == {"e3": "normal", "e4": "normal"}

    enviar(s, "clicar", casa="e4")
    e = ler(s)
    p = e["partida"]
    assert e["sons"] == ["lance", "lance"]  # o seu lance e a resposta da IA
    assert p["ultimo_lance"] == {
        "uci": "e7e5",
        "san": "e5",
        "movimentos": [["e7", "e5"]],
        "capturada": None,
        "promocao": None,
    }
    assert p["historico"] == ["1. e4 e5"] and p["selecionada"] is None

    for casa in ("f1", "c4", "d1", "h5", "h5", "f7"):
        enviar(s, "clicar", casa=casa)
    e = ler(s)
    p = e["partida"]
    assert e["sons"][-2:] == ["xeque", "fim"]
    assert p["fim"]["resultado"] == "1-0" and "xeque-mate" in p["fim"]["descricao"]
    assert p["ultimo_lance"]["capturada"] == "f7"
    assert p["xeque"] == "e8" and not p["vez_do_jogador"]
    assert p["fim"]["analise"].startswith("Análise da IA")
    assert p["fim"]["pode_pedir_resumo"]

    enviar(s, "resumo")
    p = ler(s)["partida"]
    assert p["fim"]["resumo"][0].startswith("Resumo da partida")

    enviar(s, "lichess")
    assert abertos and abertos[0].startswith("https://lichess.org/analysis/pgn/")

    enviar(s, "nova_partida")
    e = ler(s)
    assert e["tela"] == "inicial" and e["inicial"]["escolhas"]["cor"] == "brancas"


def test_promocao_e_cancelar(criar):
    s = criar("a2a1", fen="8/P7/8/8/8/8/k7/4K3 w - - 0 1")
    enviar(s, "jogar")
    enviar(s, "clicar", casa="a7")
    assert ler(s)["partida"]["destinos"] == {"a8": "promocao"}
    enviar(s, "clicar", casa="a8")
    p = ler(s)["partida"]
    assert p["promocao"] and p["opcoes_promocao"] == ["dama", "torre", "bispo", "cavalo"]
    assert p["situacao"] == "Escolha a peça da promoção" and p["bloqueado"]
    enviar(s, "cancelar_promocao")
    p = ler(s)["partida"]
    assert not p["promocao"] and p["selecionada"] == "a7"  # o peão continua escolhido
    enviar(s, "clicar", casa="a8")
    with pytest.raises(ErroDeComando, match="peça da promoção"):
        s.comando({"comando": "promover", "peca": "rei"})
    s.jogo.controlador.mensagens.clear()
    s.comando({"comando": "promover", "peca": "cavalo"})
    p = ler(s)["partida"]
    assert p["historico"][0].startswith("1. a8=N")


def test_roque_manda_o_rei_e_a_torre(criar):
    s = criar("a7a6", fen="r3k2r/p7/8/8/8/8/8/R3K2R w KQkq - 0 1")
    enviar(s, "jogar")
    enviar(s, "clicar", casa="e1")
    assert ler(s)["partida"]["destinos"]["g1"] == "roque"
    s.comando({"comando": "clicar", "casa": "g1"})  # sem esperar: a IA ainda pensa
    e = ler(s)
    assert e["sons"] == ["roque"] and e["partida"]["pensando"]
    assert e["partida"]["situacao"] == "IA pensando"
    assert e["partida"]["ultimo_lance"]["movimentos"] == [["e1", "g1"], ["h1", "f1"]]


def test_desfazer_encerrar_e_aviso_pendente(criar):
    s = criar("e7e5", "b8c6")
    enviar(s, "jogar")
    for casa in ("e2", "e4"):
        enviar(s, "clicar", casa=casa)
    c = s.jogo.controlador
    c.confirmacao = (chess.Move.from_uci("d2d4"), "Tem certeza? Esse lance entrega um peão.")
    assert ler(s)["partida"]["aviso"].startswith("Tem certeza?")
    c.confirmacao = None
    enviar(s, "desfazer")
    p = ler(s)["partida"]
    assert p["historico"] == [] and p["ultimo_lance"] is None and p["aviso"] is None
    enviar(s, "encerrar")
    p = ler(s)["partida"]
    assert p["fim"]["descricao"] == "Partida encerrada."
    assert p["fim"]["analise"] == "Partida sem lances: nada para analisar."
    assert not p["fim"]["pode_abrir_lichess"]


def test_comeca_direto_na_partida_e_sair(criar):
    s = criar(escolhas=Escolhas(cor=chess.BLACK), partida_ja=True)
    assert s.tela == "partida" and s.jogo.controlador.cor_jogador == chess.BLACK
    s.comando({"comando": "sair"})
    assert s.saindo


def test_mensagens_numeradas_pela_posicao_na_partida(criar):
    """O `n` de cada fala não muda quando chegam outras, nem quando o texto se repete:
    é por ele que a tela sabe qual fala é nova (e some com ela depois de um tempo)."""
    s = criar()
    enviar(s, "jogar")
    c = s.jogo.controlador
    c.mensagens.clear()
    for _ in range(25):
        c.mensagens.append(Mensagem("A dica é do modo iniciante.", "info"))
    mensagens = ler(s)["partida"]["mensagens"]
    assert len(mensagens) == 20
    assert [m["n"] for m in mensagens] == list(range(5, 25))
    assert mensagens[-1] == {"n": 24, "texto": "A dica é do modo iniciante.", "tipo": "info"}
