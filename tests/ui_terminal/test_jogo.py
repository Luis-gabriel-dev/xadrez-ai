"""Testes do laço da partida com entrada simulada e um motor falso, rápido e previsível."""

import random

import chess
import chess.pgn

from xadrez3d.aplicacao.sessao import Forca
from xadrez3d.core.partida import MotivoFim
from xadrez3d.engine.niveis import parametros_do_nivel
from xadrez3d.ui_terminal.jogo import JogoTerminal

NIVEL_1 = Forca("fixo", 1, parametros_do_nivel(1))


class Roteiro:
    """Entrada simulada: devolve as linhas em ordem; acabou o roteiro, é EOF."""

    def __init__(self, *linhas: str) -> None:
        self.linhas = list(linhas)

    def __call__(self, _prompt: str) -> str:
        if not self.linhas:
            raise EOFError
        return self.linhas.pop(0)


def motor_roteirizado(*lances_uci: str):
    fila = [chess.Move.from_uci(u) for u in lances_uci]

    def escolher(tabuleiro: chess.Board, params, rng: random.Random, memoria) -> chess.Move:
        return fila.pop(0)

    return escolher


def criar_jogo(tmp_path, entrada, escolher, cor=chess.WHITE, fen=None, **extra):
    saida: list[str] = []
    jogo = JogoTerminal(
        forca=NIVEL_1,
        cor_jogador=cor,
        pasta_partidas=tmp_path,
        entrada=entrada,
        saida=saida.append,
        escolher=escolher,
        rng=random.Random(0),
        fen=fen,
        **extra,
    )
    return jogo, saida


def test_partida_ate_o_mate_e_salva_pgn(tmp_path):
    # Mate do pastor: o jogador (brancas) dá mate, a IA joga lances roteirizados.
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("e4", "Bc4", "Qh5", "Qxf7#"),
        motor_roteirizado("e7e5", "b8c6", "g8f6"),
    )
    fim = jogo.rodar()
    assert fim.motivo == MotivoFim.XEQUE_MATE
    assert fim.vencedor == chess.WHITE
    assert "Vitória das brancas por xeque-mate." in saida
    with open(jogo.caminho_pgn, encoding="utf-8") as f:
        pgn = chess.pgn.read_game(f)
    assert pgn.headers["Result"] == "1-0"
    assert pgn.headers["NivelIA"] == "1"
    assert pgn.headers["Black"].startswith("IA")


def test_ia_comeca_quando_jogador_e_pretas(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path, Roteiro("e5", "sair"), motor_roteirizado("e2e4", "g1f3"), cor=chess.BLACK
    )
    jogo.rodar()
    assert [m.uci() for m in jogo.partida.lances] == ["e2e4", "e7e5", "g1f3"]
    assert "IA jogou e4" in saida


def test_entrada_invalida_nao_quebra_o_jogo(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path, Roteiro("xyz", "e5", "e4", "sair"), motor_roteirizado("e7e5")
    )
    jogo.rodar()
    assert [m.uci() for m in jogo.partida.lances] == ["e2e4", "e7e5"]
    assert any("Não entendi 'xyz'" in s for s in saida)
    assert any("e5 não" in s or "Não entendi 'e5'" in s for s in saida)


def test_desfazer_volta_lance_do_jogador_e_da_ia(tmp_path):
    jogo, _ = criar_jogo(
        tmp_path,
        Roteiro("e4", "desfazer", "d4", "sair"),
        motor_roteirizado("e7e5", "d7d5"),
    )
    jogo.rodar()
    assert [m.uci() for m in jogo.partida.lances] == ["d2d4", "d7d5"]


def test_desfazer_sem_lance_do_jogador(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path, Roteiro("desfazer", "sair"), motor_roteirizado("e2e4"), cor=chess.BLACK
    )
    jogo.rodar()
    assert "Não há lance seu para desfazer." in saida
    assert [m.uci() for m in jogo.partida.lances] == ["e2e4"]


def test_comando_lances_lista_os_legais(tmp_path):
    jogo, saida = criar_jogo(tmp_path, Roteiro("lances", "sair"), motor_roteirizado())
    jogo.rodar()
    assert any(s.startswith("Lances legais (20)") for s in saida)


def test_sair_sem_lances_nao_salva(tmp_path):
    jogo, saida = criar_jogo(tmp_path, Roteiro("sair"), motor_roteirizado())
    assert jogo.rodar() is None
    assert jogo.caminho_pgn is None
    assert "Partida encerrada pelo jogador." in saida


def test_eof_encerra_e_salva_partida_em_andamento(tmp_path):
    jogo, _ = criar_jogo(tmp_path, Roteiro("e4"), motor_roteirizado("e7e5"))
    assert jogo.rodar() is None
    with open(jogo.caminho_pgn, encoding="utf-8") as f:
        assert chess.pgn.read_game(f).headers["Result"] == "*"


def test_partida_completa_contra_o_motor_de_verdade(tmp_path):
    # Jogador "burro" que sempre joga o primeiro lance da lista contra a IA nível 1.
    # Prova que o laço chega ao fim sem travar.
    class PrimeiroLegal:
        def __init__(self) -> None:
            self.jogo: JogoTerminal | None = None

        def __call__(self, _prompt: str) -> str:
            t = self.jogo.partida.tabuleiro
            return sorted(m.uci() for m in t.legal_moves)[0]

    entrada = PrimeiroLegal()
    from xadrez3d.engine.motor import escolher_lance

    jogo, _ = criar_jogo(tmp_path, entrada, escolher_lance)
    entrada.jogo = jogo
    fim = jogo.rodar()
    assert fim is not None
    assert jogo.caminho_pgn.exists()


def test_ao_terminar_e_chamado_com_a_partida(tmp_path):
    vistas = []

    def ao_terminar(partida):
        vistas.append(len(partida.lances))
        return ["resumo da análise"]

    jogo, saida = criar_jogo(
        tmp_path, Roteiro("e4", "sair"), motor_roteirizado("e7e5"), ao_terminar=ao_terminar
    )
    jogo.rodar()
    assert vistas == [2]
    assert saida[-1] == "resumo da análise"


def test_ao_terminar_nao_e_chamado_sem_lances(tmp_path):
    jogo, _ = criar_jogo(
        tmp_path, Roteiro("sair"), motor_roteirizado(), ao_terminar=lambda p: 1 / 0
    )
    jogo.rodar()


def test_comando_estatisticas(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("estatísticas", "sair"),
        motor_roteirizado(),
        estatisticas=lambda: ["linha 1", "linha 2"],
    )
    jogo.rodar()
    assert "linha 1" in saida and "linha 2" in saida


def test_motor_recebe_parametros_e_memoria(tmp_path):
    recebidos = []
    memoria = object()

    def escolher(tabuleiro, params, rng, mem):
        recebidos.append((params, mem))
        return next(iter(tabuleiro.legal_moves))

    jogo, _ = criar_jogo(tmp_path, Roteiro("e4", "sair"), escolher, memoria=memoria)
    jogo.rodar()
    assert recebidos == [(NIVEL_1.parametros, memoria)]


def test_ctrl_c_enquanto_a_ia_pensa_salva_a_partida(tmp_path):
    def interrompe(*_):
        raise KeyboardInterrupt

    jogo, saida = criar_jogo(tmp_path, Roteiro("e4"), interrompe)
    jogo.rodar()
    assert "Partida encerrada pelo jogador." in saida
    assert jogo.caminho_pgn.exists()


# ---------------------------------------------------------------------- Fase 3: tutor


def test_falas_da_ia_no_inicio_e_depois_do_lance(tmp_path):
    vistos = []

    def comentar(antes, lance):
        vistos.append((antes.fen(), lance.uci()))
        return "Dessa vez não caio!"

    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("e4", "sair"),
        motor_roteirizado("e7e5"),
        comentar_inicio=lambda: "Olá! Estou treinando.",
        comentar_lance_ia=comentar,
    )
    jogo.rodar()
    assert 'IA: "Olá! Estou treinando."' in saida
    assert saida.index("IA jogou e5") + 1 == saida.index('IA: "Dessa vez não caio!"')
    b = chess.Board()
    b.push_san("e4")
    assert vistos == [(b.fen(), "e7e5")]


def test_sem_fala_nao_imprime_nada(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("e4", "sair"),
        motor_roteirizado("e7e5"),
        comentar_inicio=lambda: None,
        comentar_lance_ia=lambda antes, lance: None,
    )
    jogo.rodar()
    assert not any(linha.startswith("IA: ") for linha in saida)


def test_oferece_o_resumo_depois_da_analise(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("e4", "sair", ""),  # Enter = sim
        motor_roteirizado("e7e5"),
        ao_terminar=lambda p: ["análise"],
        resumir=lambda: ["linha do resumo"],
    )
    jogo.rodar()
    assert saida[-1] == "linha do resumo"


def test_resumo_recusado_ou_indisponivel(tmp_path):
    chamadas = []
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("e4", "sair", "n"),
        motor_roteirizado("e7e5"),
        ao_terminar=lambda p: ["análise"],
        resumir=lambda: chamadas.append(1) or ["x"],
    )
    jogo.rodar()
    assert chamadas == [] and saida[-1] == "análise"

    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("e4", "sair", "s"),
        motor_roteirizado("e7e5"),
        ao_terminar=lambda p: ["análise"],
        resumir=lambda: None,
    )
    jogo.rodar()
    assert saida[-1] == "Sem resumo: a partida não foi analisada."


def test_sem_analise_nao_pergunta_do_resumo(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("e4", "sair"),
        motor_roteirizado("e7e5"),
        ao_terminar=lambda p: [],
        resumir=lambda: ["nunca"],
    )
    jogo.rodar()  # se perguntasse, o roteiro acabaria (EOF) e nada quebraria, mas não pergunta
    assert "nunca" not in saida


def test_main_resumo_e_estatisticas(tmp_path, monkeypatch, capsys):
    from dataclasses import replace

    from xadrez3d import config as modulo_config
    from xadrez3d.tutor import Tutor
    from xadrez3d.ui_terminal import jogo as modulo_jogo

    config = replace(modulo_config.carregar_config(), pasta_dados=tmp_path)
    monkeypatch.setattr(modulo_jogo, "carregar_config", lambda: config)
    # Sem Ollama nos testes: o tutor usa um cliente que nunca responde.
    monkeypatch.setattr(modulo_jogo, "tutor_da_config", lambda c, m=None: Tutor(None))
    modulo_jogo.main(["--resumo"])
    assert "Nenhuma partida analisada ainda." in capsys.readouterr().out
    modulo_jogo.main(["--resumo", "3"])
    assert "A partida 3 não existe" in capsys.readouterr().out
    modulo_jogo.main(["--estatisticas"])
    assert "Nenhuma partida analisada ainda." in capsys.readouterr().out


def test_main_modelos_e_bancada(monkeypatch, capsys):
    from xadrez3d.ui_terminal import jogo as modulo_jogo

    chamadas = []
    monkeypatch.setattr(modulo_jogo, "linhas_modelos", lambda c: ["lista"])
    monkeypatch.setattr(
        modulo_jogo, "linhas_bancada", lambda c, nomes: chamadas.append(nomes) or ["tabela"]
    )
    modulo_jogo.main(["--modelos"])
    assert capsys.readouterr().out.strip() == "lista"
    modulo_jogo.main(["--testar-modelos", "a", "b"])
    modulo_jogo.main(["--testar-modelos"])
    modulo_jogo.main(["--testar-modelos", "--modelo", "c"])
    assert chamadas == [["a", "b"], [], ["c"]]
    assert "tabela" in capsys.readouterr().out


# ---------------------------------------------------------------------- modo iniciante


def assistente_de_teste(avaliador=None, **config):
    from xadrez3d.aplicacao.assistente import Assistente
    from xadrez3d.config import ConfigIniciante
    from xadrez3d.tutor.tutor import Tutor

    from ..analysis.avaliador_falso import AvaliadorFalso

    return Assistente(avaliador or AvaliadorFalso(), Tutor(None), ConfigIniciante(**config))


def test_pronto_quando_roque_en_passant_e_aviso_da_dama(tmp_path):
    """Fase 4, "Pronto quando": um iniciante faz o roque e o en passant guiado pelo jogo e é
    avisado antes de entregar a dama."""
    from ..analysis.avaliador_falso import AvaliadorFalso

    antes_da_dama = chess.Board()
    for san in ("e4", "a6", "Qh5", "Nc6"):
        antes_da_dama.push_san(san)
    dama_entregue = antes_da_dama.copy()
    dama_entregue.push_san("Qxf7+")
    av = AvaliadorFalso()
    av.definir(antes_da_dama, 0, "f1c4")
    av.definir(dama_entregue, -800, "e8f7")

    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro(
            "e4",
            "Qh5",
            "h5f7",
            "n",  # aviso: a dama fica sem defesa; o jogador desiste
            "e5",
            "e5",
            "d6",  # escolhe o peão e captura en passant
            "g1",
            "f3",
            "f1",
            "e2",
            "e1",
            "g1",  # escolhe o rei e faz o roque
            "sair",
        ),
        motor_roteirizado("a7a6", "b8c6", "d7d5", "e7d6", "g8f6", "c8g4", "a6a5"),
        assistente=assistente_de_teste(av),
    )
    jogo.rodar()
    texto = "\n".join(saida)

    assert (
        "Tem certeza? Esse lance deixa sua dama em f7 sem defesa: "
        "o adversário pode capturá-la com Kxf7."
    ) in saida
    assert "Lance cancelado. Escolha outro (ou digite 'dica')." in saida
    assert "  d6: en passant: captura o peão de d5" in saida
    assert "  g1: roque pequeno (o rei vai para g1 e a torre de h1 para f1)" in saida
    assert "O rei em e1 pode ir para:" in texto

    sans = []
    b = chess.Board()
    for lance in jogo.partida.lances:
        sans.append(b.san(lance))
        b.push(lance)
    assert sans[:12] == [
        "e4",
        "a6",
        "Qh5",
        "Nc6",
        "e5",
        "d5",
        "exd6",
        "exd6",
        "Nf3",
        "Nf6",
        "Be2",
        "Bg4",
    ]
    assert sans[12] == "O-O"
    assert b.piece_at(chess.G1) == chess.Piece(chess.KING, chess.WHITE)
    assert b.piece_at(chess.F1) == chess.Piece(chess.ROOK, chess.WHITE)


def test_avaliador_sem_perda_nao_avisa(tmp_path):
    # O avaliador manda: se ele não mede perda (aqui, nota 0 em tudo), não há aviso,
    # mesmo que as regras vejam o mate em 1.
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("f3", "g4"),
        motor_roteirizado("e7e5", "d8h4"),
        assistente=assistente_de_teste(),
    )
    jogo.rodar()
    assert not any(linha.startswith("Tem certeza?") for linha in saida)
    assert jogo.partida.tabuleiro.is_checkmate()


def test_aviso_de_mate_e_confirmacao(tmp_path):
    from ..analysis.avaliador_falso import AvaliadorFalso

    b = chess.Board()
    b.push_san("f3")
    b.push_san("e5")
    depois = b.copy()
    depois.push_san("g4")
    av = AvaliadorFalso()
    av.definir(b, -50, "e2e4")
    av.definir(depois, -99_999, "d8h4")
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("f3", "g4", "s"),
        motor_roteirizado("e7e5", "d8h4"),
        assistente=assistente_de_teste(av),
    )
    jogo.rodar()
    assert "Tem certeza? Depois desse lance o adversário consegue dar xeque-mate com Qh4#." in saida
    assert jogo.partida.tabuleiro.is_checkmate()  # o jogador confirmou com "s"


def test_selecao_destino_invalido_e_troca_de_peca(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("g1", "g3", "b1", "c3", "sair"),
        motor_roteirizado("e7e5"),
        assistente=assistente_de_teste(),
    )
    jogo.rodar()
    assert (
        "A peça de g1 não pode ir para g3. Digite um dos destinos, outra peça sua ou um lance."
        in saida
    )
    assert "O cavalo em b1 pode ir para:" in saida
    assert jogo.partida.lances[0] == chess.Move.from_uci("b1c3")


def test_casa_vazia_sem_selecao_e_lance_de_peao(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path, Roteiro("e4", "sair"), motor_roteirizado("e7e5"), assistente=assistente_de_teste()
    )
    jogo.rodar()
    assert jogo.partida.lances[0] == chess.Move.from_uci("e2e4")


def test_sem_modo_iniciante_casa_e_so_lance(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path, Roteiro("g1", "dica", "explicar", "sair"), motor_roteirizado()
    )
    jogo.rodar()
    assert not jogo.partida.lances
    assert any("não é um lance legal" in linha or "Não entendi" in linha for linha in saida)
    mensagem = "Esse comando é do modo iniciante: rode o jogo com 'xadrez --iniciante'."
    assert saida.count(mensagem) == 2


def test_dica_e_explicar_no_jogo(tmp_path):
    from ..analysis.avaliador_falso import AvaliadorFalso

    av = AvaliadorFalso()
    av.definir(chess.Board(), 30, "g1f3")
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("explicar", "dica", "dica", "dica", "Nf3", "explicar", "sair"),
        motor_roteirizado("e7e5"),
        assistente=assistente_de_teste(av),
    )
    jogo.rodar()
    assert "A IA ainda não jogou." in saida
    assert "Dica 1 de 3: Olhe para o seu cavalo em g1." in saida
    assert "Dica 3 de 3: Jogue Nf3 (cavalo de g1 para f3)." in saida
    assert any(linha.startswith("A IA jogou e5 (") for linha in saida)


FEN_GARFO_DA_IA = "4k3/8/8/8/1n6/8/7P/R3K3 w - - 0 1"


def test_garfo_da_ia_e_apontado(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("h3", "sair"),
        motor_roteirizado("b4c2"),
        fen=FEN_GARFO_DA_IA,
        assistente=assistente_de_teste(),
    )
    jogo.rodar()
    assert any(linha.startswith("Cuidado: garfo! O cavalo em c2 ataca") for linha in saida)


def test_garfo_onde_o_cavalo_morre_nao_e_apontado(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("Kd2", "sair"),  # o rei passa a defender c2: o cavalo seria capturado de graça
        motor_roteirizado("b4c2"),
        fen=FEN_GARFO_DA_IA,
        assistente=assistente_de_teste(),
    )
    jogo.rodar()
    assert not any(linha.startswith(("Cuidado:", "Boa:")) for linha in saida)


def test_glossario_no_jogo(tmp_path):
    jogo, saida = criar_jogo(
        tmp_path,
        Roteiro("glossario", "glossario en passant", "glossario xyz", "sair"),
        motor_roteirizado(),
        ascii=True,
    )
    jogo.rodar()
    assert any(linha.startswith("Termos: Roque, En passant") for linha in saida)
    assert any(linha.startswith("En passant: ") for linha in saida)
    assert "Exemplo: brancas jogam exd6." in saida
    assert any(linha.startswith("Não conheço 'xyz'.") for linha in saida)


def test_main_exemplo(tmp_path, monkeypatch, capsys):
    from dataclasses import replace

    import pytest

    from xadrez3d import config as modulo_config
    from xadrez3d.tutor import Tutor
    from xadrez3d.ui_terminal import jogo as modulo_jogo

    from ..analysis.avaliador_falso import AvaliadorFalso

    config = replace(modulo_config.carregar_config(), pasta_dados=tmp_path)
    monkeypatch.setattr(modulo_jogo, "carregar_config", lambda: config)
    monkeypatch.setattr(modulo_jogo, "tutor_da_config", lambda c, m=None: Tutor(None))
    monkeypatch.setattr(modulo_jogo, "_avaliador_do_iniciante", lambda c: AvaliadorFalso())
    monkeypatch.setattr("builtins.input", Roteiro("e1", "sair"))
    modulo_jogo.main(["--exemplo", "roque", "--nivel", "1", "--ascii"])
    saida = capsys.readouterr().out
    assert saida.startswith("Roque: ")
    assert "Você joga de brancas" in saida
    assert "g1: roque pequeno" in saida  # o modo iniciante liga sozinho

    with pytest.raises(SystemExit):
        modulo_jogo.main(["--exemplo", "gambito"])


def test_mostra_o_nome_da_abertura_quando_muda(tmp_path):
    # O tabuleiro (e o nome) aparece na vez do jogador, já com a resposta da IA.
    jogo, saida = criar_jogo(
        tmp_path, Roteiro("e4", "Nf3", "d4"), motor_roteirizado("c7c5", "d7d6", "c5d4")
    )
    jogo.rodar()
    aberturas = [linha for linha in saida if linha.startswith("Abertura:")]
    assert aberturas == ["Abertura: Defesa Siciliana."]
    assert '[Opening "Defesa Siciliana"]' in jogo.caminho_pgn.read_text(encoding="utf-8")


def test_main_perfil(tmp_path, monkeypatch, capsys):
    from dataclasses import replace

    import pytest

    from xadrez3d import config as modulo_config
    from xadrez3d.tutor import Tutor
    from xadrez3d.ui_terminal import jogo as modulo_jogo

    config = replace(modulo_config.carregar_config(), pasta_dados=tmp_path)
    monkeypatch.setattr(modulo_jogo, "carregar_config", lambda: config)
    monkeypatch.setattr(modulo_jogo, "tutor_da_config", lambda c, m=None: Tutor(None))
    monkeypatch.setattr("builtins.input", Roteiro("sair", "sair"))
    argumentos = ["--perfil", "Maria Clara", "--nivel", "1", "--cor", "brancas"]
    modulo_jogo.main(argumentos)
    assert "Perfil novo: Maria Clara." in capsys.readouterr().out
    assert (tmp_path / "perfis" / "maria-clara" / "xadrez.db").exists()
    assert not (tmp_path / "xadrez.db").exists()  # o principal não foi tocado
    modulo_jogo.main(argumentos)
    assert "Perfil: Maria Clara." in capsys.readouterr().out

    modulo_jogo.main(["--perfis"])
    saida = capsys.readouterr().out
    assert "  Principal: nenhuma partida ainda" in saida
    assert "  Maria Clara: 0 partida(s)" in saida

    with pytest.raises(SystemExit):
        modulo_jogo.main(["--perfil", "!!!"])


def test_nome_do_perfil_no_pgn(tmp_path):
    jogo, _ = criar_jogo(
        tmp_path, Roteiro("e4"), motor_roteirizado("e7e5"), cor=chess.WHITE, nome_jogador="Ana"
    )
    jogo.rodar()
    texto = jogo.caminho_pgn.read_text(encoding="utf-8")
    assert '[White "Ana"]' in texto


class HoraFalsa:
    def __init__(self) -> None:
        self.agora = 0.0

    def __call__(self) -> float:
        return self.agora


def test_relogio_jogador_perde_por_tempo(tmp_path):
    from xadrez3d.core.relogio import ControleDeTempo, Relogio

    hora = HoraFalsa()
    prompts: list[str] = []

    def entrada(prompt: str) -> str:
        prompts.append(prompt)
        hora.agora += 40  # cada lance leva 40 s
        return ["e4", "Nf3", "d4"][len(prompts) - 1]

    relogio = Relogio(ControleDeTempo.ler("1+0"), agora=hora)  # 1 minuto
    jogo, saida = criar_jogo(tmp_path, entrada, motor_roteirizado("e7e5", "b8c6"), relogio=relogio)
    fim = jogo.rodar()
    assert fim.motivo == MotivoFim.TEMPO and fim.vencedor == chess.BLACK
    assert len(jogo.partida.lances) == 2  # o Nf3 veio depois do tempo zerar: não vale
    assert "Relógio: 1+0 (minutos + segundos por lance)." in saida
    assert "[você 1:00 · IA 1:00]" in prompts[0] and "[você 0:20 · IA 1:00]" in prompts[1]
    texto = jogo.caminho_pgn.read_text(encoding="utf-8")
    assert '[TimeControl "60+0"]' in texto and '[Result "0-1"]' in texto


def test_relogio_ia_perde_por_tempo(tmp_path):
    from xadrez3d.core.relogio import ControleDeTempo, Relogio

    hora = HoraFalsa()
    vistos = []

    def ia_lenta(tabuleiro, params, rng, memoria):
        vistos.append(params.limite_tempo_s)
        hora.agora += 100  # a IA "pensa" 100 s
        return chess.Move.from_uci("e7e5")

    relogio = Relogio(ControleDeTempo.ler("1+0"), agora=hora)
    jogo, saida = criar_jogo(tmp_path, Roteiro("e4"), ia_lenta, relogio=relogio)
    fim = jogo.rodar()
    assert fim.vencedor == chess.WHITE and fim.motivo == MotivoFim.TEMPO
    assert jogo.partida.lances == [chess.Move.from_uci("e2e4")]
    assert vistos == [2.0]  # a busca recebeu um limite: 60 s / 30
    assert "Vitória das brancas: o tempo do adversário acabou." in saida


def test_main_relogio_invalido():
    import pytest

    from xadrez3d.ui_terminal import jogo as modulo_jogo

    with pytest.raises(SystemExit):
        modulo_jogo.main(["--relogio", "dez"])


def test_main_licoes(tmp_path, monkeypatch, capsys):
    from dataclasses import replace

    from xadrez3d import config as modulo_config
    from xadrez3d.memory.banco import Memoria
    from xadrez3d.tutor import Tutor
    from xadrez3d.ui_terminal import jogo as modulo_jogo

    from ..tutor.embeddings_falso import EmbeddingsFalso

    config = replace(modulo_config.carregar_config(), pasta_dados=tmp_path)
    with Memoria(config.caminho_banco) as mem:
        mem.registrar_licao(tipo="peca_pendurada", texto="Eu deixo o bispo solto.", erro_ids=[])
    monkeypatch.setattr(modulo_jogo, "carregar_config", lambda: config)
    monkeypatch.setattr(modulo_jogo, "tutor_da_config", lambda c, m=None: Tutor(None))
    monkeypatch.setattr(modulo_jogo, "embeddings_da_config", lambda c: EmbeddingsFalso())
    modulo_jogo.main(["--licoes", "perdi o bispo"])
    saida = capsys.readouterr().out.splitlines()
    assert saida[0] == 'Lições mais parecidas com "perdi o bispo":'
    assert '(peça pendurada): "Eu deixo o bispo solto."' in saida[1]
