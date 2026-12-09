import pytest

from xadrez3d.tutor.validacao import (
    casas_citadas,
    cortar,
    lances_citados,
    limpar,
    problema,
    validar,
)

LANCES = {"Bc4", "dxc4", "Qh4#", "O-O"}
CASAS = {"f1", "c4", "d5"}


def test_acha_lances_em_varios_formatos():
    texto = "Depois de Bc4, dxc4 ganha. Era melhor O-O ou 0-0-0, e e8=Q no fim. Nf3+ e Qh4#."
    assert lances_citados(texto) == ["Bc4", "dxc4", "O-O", "O-O-O", "e8=Q", "Nf3", "Qh4"]


def test_casas_soltas_nao_contam_os_lances():
    assert casas_citadas("O bispo em c4 (Bc4) e o peão de d5.") == ["c4", "d5"]


def test_aceita_o_que_esta_nos_fatos():
    texto = "O bispo foi para c4 com Bc4 e o peão de d5 captura com dxc4. Qh4# era o mate."
    assert problema(texto, LANCES, CASAS) is None


@pytest.mark.parametrize(
    "texto",
    [
        "O melhor era Nf3.",  # lance inventado
        "Jogue Cf3 da próxima vez.",  # notação em português
        "Era melhor Bb5.",  # lance de peça fora dos fatos
        "O peão em e4 estava fraco.",  # casa fora dos fatos
        "Era melhor O-O-O.",
    ],
)
def test_recusa_lance_ou_casa_fora_dos_fatos(texto):
    assert problema(texto, LANCES, CASAS) is not None


def test_recusa_texto_em_chines_e_vazio():
    assert problema("O bispo foi para c4 这是错误的", LANCES, CASAS) == "resposta fora do português"
    assert problema("   ", LANCES, CASAS) == "resposta vazia"


def test_limpar_tira_markdown_e_aspas():
    assert limpar('"**Atenção:** o bispo\n- ficou solto."') == "Atenção: o bispo ficou solto."
    assert limpar("## Título\nTexto.") == "Título Texto."


def test_limpar_mantem_o_simbolo_de_mate():
    assert limpar("Depois veio Qh4#.") == "Depois veio Qh4#."


def test_cortar_no_fim_da_frase():
    texto = "Primeira frase. Segunda frase! Terceira frase? Quarta."
    assert cortar(texto, 2, 500) == "Primeira frase. Segunda frase!"
    assert cortar(texto, 9, 20) == "Primeira frase."


def test_cortar_frase_unica_longa_corta_na_palavra():
    assert cortar("palavra " * 30, 3, 30).endswith("…")
    assert len(cortar("palavra " * 30, 3, 30)) <= 31


def test_validar_devolve_texto_limpo_ou_none():
    assert validar(None) is None
    assert validar("Bc4 foi um erro.", lances=LANCES, casas=CASAS) == "Bc4 foi um erro."
    assert validar("Nf3 era melhor.", lances=LANCES, casas=CASAS) is None


def test_afirmacao_proibida():
    from xadrez3d.tutor.validacao import FALA_DE_MATERIAL

    for texto in ("A IA perdeu material.", "Isso custou material à IA.", "Você ganha material."):
        assert problema(texto, LANCES, CASAS, [FALA_DE_MATERIAL]) is not None
    assert problema("A posição piorou.", LANCES, CASAS, [FALA_DE_MATERIAL]) is None
    assert problema("A IA perdeu material.", LANCES, CASAS) is None  # sem proibição


def test_limpar_poe_maiuscula_no_inicio():
    assert limpar("a IA jogou Bc4.") == "A IA jogou Bc4."


def test_limpar_tira_o_raciocinio_de_modelos_que_pensam():
    assert limpar("<think>Vou citar Nf3.</think>\nA IA jogou Bc4.") == "A IA jogou Bc4."
    assert limpar("<think>raciocínio que não terminou") == ""
    assert validar("<think>Qh5 seria bom</think> Bc4 foi ruim.", lances=LANCES, casas=CASAS)


def test_limpar_tira_aspa_solta():
    assert limpar('Devo olhar a posição de longo prazo".') == "Devo olhar a posição de longo prazo."
    assert limpar('Ele disse "cuidado" e jogou.') == 'Ele disse "cuidado" e jogou.'


def test_palavras_fora_dos_fatos():
    from xadrez3d.tutor.validacao import palavras_fora_dos_fatos

    fatos = (
        "Lance: Ba5 (bispo de b4 para a5). Resposta: Nxa5 (cavalo captura o bispo). "
        "Perda: 7,8 peões."
    )
    proibidas = palavras_fora_dos_fatos(fatos)
    assert problema("O cavalo capturou o bispo.", [], [], proibidas) is None
    assert problema("Perdeu 7,8 peões de avaliação.", [], [], proibidas) is None
    assert "peão" in problema("O cavalo capturou para ganhar um peão.", [], [], proibidas)
    assert "dama" in problema("A dama ficou exposta.", [], [], proibidas)
    assert "rei" in problema("O rei ficou exposto.", [], [], proibidas)
    com_mate = palavras_fora_dos_fatos("Qh4# (dama para h4, com xeque-mate)")
    assert problema("Abriu a diagonal do rei.", [], [], com_mate) is None


def test_cores_fora_dos_fatos():
    from xadrez3d.tutor.validacao import palavras_fora_dos_fatos

    fatos = "- Quem jogou: a IA (pretas).\n- Adversário: você (brancas).\n- dama de d5"
    proibidas = palavras_fora_dos_fatos(fatos)
    assert problema("As brancas capturaram a dama das pretas.", [], [], proibidas) is None
    assert "branca" in problema("A dama branca ficou sem defesa.", [], [], proibidas)


def test_cortar_nao_quebra_no_numero_do_lance():
    texto = "A IA jogou 4. f4 e levou mate. O melhor lance era 4. d4. Depois 7... Kd7 piorou."
    assert cortar(texto, 2, 500) == "A IA jogou 4. f4 e levou mate. O melhor lance era 4. d4."
    # nota no fim da frase continua sendo fim de frase
    assert cortar("A nota caiu para -2,7. O melhor era Nc3.", 1, 500) == "A nota caiu para -2,7."


def test_melhor_lance_trocado():
    from xadrez3d.tutor.validacao import melhor_lance_trocado

    proibida = (melhor_lance_trocado("d4"),)
    assert problema("O melhor lance era d4.", [], ["d4"], proibida) is None
    assert problema("O melhor lance era 7... d4, avançando.", [], ["d4"], proibida) is None
    assert problema("O melhor lance era d5.", [], ["d4", "d5"], proibida)
    com_xeque = (melhor_lance_trocado("Bd2+"),)
    assert problema("O melhor lance era Bd2+, com xeque.", ["Bd2+"], [], com_xeque) is None
