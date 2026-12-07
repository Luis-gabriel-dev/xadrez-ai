import chess
import pytest

from xadrez3d.memory.banco import (
    ErroMemorizado,
    EstatisticaPartida,
    LanceDaPartida,
    Memoria,
    RegistroErro,
)
from xadrez3d.memory.chave import chave_posicao
from xadrez3d.tutor.tutor import Tutor, momentos_decisivos

from .cliente_falso import ClienteFalso

M = chess.Move.from_uci
FEN_BISPO = "4k3/8/8/3p4/8/8/8/4KB2 w - - 0 1"  # Bc4?? dxc4


def lance_da_partida(meio_lance=0, perda_cp=320, da_ia=True, **extra) -> LanceDaPartida:
    base = dict(
        meio_lance=meio_lance,
        cor=chess.WHITE,
        da_ia=da_ia,
        fen=FEN_BISPO,
        lance=M("f1c4"),
        melhor_lance=M("f1d3"),
        resposta=M("d5c4"),
        nota_antes=0,
        nota_depois=-perda_cp,
        perda_cp=perda_cp,
        categoria="erro_grave",
        tipo="peca_pendurada",
    )
    base.update(extra)
    return LanceDaPartida(**base)


def info(resultado="0-1", cor_ia="brancas") -> EstatisticaPartida:
    return EstatisticaPartida(7, "2026-12-07T10:00:00", 2, "fixo", cor_ia, resultado, 30, 1, 0, 80)


# ---------------------------------------------------------------------- explicar


def test_explicar_usa_o_texto_do_llm_quando_valido():
    cliente = ClienteFalso("A IA jogou Bc4 e o bispo ficou solto: dxc4 ganhou a peça.")
    tutor = Tutor(cliente)
    exp = tutor.explicar(tutor_fatos())
    assert exp.do_llm and exp.texto.startswith("A IA jogou Bc4")
    [chamada] = cliente.chamadas
    assert "Bc4" in chamada["prompt"] and "dxc4" in chamada["prompt"]
    assert FEN_BISPO in chamada["prompt"] and '"a IA"' in chamada["prompt"]
    assert "professor" in chamada["sistema"]


def test_explicar_descarta_lance_inventado():
    tutor = Tutor(ClienteFalso("O certo era Nf3, que defende tudo."))
    exp = tutor.explicar(tutor_fatos())
    assert not exp.do_llm and tutor.recusadas == 1
    assert exp.texto == exp.fatos.texto_padrao()


def test_explicar_sem_llm_usa_o_texto_padrao():
    exp = Tutor(None).explicar(tutor_fatos())
    assert not exp.do_llm and "sem defesa" in exp.texto


def tutor_fatos():
    from xadrez3d.tutor.tutor import _fatos_da_partida

    return _fatos_da_partida(lance_da_partida())


# ---------------------------------------------------------------------- resumo


def test_momentos_decisivos_sao_as_maiores_perdas_em_ordem():
    lances = [
        lance_da_partida(0, 60),
        lance_da_partida(2, 500),
        lance_da_partida(4, 120),
        lance_da_partida(6, 900),
        lance_da_partida(8, 300),
    ]
    assert [m.meio_lance for m in momentos_decisivos(lances, 3)] == [2, 6, 8]


def test_resumo_tem_resultado_e_momentos():
    tutor = Tutor(ClienteFalso(padrao="A IA deixou o bispo em c4 sem defesa."))
    linhas = tutor.resumo(info(), [lance_da_partida(0), lance_da_partida(2, 150, da_ia=False)])
    assert linhas[0].startswith("Resumo da partida 7") and "Você venceu!" in linhas[0]
    assert "1 da IA e 1 seus" in linhas[1]
    assert "1. Lance 1. Bc4 (IA): perdeu 3,2 peões, erro grave (peça pendurada)." in linhas
    assert "2. Lance 1. Bc4 (Você): perdeu 1,5 peões, erro grave (peça pendurada)." in linhas
    assert "   A IA deixou o bispo em c4 sem defesa." in linhas


@pytest.mark.parametrize(
    "resultado,cor_ia,frase",
    [("1-0", "brancas", "A IA venceu."), ("1/2-1/2", "pretas", "Empate."), ("*", "pretas", "")],
)
def test_resumo_frase_do_resultado(resultado, cor_ia, frase):
    linha = Tutor(None).resumo(info(resultado, cor_ia), [])[0]
    assert frase in linha


def test_resumo_sem_erros():
    linhas = Tutor(None).resumo(info(), [])
    assert "Nenhum erro" in linhas[-1]


# ---------------------------------------------------------------------- lições


def gravar_erros(mem: Memoria, tipo: str, n: int, categoria: str = "erro") -> None:
    pid = mem.registrar_partida(pgn="", resultado="*", nivel=1, modo="fixo", cor_ia=chess.WHITE)
    for i in range(n):
        b = chess.Board(FEN_BISPO)
        b.push(M("e1d1") if i % 2 else M("e1e2"))  # posições diferentes
        b.push(M("e8d8") if i < 2 else M("e8e7"))
        mem.registrar_erro(
            pid,
            RegistroErro(
                chave_posicao=chave_posicao(b) + f" {tipo}{i}",
                fen=b.fen(),
                lance_jogado=M("f1c4"),
                melhor_lance=M("f1d3"),
                perda_cp=300 + i,
                categoria=categoria,
                tipo=tipo,
                resposta=M("d5c4"),
            ),
        )


def test_licao_so_para_tipo_com_erros_suficientes():
    cliente = ClienteFalso(padrao="Eu costumo deixar meus bispos sem defesa.")
    with Memoria(":memory:") as mem:
        gravar_erros(mem, "peca_pendurada", 3)
        gravar_erros(mem, "garfo_sofrido", 2)
        [licao] = Tutor(cliente).escrever_licoes(mem, minimo=3)
        assert licao.tipo == "peca_pendurada" and len(licao.erro_ids) == 3
        assert mem.licoes()[0].texto == "Eu costumo deixar meus bispos sem defesa."
        [chamada] = cliente.chamadas
        assert "peça pendurada (3 vezes)" in chamada["prompt"]
        assert "IA que joga xadrez" in chamada["sistema"]
        # Os mesmos erros não geram outra lição.
        assert Tutor(cliente).escrever_licoes(mem, minimo=3) == []


def test_imprecisoes_nao_viram_licao():
    with Memoria(":memory:") as mem:
        gravar_erros(mem, "posicional", 4, categoria="imprecisao")
        assert Tutor(ClienteFalso(padrao="Eu costumo...")).escrever_licoes(mem, 3) == []


def test_sem_llm_ou_resposta_recusada_nao_grava_licao():
    with Memoria(":memory:") as mem:
        gravar_erros(mem, "peca_pendurada", 3)
        assert Tutor(None).escrever_licoes(mem, 3) == []
        assert Tutor(ClienteFalso(padrao="Eu sempre jogo Nf3.")).escrever_licoes(mem, 3) == []
        assert mem.licoes() == []
        # Na próxima vez, com o LLM respondendo bem, a lição sai.
        assert len(Tutor(ClienteFalso(padrao="Eu costumo...")).escrever_licoes(mem, 3)) == 1


# ---------------------------------------------------------------------- personalidade


def test_saudacao_precisa_de_licao():
    cliente = ClienteFalso(padrao="Olá! Estou treinando para proteger meus bispos.")
    tutor = Tutor(cliente, temperatura_personalidade=0.6, timeout_personalidade_s=4)
    assert tutor.saudacao("1 (Iniciante)", None) is None
    assert cliente.chamadas == []
    from xadrez3d.memory.banco import Licao

    texto = tutor.saudacao("1", Licao(1, "peca_pendurada", "Eu costumo...", [1], ""))
    assert texto.startswith("Olá!")
    assert cliente.chamadas[0]["temperatura"] == 0.6
    assert cliente.chamadas[0]["timeout_s"] == 4


def test_comentario_de_erro_evitado_cita_os_dois_lances():
    cliente = ClienteFalso(padrao="Dessa vez não caio: Bc4 me custou caro, então fui de Bd3.")
    tutor = Tutor(cliente)
    erro = ErroMemorizado(M("f1c4"), M("f1d3"), 320, "erro_grave", "peca_pendurada", 1, M("d5c4"))
    texto = tutor.comentario_erro_evitado(chess.Board(FEN_BISPO), M("f1d3"), erro)
    assert texto == "Dessa vez não caio: Bc4 me custou caro, então fui de Bd3."
    prompt = cliente.chamadas[0]["prompt"]
    assert "você jogou Bc4" in prompt and "Desta vez você jogou Bd3" in prompt


def test_erro_posicional_nao_pode_falar_em_material():
    from xadrez3d.tutor.tutor import _fatos_da_partida

    fatos = _fatos_da_partida(lance_da_partida(tipo="posicional"))
    tutor = Tutor(ClienteFalso("A IA jogou Bc4 e perdeu material."))
    assert not tutor.explicar(fatos).do_llm
    # Num erro de material, a mesma frase é aceita.
    tutor = Tutor(ClienteFalso("A IA jogou Bc4 e perdeu material."))
    assert tutor.explicar(_fatos_da_partida(lance_da_partida())).do_llm


def test_guarda_o_motivo_da_recusa():
    tutor = Tutor(ClienteFalso("O certo era Nf3."))
    tutor.explicar(tutor_fatos())
    assert tutor.recusas == [("lance fora dos fatos: Nf3", "O certo era Nf3.")]


def test_licao_pode_citar_casas_dos_exemplos_mas_nao_outras():
    with Memoria(":memory:") as mem:
        gravar_erros(mem, "peca_pendurada", 3)
        tutor = Tutor(ClienteFalso("Eu costumo deixar o bispo em e4 solto."))
        assert tutor.escrever_licoes(mem, 3) == []  # e4 não está nos exemplos
        tutor = Tutor(ClienteFalso("Eu costumo deixar o bispo em c4 solto."))
        assert len(tutor.escrever_licoes(mem, 3)) == 1


def test_saudacao_pode_repetir_casas_da_licao():
    from xadrez3d.memory.banco import Licao

    licao = Licao(1, "peca_pendurada", "Eu costumo soltar o bispo em c4.", [1], "")
    tutor = Tutor(ClienteFalso("Olá! Treino para não soltar o bispo em c4."))
    assert tutor.saudacao("1", licao) == "Olá! Treino para não soltar o bispo em c4."
    tutor = Tutor(ClienteFalso("Olá! Treino para não soltar o bispo em e4."))
    assert tutor.saudacao("1", licao) is None
