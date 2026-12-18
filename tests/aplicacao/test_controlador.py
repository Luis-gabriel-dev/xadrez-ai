"""O jogo das telas 3D jogado só com cliques, sem abrir janela.

A IA roda de verdade na thread de trabalho; `tarefas.esperar()` faz o papel do `update()`
da tela, que traz os resultados pela fila."""

import random
import threading

import chess
import pytest

from xadrez3d.aplicacao.assistente import Assistente
from xadrez3d.aplicacao.controlador import Controlador, Mensagem, historico_san
from xadrez3d.aplicacao.sessao import Forca
from xadrez3d.aplicacao.tarefas import Tarefas
from xadrez3d.config import ConfigIniciante
from xadrez3d.engine.niveis import parametros_do_nivel
from xadrez3d.tutor.tutor import Tutor

from ..analysis.avaliador_falso import AvaliadorFalso

M = chess.Move.from_uci
S = chess.parse_square
NIVEL_1 = Forca("fixo", 1, parametros_do_nivel(1))


def motor_roteirizado(*lances_uci):
    fila = [M(u) for u in lances_uci]
    return lambda tabuleiro, params, rng, memoria: fila.pop(0)


@pytest.fixture
def tarefas():
    t = Tarefas()
    yield t
    t.fechar()


def criar(tarefas, *lances_ia, cor=chess.WHITE, **extra):
    c = Controlador(
        forca=NIVEL_1,
        cor_jogador=cor,
        tarefas=tarefas,
        escolher=motor_roteirizado(*lances_ia),
        rng=random.Random(0),
        **extra,
    )
    c.iniciar()
    tarefas.esperar()
    return c


def clicar(c, *casas):
    for casa in casas:
        c.clicar(S(casa))
        c.tarefas.esperar()


def assistente(avaliador=None, **config):
    return Assistente(avaliador or AvaliadorFalso(), Tutor(None), ConfigIniciante(**config))


def test_mate_do_pastor_so_com_cliques(tarefas, tmp_path):
    analisadas = []

    def ao_terminar(partida):
        analisadas.append((threading.get_ident(), partida.fim().resultado))
        return ["Análise: ok"]

    c = criar(tarefas, "e7e5", "b8c6", "g8f6", pasta_partidas=tmp_path, ao_terminar=ao_terminar)
    clicar(c, "e2", "e4", "f1", "c4", "d1", "h5", "h5", "f7")
    assert c.encerrada and c.fim.resultado == "1-0"
    assert c.historico == ["1. e4 e5", "2. Bc4 Nc6", "3. Qh5 Nf6", "4. Qxf7#"]
    assert c.caminho_pgn is not None and c.caminho_pgn.exists()
    assert analisadas and analisadas[0][0] != threading.get_ident()
    assert c.linhas_fim == ["Análise: ok"] and not c.analisando
    clicar(c, "e4")  # acabou: clique não faz nada
    assert c.selecionada is None


def test_destinos_e_selecao(tarefas):
    c = criar(tarefas)
    clicar(c, "g1")
    assert c.selecionada == chess.G1
    assert c.tipos_dos_destinos() == {chess.F3: "normal", chess.H3: "normal"}
    assert c.texto_selecao == []  # sem o modo iniciante, só o destaque
    clicar(c, "b1")  # outra peça sua troca a escolha
    assert c.selecionada == chess.B1
    clicar(c, "b1")  # a mesma peça de novo desfaz a escolha
    assert c.selecionada is None
    clicar(c, "e7")  # peça do adversário não seleciona
    assert c.selecionada is None
    clicar(c, "g1", "e5")  # casa que não é destino desfaz a escolha
    assert c.selecionada is None and not c.partida.lances


def test_roque_e_en_passant_destacados(tarefas):
    c = criar(
        tarefas, "d7d5", fen="r3k2r/pppppppp/8/4P3/8/8/PPPP1PPP/R3K2R b KQkq - 0 1", cor=chess.WHITE
    )
    # a IA (pretas) começa: d5, e o en passant fica disponível
    clicar(c, "e5")
    assert c.tipos_dos_destinos()[chess.D6] == "captura"
    clicar(c, "e1")
    tipos = c.tipos_dos_destinos()
    assert tipos[chess.G1] == "roque" and tipos[chess.C1] == "roque"


def test_promocao_escolhe_a_peca(tarefas):
    c = criar(tarefas, "g7f7", fen="8/4P1k1/8/8/8/8/6K1/8 w - - 0 1")
    clicar(c, "e7")
    assert c.tipos_dos_destinos() == {chess.E8: "promocao"}
    clicar(c, "e8")
    assert c.promocao is not None and c.bloqueado and not c.partida.lances
    c.escolher_promocao(chess.ROOK)
    tarefas.esperar()
    assert c.partida.lances[0] == M("e7e8r")
    assert c.partida.lances[1] == M("g7f7")


def test_cancelar_promocao(tarefas):
    c = criar(tarefas, fen="8/4P1k1/8/8/8/8/6K1/8 w - - 0 1")
    clicar(c, "e7", "e8")
    c.cancelar_promocao()
    assert c.promocao is None and not c.bloqueado and not c.partida.lances


def test_cliques_bloqueados_enquanto_a_ia_pensa(tarefas):
    liberar = threading.Event()

    def ia_lenta(tabuleiro, params, rng, memoria):
        liberar.wait(5)
        return M("e7e5")

    c = Controlador(forca=NIVEL_1, cor_jogador=chess.WHITE, tarefas=tarefas, escolher=ia_lenta)
    c.iniciar()
    c.clicar(S("e2"))
    c.clicar(S("e4"))
    assert c.pensando and c.bloqueado
    c.clicar(S("g1"))
    assert c.selecionada is None  # ignorado
    assert c.desfazer() is False
    c.atualizar()
    assert len(c.partida.lances) == 1  # a resposta só entra quando a fila é processada
    liberar.set()
    tarefas.esperar()
    assert not c.pensando and c.partida.lances[-1] == M("e7e5")


def test_ia_comeca_quando_o_jogador_e_de_pretas(tarefas):
    c = criar(tarefas, "e2e4", cor=chess.BLACK)
    assert c.partida.lances == [M("e2e4")]
    assert c.vez_do_jogador
    v = c.versao
    clicar(c, "e7", "e5")
    assert c.versao > v


def test_desfazer(tarefas):
    c = criar(tarefas, "e7e5")
    clicar(c, "e2", "e4")
    v = c.versao
    assert c.desfazer() is True
    assert c.partida.lances == [] and c.versao > v and c.ultimo is None
    assert c.desfazer() is False
    assert c.mensagens[-1].texto == "Não há lance seu para desfazer."


def test_aviso_antes_de_entregar_a_dama(tarefas):
    antes = chess.Board()
    for san in ("e4", "a6", "Qh5", "Nc6"):
        antes.push_san(san)
    depois = antes.copy()
    depois.push_san("Qxf7+")
    av = AvaliadorFalso()
    av.definir(antes, 0, "f1c4")
    av.definir(depois, -800, "e8f7")
    tocados = []
    c = criar(tarefas, "a7a6", "b8c6", "e8f7", assistente=assistente(av), tocar=tocados.append)
    clicar(c, "e2", "e4", "d1", "h5")
    clicar(c, "h5", "f7")
    assert c.confirmacao is not None
    assert tocados[-1] == "aviso"
    lance, texto = c.confirmacao
    assert texto.startswith("Tem certeza? Esse lance deixa sua dama em f7 sem defesa")
    assert c.bloqueado
    c.responder_aviso(False)
    assert c.confirmacao is None and len(c.partida.lances) == 4
    assert c.mensagens[-1].texto.startswith("Lance cancelado")
    clicar(c, "h5", "f7")
    c.responder_aviso(True)
    tarefas.esperar()
    assert c.partida.lances[4] == M("h5f7") and c.partida.lances[5] == M("e8f7")


def test_iniciante_explica_os_destinos(tarefas):
    c = criar(
        tarefas,
        assistente=assistente(),
        fen="r1bqk1nr/pppp1ppp/2n5/2b1p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4",
    )
    clicar(c, "e1")
    assert "  g1: roque pequeno (o rei vai para g1 e a torre de h1 para f1)" in c.texto_selecao


def test_tatica_da_ia_vira_mensagem(tarefas):
    c = criar(tarefas, "b4c2", assistente=assistente(), fen="4k3/8/8/8/1n6/8/7P/R3K3 w - - 0 1")
    clicar(c, "h2", "h3")
    taticas = [m for m in c.mensagens if m.tipo == "tatica"]
    assert taticas and taticas[0].texto.startswith("Cuidado: garfo!")


def test_dica_e_explicar(tarefas):
    av = AvaliadorFalso()
    av.definir(chess.Board(), 30, "g1f3")
    c = criar(tarefas, "e7e5", assistente=assistente(av))
    c.pedir_dica()
    tarefas.esperar()
    assert c.mensagens[-1].texto.startswith("Dica 1 de 3: Olhe para o seu cavalo em g1.")
    clicar(c, "g1", "f3")
    c.explicar()
    tarefas.esperar()
    assert c.mensagens[-1].texto.startswith("A IA jogou e5")


def test_sem_modo_iniciante_dica_avisa(tarefas):
    c = criar(tarefas)
    c.pedir_dica()
    c.explicar()
    assert [m.tipo for m in c.mensagens] == ["info", "info"]


def test_personalidade_fala_pela_fila(tarefas):
    class PersonalidadeFalsa:
        def inicio(self, nivel):
            return f"Vamos lá ({nivel})."

        def depois_do_lance_da_ia(self, antes, lance):
            return "Já errei aqui antes."

    c = criar(tarefas, "e7e5", personalidade=PersonalidadeFalsa())
    assert c.mensagens[0].texto == "Vamos lá (IA nível 1 (Iniciante))."
    clicar(c, "e2", "e4")
    assert c.mensagens[-1].texto == "Já errei aqui antes." and c.mensagens[-1].tipo == "ia"


def test_encerrar_com_a_ia_pensando_descarta_o_lance(tarefas, tmp_path):
    liberar = threading.Event()

    def ia_lenta(tabuleiro, params, rng, memoria):
        liberar.wait(5)
        return M("e7e5")

    c = Controlador(
        forca=NIVEL_1,
        cor_jogador=chess.WHITE,
        tarefas=tarefas,
        escolher=ia_lenta,
        pasta_partidas=tmp_path,
        ao_terminar=lambda p: ["analisada"],
    )
    c.iniciar()
    c.clicar(S("e2"))
    c.clicar(S("e4"))
    c.encerrar()
    liberar.set()
    tarefas.esperar()
    assert c.encerrada and c.partida.lances == [M("e2e4")]
    assert c.linhas_fim == ["analisada"]


def test_resumo(tarefas):
    c = criar(tarefas, "e7e5", resumir=lambda: ["linha 1", "linha 2"], ao_terminar=lambda p: ["ok"])
    clicar(c, "e2", "e4")
    c.encerrar()
    tarefas.esperar()
    c.pedir_resumo()
    tarefas.esperar()
    assert c.resumo == ["linha 1", "linha 2"]


def test_historico_que_comeca_com_as_pretas():
    b = chess.Board("rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1")
    for san in ("e5", "Nf3", "Nc6"):
        b.push_san(san)
    assert historico_san(b) == ["1... e5", "2. Nf3 Nc6"]


def test_destinos_simples_numa_linha_so(tarefas):
    c = criar(tarefas, assistente=assistente(), fen="4q3/8/8/4k3/8/8/8/R5K1 w - - 0 1")
    clicar(c, "a1")
    assert c.texto_selecao[0] == "A torre em a1 pode ir para:"
    assert c.texto_selecao[1] == "  a2, a3, a4, a6, a7, a8, b1, c1, d1, f1"
    assert "  a5: xeque" in c.texto_selecao and "  e1: xeque" in c.texto_selecao
    assert c.texto_selecao[-1] == "Clique no destino (ou em outra peça sua)."


def test_nome_da_abertura_vira_mensagem(tarefas):
    c = criar(tarefas, "c7c5", "d7d6")
    clicar(c, "e2", "e4")
    assert c.abertura == "Defesa Siciliana"
    clicar(c, "g1", "f3")
    # Um nome mais preciso troca a fala anterior, em vez de encher o balão.
    aberturas = [m.texto for m in c.mensagens if m.tipo == "abertura"]
    assert aberturas == ["Abertura: Defesa Siciliana."]
    c.desfazer()
    c.desfazer()
    assert c.abertura is None


def test_nome_do_perfil_no_pgn(tarefas, tmp_path):
    c = criar(tarefas, "e7e5", cor=chess.WHITE, pasta_partidas=tmp_path, nome_jogador="Ana")
    clicar(c, "e2", "e4")
    c.encerrar()
    assert '[White "Ana"]' in c.caminho_pgn.read_text(encoding="utf-8")


class HoraFalsa:
    def __init__(self) -> None:
        self.agora = 0.0

    def __call__(self) -> float:
        return self.agora


def test_relogio_no_3d_jogador_perde_por_tempo(tarefas, tmp_path):
    from xadrez3d.core.partida import MotivoFim
    from xadrez3d.core.relogio import ControleDeTempo, Relogio

    hora = HoraFalsa()
    relogio = Relogio(ControleDeTempo.ler("1+2"), agora=hora)
    c = criar(tarefas, "e7e5", relogio=relogio, pasta_partidas=tmp_path)
    hora.agora = 10
    clicar(c, "e2", "e4")
    assert c.tempos() == (52, 62)  # 60 - 10 + 2 de incremento; a IA jogou na hora (+2)
    hora.agora = 70
    c.atualizar()
    assert c.encerrada and c.fim.motivo == MotivoFim.TEMPO and c.fim.vencedor == chess.BLACK
    assert '[TimeControl "60+2"]' in c.caminho_pgn.read_text(encoding="utf-8")
    clicar(c, "g1", "f3")
    assert len(c.partida.lances) == 2


def test_relogio_no_3d_lance_da_ia_depois_do_tempo_nao_vale(tarefas):
    from xadrez3d.core.relogio import ControleDeTempo, Relogio

    hora = HoraFalsa()

    def ia_lenta(tabuleiro, params, rng, memoria):
        hora.agora += 100
        return M("e7e5")

    relogio = Relogio(ControleDeTempo.ler("1+0"), agora=hora)
    c = Controlador(
        forca=NIVEL_1, cor_jogador=chess.WHITE, tarefas=tarefas, escolher=ia_lenta, relogio=relogio
    )
    c.iniciar()
    clicar(c, "e2", "e4")
    assert c.encerrada and c.fim.vencedor == chess.WHITE
    assert c.partida.lances == [M("e2e4")]


def test_nome_da_abertura_nao_troca_fala_de_outro_tipo(tarefas):
    c = criar(tarefas, "c7c5", "c7c5")
    clicar(c, "e2", "e4")
    c.mensagens.append(Mensagem("Boa!", "tutor"))  # outra fala entrou depois
    c.desfazer()
    clicar(c, "e2", "e4")
    tipos = [m.tipo for m in c.mensagens]
    assert tipos == ["abertura", "tutor", "abertura"]


def test_sons_dos_lances_e_do_fim(tarefas):
    tocados = []
    c = criar(tarefas, "e7e5", "b8c6", "g8f6", tocar=tocados.append)
    clicar(c, "e2", "e4", "f1", "c4", "d1", "h5", "h5", "f7")
    assert tocados == ["lance"] * 6 + ["xeque", "fim"]


def test_som_de_captura_e_de_desfazer_nao_toca(tarefas):
    tocados = []
    c = criar(tarefas, "d7d5", "d8d5", tocar=tocados.append)
    clicar(c, "e2", "e4", "e4", "d5")
    assert tocados == ["lance", "lance", "captura", "captura"]
    c.desfazer()
    assert len(tocados) == 4


def test_aviso_de_pouco_tempo_toca_uma_vez(tarefas):
    from xadrez3d.core.relogio import ControleDeTempo, Relogio

    hora = HoraFalsa()
    tocados = []
    relogio = Relogio(ControleDeTempo.ler("1+0"), agora=hora)
    c = criar(tarefas, relogio=relogio, tocar=tocados.append)
    hora.agora = 49
    c.atualizar()
    assert tocados == []
    hora.agora = 51
    c.atualizar()
    c.atualizar()
    assert tocados == ["aviso"]
    hora.agora = 61
    c.atualizar()
    assert tocados == ["aviso", "fim"]
