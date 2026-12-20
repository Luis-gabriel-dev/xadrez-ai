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
    assert p["fim"]["anuncio"] == {
        "titulo": "Xeque-mate!",
        "subtitulo": "Você venceu!",
        "tipo": "vitoria",
    }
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
    assert p["fim"]["anuncio"]["titulo"] == "Partida encerrada"
    assert p["fim"]["anuncio"]["tipo"] == "encerrada"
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


def _partida_analisada(mem: Memoria, *, graves: int, lances: int = 40, modo: str = "aprende"):
    pid = mem.registrar_partida(
        pgn="*", resultado="0-1", nivel=1, modo=modo, cor_ia=chess.BLACK, data="2026-12-10"
    )
    mem.registrar_estatisticas(
        pid, lances_ia=lances, erros_graves=graves, erros_graves_repetidos=0, perda_media_cp=50.0
    )
    return pid


def test_progresso_na_tela_inicial(criar):
    s = criar()
    mem = s.jogo.sessao.memoria
    for graves in (4, 4, 2, 0):
        ultima = _partida_analisada(mem, graves=graves)
    _partida_analisada(mem, graves=1, modo="fixo")
    mem.registrar_progressao(nivel=2, ajustes={}, motivo="Subiu.", partida_id=ultima)
    mem.registrar_licao(tipo="peca_pendurada", texto="Eu deixo peças soltas.", erro_ids=[])
    mem.registrar_licao(tipo="mate_perdido", texto="Eu perco mates.", erro_ids=[])
    assert ler(s)["progresso"] is None

    s.comando({"comando": "ver_progresso"})
    assert ler(s)["progresso"] == {"carregando": True, "erro": None}
    s.jogo.tarefas.esperar()
    s.atualizar()  # na tela inicial, o laço também traz o que a thread de trabalho leu
    prog = ler(s)["progresso"]
    assert prog["carregando"] is False and prog["erro"] is None
    assert prog["perfil"] == s.jogo.perfil.nome and prog["total_partidas"] == 5
    assert [p["por_100"] for p in prog["partidas"]] == [10.0, 10.0, 5.0, 0.0, 2.5]
    assert prog["partidas"][0] == {
        "id": 1,
        "data": "2026-12-10",
        "nivel": 1,
        "aprende": True,
        "resultado": "0-1",
        "lances_ia": 40,
        "erros_graves": 4,
        "repetidos": 0,
        "por_100": 10.0,
    }
    assert prog["partidas"][-1]["aprende"] is False
    assert prog["tendencia"] == {"antes": 10.0, "depois": 2.5, "frase": "a IA está errando menos"}
    assert prog["nivel_atual"] == 2 and prog["nome_nivel"] == "Casual"
    assert prog["mudancas"] == [
        {"data": prog["mudancas"][0]["data"], "nivel": 2, "motivo": "Subiu."}
    ]
    assert prog["total_licoes"] == 2
    assert [li["texto"] for li in prog["licoes"]] == ["Eu perco mates.", "Eu deixo peças soltas."]
    assert prog["licoes"][1]["tipo"] == "peça pendurada"

    enviar(s, "fechar_progresso")
    assert ler(s)["progresso"] is None


def test_progresso_mostra_so_as_ultimas_partidas(criar):
    s = criar()
    for i in range(35):
        _partida_analisada(s.jogo.sessao.memoria, graves=i % 3)
    enviar(s, "ver_progresso")
    prog = ler(s)["progresso"]
    assert prog["total_partidas"] == 35
    assert [p["id"] for p in prog["partidas"]] == list(range(6, 36))


def test_progresso_fechado_antes_de_chegar_fica_fechado(criar):
    s = criar()
    s.comando({"comando": "ver_progresso"})
    s.comando({"comando": "fechar_progresso"})
    s.jogo.tarefas.esperar()
    s.atualizar()
    assert ler(s)["progresso"] is None


def test_progresso_na_partida_so_depois_do_fim(criar):
    s = criar("e7e5")
    enviar(s, "jogar")
    with pytest.raises(ErroDeComando, match="depois do fim"):
        s.comando({"comando": "ver_progresso"})
    enviar(s, "clicar", casa="e2")
    enviar(s, "clicar", casa="e4")
    enviar(s, "encerrar")
    enviar(s, "ver_progresso")
    e = ler(s)
    assert e["partida"]["fim"]["analise"].startswith("Análise da IA")
    prog = e["progresso"]
    assert prog["total_partidas"] == 1  # a partida que acabou já entra
    assert prog["partidas"][0]["lances_ia"] == 1

    enviar(s, "nova_partida")
    e = ler(s)
    assert e["tela"] == "inicial" and e["progresso"] is None
    enviar(s, "ver_progresso")
    enviar(s, "jogar")
    assert ler(s)["progresso"] is None


@pytest.mark.parametrize(
    ("motivo", "vencedor", "titulo", "subtitulo", "tipo"),
    [
        ("XEQUE_MATE", chess.BLACK, "Xeque-mate!", "A IA venceu.", "derrota"),
        ("TEMPO", chess.WHITE, "Tempo esgotado!", "Você venceu!", "vitoria"),
        ("TEMPO", None, "Tempo esgotado!", "Empate: quem sobrou", "empate"),
        ("AFOGAMENTO", None, "Empate", "Por afogamento.", "empate"),
        ("REPETICAO", None, "Empate", "Por repetição de posição.", "empate"),
    ],
)
def test_anuncio_do_fim(motivo, vencedor, titulo, subtitulo, tipo):
    from xadrez3d.core.partida import FimDeJogo, MotivoFim
    from xadrez3d.servidor.estado import anuncio_do_fim

    resultado = {chess.WHITE: "1-0", chess.BLACK: "0-1", None: "1/2-1/2"}[vencedor]
    a = anuncio_do_fim(FimDeJogo(MotivoFim[motivo], vencedor, resultado), chess.WHITE)
    assert a["titulo"] == titulo and a["subtitulo"].startswith(subtitulo) and a["tipo"] == tipo


# ---------------------------------------------------------------------- replays


def _gravar_partida(mem: Memoria, *sans: str, cor_ia=chess.BLACK, data="2026-12-10T09:05:00"):
    from xadrez3d.core.partida import Partida

    p = Partida()
    for san in sans:
        p.fazer_lance(p.tabuleiro.parse_san(san))
    fim = p.fim()
    return mem.registrar_partida(
        pgn=p.pgn(),
        resultado=fim.resultado if fim else "*",
        nivel=2,
        modo="fixo",
        cor_ia=cor_ia,
        data=data,
    )


def test_lista_de_replays_e_estrela(criar):
    s = criar()
    mem = s.jogo.sessao.memoria
    _gravar_partida(mem, "e4", "e5", "Nf3")
    mate = _gravar_partida(mem, "f3", "e5", "g4", "Qh4#", data="2026-12-11T20:15:42")
    assert ler(s)["replays"] is None and s.estado()["replay"] is None

    s.comando({"comando": "ver_replays"})
    assert ler(s)["replays"] == {"carregando": True, "erro": None}
    s.jogo.tarefas.esperar()
    s.atualizar()
    lista = ler(s)["replays"]
    assert lista["carregando"] is False and lista["perfil"] == s.jogo.perfil.nome
    assert [i["id"] for i in lista["itens"]] == [mate, 1]  # a mais nova antes
    assert lista["itens"][0] == {
        "id": mate,
        "data": "11/12/2026 20:15",
        "desfecho": "derrota",
        "texto": "A IA venceu",
        "cor_jogador": "brancas",
        "ia": "IA nível 2 (Casual)",
        "lances": 2,
        "abertura": lista["itens"][0]["abertura"],
        "favorita": False,
    }

    enviar(s, "marcar_replay", id=1, favorita=True)
    assert ler(s)["replays"]["itens"][1]["favorita"] is True  # na hora, sem reordenar
    assert mem.partida(1).favorita is True
    enviar(s, "ver_replays")
    assert [i["id"] for i in ler(s)["replays"]["itens"]] == [1, mate]  # favorita antes

    enviar(s, "fechar_replays")
    assert ler(s)["replays"] is None


def test_abrir_replay_da_lista(criar):
    s = criar()
    mate = _gravar_partida(s.jogo.sessao.memoria, "f3", "e5", "g4", "Qh4#")
    enviar(s, "ver_replays")
    s.comando({"comando": "abrir_replay", "id": mate})
    assert ler(s)["replay"] == {"carregando": True, "erro": None}
    s.jogo.tarefas.esperar()
    s.atualizar()
    r = ler(s)["replay"]
    assert r["origem"] == "lista" and r["id"] == mate and r["favorita"] is False
    assert r["titulo"] == "A IA venceu por xeque-mate" and r["desfecho"] == "derrota"
    assert r["detalhes"] == "10/12/2026 09:05 · Você de brancas · IA nível 2 (Casual)"
    assert r["historico"] == ["1. f3 e5", "2. g4 Qh4#"]
    q = r["quadros"]
    assert len(q) == 5
    assert q[0] == {"fen": chess.STARTING_FEN, "ultimo_lance": None, "xeque": None, "som": None}
    assert q[1]["ultimo_lance"]["movimentos"] == [["f2", "f3"]] and q[1]["som"] == "lance"
    assert q[4]["xeque"] == "e1" and q[4]["som"] == "xeque"
    assert q[4]["ultimo_lance"]["san"] == "Qh4#"

    enviar(s, "marcar_replay", id=mate, favorita=True)
    assert ler(s)["replay"]["favorita"] is True
    enviar(s, "fechar_replay")
    e = ler(s)
    assert e["replay"] is None and e["replays"] is not None  # volta para a lista

    enviar(s, "abrir_replay", id=999)
    assert ler(s)["replay"]["erro"].startswith("Não deu para abrir o replay")
    enviar(s, "jogar")
    e = ler(s)
    assert e["replay"] is None and e["replays"] is None


def test_replay_da_partida_que_acabou(criar):
    s = criar("e7e5", "b8c6", "g8f6")
    enviar(s, "jogar")
    with pytest.raises(ErroDeComando, match="depois do fim"):
        s.comando({"comando": "abrir_replay"})
    with pytest.raises(ErroDeComando, match="não vale na tela partida"):
        s.comando({"comando": "ver_replays"})
    for casa in ("e2", "e4", "f1", "c4", "d1", "h5", "h5"):
        enviar(s, "clicar", casa=casa)
    s.comando({"comando": "clicar", "casa": "f7"})  # mate: a análise vai para a fila
    s.comando({"comando": "abrir_replay"})  # antes da análise: ainda sem a estrela
    r = s.estado()["replay"]
    assert r["origem"] == "fim" and r["id"] is None
    assert r["titulo"] == "Você venceu por xeque-mate" and len(r["quadros"]) == 8
    assert r["historico"][-1] == "4. Qxf7#"
    s.jogo.tarefas.esperar()
    s.atualizar()
    r = ler(s)["replay"]
    assert r["id"] == s.jogo.sessao.ultima_partida_id is not None  # gravada: ganha a estrela
    enviar(s, "marcar_replay", id=r["id"], favorita=True)
    assert s.jogo.sessao.memoria.partida(r["id"]).favorita is True
    enviar(s, "fechar_replay")
    assert ler(s)["replay"] is None
    enviar(s, "abrir_replay")
    enviar(s, "nova_partida")
    assert ler(s)["replay"] is None


@pytest.mark.parametrize(
    "campos,erro",
    [({}, "'id'"), ({"id": "3"}, "'id'"), ({"id": True}, "'id'"), ({"id": 1}, "'favorita'")],
)
def test_marcar_replay_invalido(criar, campos, erro):
    with pytest.raises(ErroDeComando, match=erro):
        criar().comando({"comando": "marcar_replay", **campos})


def test_estrela_de_partida_que_nao_existe_volta(criar):
    s = criar()
    enviar(s, "ver_replays")
    s.replays["itens"].append({"id": 42, "favorita": False})
    enviar(s, "marcar_replay", id=42, favorita=True)
    assert s.replays["itens"][-1]["favorita"] is False
