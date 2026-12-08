"""Testes do laço da partida com entrada simulada e um motor falso, rápido e previsível."""

import random

import chess
import chess.pgn

from xadrez3d.core.partida import MotivoFim
from xadrez3d.engine.niveis import parametros_do_nivel
from xadrez3d.ui_terminal.jogo import JogoTerminal
from xadrez3d.ui_terminal.sessao import Forca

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
