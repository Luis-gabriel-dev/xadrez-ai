import chess
import pytest

from xadrez3d.analysis.avaliador import MATE_CP
from xadrez3d.aplicacao.sessao import Sessao
from xadrez3d.config import carregar_config
from xadrez3d.core.partida import Partida
from xadrez3d.engine.niveis import parametros_do_nivel
from xadrez3d.memory.banco import Memoria

from ..analysis.avaliador_falso import AvaliadorFalso

M = chess.Move.from_uci


def mate_do_louco() -> Partida:
    p = Partida()
    for u in ("f2f3", "e7e5", "g2g4", "d8h4"):
        p.fazer_lance(M(u))
    return p


def avaliador() -> AvaliadorFalso:
    av = AvaliadorFalso()
    b = chess.Board()
    b.push_uci("f2f3")
    b.push_uci("e7e5")
    av.definir(b, -50, "e2e4")
    b.push_uci("g2g4")
    av.definir(b, -(MATE_CP - 1), "d8h4")
    return av


@pytest.fixture
def sessao():
    with Memoria(":memory:") as mem:
        yield Sessao(carregar_config(), mem, criar_avaliador=avaliador)


def test_forca_fixa_e_aprende(sessao):
    fixa = sessao.forca(3)
    assert (fixa.modo, fixa.nivel, fixa.parametros) == ("fixo", 3, parametros_do_nivel(3))
    aprende = sessao.forca(None)
    assert (aprende.modo, aprende.nivel) == ("aprende", 1)
    assert "aprende" in aprende.descricao


def test_ao_terminar_analisa_e_resume(sessao):
    linhas = sessao.ao_terminar(mate_do_louco(), sessao.forca(1), chess.WHITE)
    assert "1 erros graves" in linhas[0]
    assert any("g4 perdeu" in linha and "mate permitido" in linha for linha in linhas)
    assert any("guardou 1 erro" in linha for linha in linhas)
    assert sessao.memoria.total_partidas() == 1


def test_ao_terminar_sem_lance_da_ia_nao_grava(sessao):
    p = Partida()
    p.fazer_lance(M("e2e4"))  # só o jogador (brancas) jogou
    assert sessao.ao_terminar(p, sessao.forca(1), chess.BLACK) == []
    assert sessao.memoria.total_partidas() == 0


def test_sem_stockfish_avisa_e_nao_quebra():
    def sem_stockfish():
        raise FileNotFoundError("Stockfish não encontrado em x")

    with Memoria(":memory:") as mem:
        s = Sessao(carregar_config(), mem, criar_avaliador=sem_stockfish)
        linhas = s.ao_terminar(mate_do_louco(), s.forca(1), chess.WHITE)
        assert linhas == ["Partida não analisada: Stockfish não encontrado em x"]


def test_modo_aprende_atualiza_progressao(sessao):
    forca = sessao.forca(None)
    for _ in range(3):
        linhas = sessao.ao_terminar(mate_do_louco(), forca, chess.WHITE)
    # 1 erro grave em 2 lances (50 por 100): não sobe por taxa. Mas o mesmo tipo de erro
    # (mate permitido) nas 3 partidas atinge o limiar de padrão e o ruído cai pela metade.
    assert any(linha.startswith("Progresso da IA") and "ruído" in linha for linha in linhas)
    forca = sessao.forca(None)
    assert forca.nivel == 1
    assert forca.parametros.ruido_cp == parametros_do_nivel(1).ruido_cp / 2


def test_estatisticas(sessao):
    assert sessao.linhas_estatisticas() == ["Nenhuma partida analisada ainda."]
    for _ in range(4):
        sessao.ao_terminar(mate_do_louco(), sessao.forca(2), chess.WHITE)
    linhas = sessao.linhas_estatisticas()
    assert "(últimas 4 de 4)" in linhas[0]
    assert any("por 100 lances da IA" in linha for linha in linhas)
    assert any("IA que aprende: nível 1" in linha for linha in linhas)


# ---------------------------------------------------------------------- Fase 3: tutor

from xadrez3d.config import ConfigTutor  # noqa: E402
from xadrez3d.memory.banco import RegistroErro  # noqa: E402
from xadrez3d.memory.chave import chave_posicao  # noqa: E402
from xadrez3d.tutor import Tutor  # noqa: E402

from ..tutor.cliente_falso import ClienteFalso  # noqa: E402


def responder(prompt: str) -> str:
    if "Tipo de erro" in prompt:
        return "Eu costumo abrir o caminho do meu rei."
    return "A IA jogou g4 e abriu a diagonal do rei: Qh4# foi mate."


def sessao_com_tutor(mem, cliente=None, embeddings=None, **tutor_cfg):
    config = carregar_config()
    if tutor_cfg:
        from dataclasses import replace

        config = replace(config, tutor=ConfigTutor(**tutor_cfg))
    tutor = Tutor(cliente or ClienteFalso(padrao=responder))
    return Sessao(config, mem, criar_avaliador=avaliador, tutor=tutor, embeddings=embeddings)


def gravar_mates_permitidos(mem):
    """Dois erros antigos de 'mate permitido' em posições diferentes (Qh4# depois)."""
    pid = mem.registrar_partida(pgn="", resultado="0-1", nivel=1, modo="fixo", cor_ia=chess.WHITE)
    for antes, lance in ((("f3", "e6"), "g2g4"), (("g4", "e5"), "f2f3")):
        b = chess.Board()
        for s in antes:
            b.push_san(s)
        mem.registrar_erro(
            pid,
            RegistroErro(
                chave_posicao(b),
                b.fen(),
                M(lance),
                None,
                1000,
                "erro_grave",
                "mate_permitido",
                resposta=M("d8h4"),
            ),
        )


def test_ao_terminar_escreve_licao_quando_o_padrao_se_repete():
    with Memoria(":memory:") as mem:
        gravar_mates_permitidos(mem)
        s = sessao_com_tutor(mem)
        linhas = s.ao_terminar(mate_do_louco(), s.forca(1), chess.WHITE)
        assert 'Nova lição da IA (mate permitido): "Eu costumo abrir o caminho do meu rei."' in (
            linhas
        )
        [licao] = mem.licoes()
        assert len(licao.erro_ids) == 3
        assert any("Lições da IA (1)" in linha for linha in s.linhas_estatisticas())


def test_ao_terminar_mostra_os_erros_do_jogador_e_guarda_o_id(sessao):
    linhas = sessao.ao_terminar(mate_do_louco(), sessao.forca(1), chess.WHITE)
    assert "Seus lances: 0 erros graves, 0 erros, 0 imprecisões." in linhas
    assert sessao.ultima_partida_id == 1


def test_resumo_da_ultima_partida_com_llm():
    with Memoria(":memory:") as mem:
        s = sessao_com_tutor(mem)
        assert s.linhas_resumo() == ["Nenhuma partida analisada ainda."]
        s.ao_terminar(mate_do_louco(), s.forca(1), chess.WHITE)
        linhas = s.linhas_resumo()
        assert "A IA venceu." not in linhas[0] and "Você venceu!" in linhas[0]
        assert any("2. g4 (IA)" in linha and "mate permitido" in linha for linha in linhas)
        assert "   A IA jogou g4 e abriu a diagonal do rei: Qh4# foi mate." in linhas
        assert s.linhas_resumo(1) == linhas
        assert "não existe" in s.linhas_resumo(99)[0]


def test_resumo_sem_llm_usa_os_fatos(sessao):
    sessao.ao_terminar(mate_do_louco(), sessao.forca(1), chess.WHITE)
    linhas = sessao.linhas_resumo()
    assert any("forçasse o xeque-mate, começando com Qh4#" in linha for linha in linhas)
    assert any("O melhor era e4" in linha for linha in linhas)


def test_resumo_avisa_quando_o_ollama_caiu():
    from xadrez3d.tutor.cliente import ClienteOllama

    class Fora:
        def chat(self, **_):
            raise ConnectionError("recusou")

    with Memoria(":memory:") as mem:
        cliente = ClienteOllama("x", fabrica=lambda host, timeout: Fora())
        s = sessao_com_tutor(mem, cliente)
        s.ao_terminar(mate_do_louco(), s.forca(1), chess.WHITE)
        assert "Tutor indisponível" in s.linhas_resumo()[-1]


def test_resumo_de_partida_antiga_sem_detalhes():
    with Memoria(":memory:") as mem:
        gravar_mates_permitidos(mem)  # erros sem lances_partida, como numa partida da Fase 2
        mem.registrar_estatisticas(
            1, lances_ia=10, erros_graves=2, erros_graves_repetidos=0, perda_media_cp=200
        )
        assert "antes de o resumo existir" in sessao_com_tutor(mem).linhas_resumo()[0]


def test_personalidade_depende_da_config_e_do_llm():
    with Memoria(":memory:") as mem:
        assert sessao_com_tutor(mem).personalidade() is not None
        assert sessao_com_tutor(mem, personalidade=False).personalidade() is None
        sem_llm = Sessao(carregar_config(), mem, criar_avaliador=avaliador)
        assert sem_llm.personalidade() is None
        p = sessao_com_tutor(mem, max_comentarios=7).personalidade()
        assert p.max_comentarios == 7


class ClienteQueAquece(ClienteFalso):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.aquecido = 0
        self.fora_do_ar = False

    def aquecer(self):
        self.aquecido += 1
        return True


def test_aquecer_tutor_carrega_o_modelo_numa_thread():
    with Memoria(":memory:") as mem:
        cliente = ClienteQueAquece(padrao=responder)
        s = sessao_com_tutor(mem, cliente)
        s.aquecer_tutor().join(timeout=5)
        assert cliente.aquecido == 1
        s.ao_terminar(mate_do_louco(), s.forca(1), chess.WHITE)  # aquece antes da análise
        s.aquecimento.join(timeout=5)
        assert cliente.aquecido == 2
        cliente.fora_do_ar = True
        assert s.aquecer_tutor() is None


def test_aquecer_tutor_sem_llm_nao_faz_nada():
    with Memoria(":memory:") as mem:
        assert sessao_com_tutor(mem).aquecer_tutor() is None  # ClienteFalso não aquece
        assert Sessao(carregar_config(), mem).aquecer_tutor() is None  # sem cliente


def test_interromper_fecha_o_stockfish_da_analise_em_andamento():
    # Sair do jogo 3D no meio da análise: o Stockfish dela precisa ser fechado, senão o
    # python-chess segura a saída do programa.
    import threading

    dentro, liberar, fechados = threading.Event(), threading.Event(), []

    class AvaliadorLento(AvaliadorFalso):
        def avaliar(self, tabuleiro):
            dentro.set()
            liberar.wait(5)
            return super().avaliar(tabuleiro)

        def fechar(self):
            fechados.append(1)
            liberar.set()

    with Memoria(":memory:") as mem:
        s = Sessao(carregar_config(), mem, criar_avaliador=AvaliadorLento)
        t = threading.Thread(target=s.ao_terminar, args=(mate_do_louco(), s.forca(1), chess.WHITE))
        t.start()
        assert dentro.wait(5)
        s.interromper()
        t.join(10)
        assert not t.is_alive()
        assert fechados  # fechado por interromper (o finally não fecha de novo com erro)
        s.interromper()  # sem análise rodando: não faz nada


# ---------------------------------------------------------------------- busca nas lições

from ..tutor.embeddings_falso import EmbeddingsFalso  # noqa: E402


def licao_antiga(mem, tipo, texto):
    licao_id = mem.registrar_licao(tipo=tipo, texto=texto, erro_ids=[])
    with mem._con:
        mem._con.execute(
            "UPDATE licoes SET criada_em = '2000-01-02T10:00:00' WHERE id = ?", (licao_id,)
        )
    return licao_id


def test_ao_terminar_ja_indexa_a_licao_nova():
    with Memoria(":memory:") as mem:
        gravar_mates_permitidos(mem)
        s = sessao_com_tutor(mem, embeddings=EmbeddingsFalso())
        s.ao_terminar(mate_do_louco(), s.forca(1), chess.WHITE)
        [licao] = mem.licoes()
        assert set(mem.vetores_licoes("falso")) == {licao.id}


def test_resumo_lembra_a_licao_antiga_parecida_com_o_erro_da_ia():
    with Memoria(":memory:") as mem:
        licao_antiga(mem, "mate_nao_visto", "Eu deixo o mate passar.")
        licao_antiga(mem, "troca_ruim", "Eu aceito uma troca ruim.")
        emb = EmbeddingsFalso()
        s = sessao_com_tutor(mem, embeddings=emb)
        s.ao_terminar(mate_do_louco(), s.forca(1), chess.WHITE)
        linhas = s.linhas_resumo()
        lembradas = [linha for linha in linhas if "lição parecida" in linha]
        assert lembradas == [
            "   A IA já tinha uma lição parecida (mate não visto, de 2000-01-02): "
            '"Eu deixo o mate passar."'
        ]
        # a consulta é o erro em palavras, sem a FEN
        consultas = [textos[0] for textos, consulta in emb.chamadas if consulta]
        assert consultas and consultas[0].startswith("mate permitido: ")


def test_resumo_sem_licao_antiga_nao_busca():
    with Memoria(":memory:") as mem:
        emb = EmbeddingsFalso()
        s = sessao_com_tutor(mem, embeddings=emb)
        s.ao_terminar(mate_do_louco(), s.forca(1), chess.WHITE)
        assert not any("lição parecida" in linha for linha in s.linhas_resumo())
        assert emb.chamadas == []


def test_resumo_nao_lembra_licao_que_nao_passa_do_limiar():
    with Memoria(":memory:") as mem:
        licao_antiga(mem, "troca_ruim", "Eu aceito uma troca ruim.")
        s = sessao_com_tutor(mem, embeddings=EmbeddingsFalso())
        s.ao_terminar(mate_do_louco(), s.forca(1), chess.WHITE)
        assert not any("lição parecida" in linha for linha in s.linhas_resumo())


def test_linhas_busca_licoes():
    with Memoria(":memory:") as mem:
        s = sessao_com_tutor(mem, embeddings=EmbeddingsFalso())
        assert s.linhas_busca_licoes("mate") == ["A IA ainda não escreveu nenhuma lição."]
        licao_antiga(mem, "mate_nao_visto", "Eu deixo o mate passar.")
        licao_antiga(mem, "troca_ruim", "Eu aceito uma troca ruim.")
        linhas = s.linhas_busca_licoes("não vi o mate")
        assert linhas[0] == 'Lições mais parecidas com "não vi o mate":'
        assert linhas[1].startswith("  100%  2000-01-02 (mate não visto):")
        assert len(linhas) == 2  # a da troca fica abaixo do mínimo
        assert s.linhas_busca_licoes("pizza")[-1] == "  Nenhuma lição parecida."


def test_linhas_busca_licoes_por_palavras_sem_o_modelo():
    with Memoria(":memory:") as mem:
        licao_antiga(mem, "troca_ruim", "Eu aceito uma troca ruim.")
        s = sessao_com_tutor(mem, embeddings=EmbeddingsFalso(modelo=""))
        linhas = s.linhas_busca_licoes("troca ruim")
        assert linhas[0] == "Busca só por palavras (Ollama fora do ar)."
        assert linhas[2].startswith("  100%  2000-01-02 (troca ruim):")
