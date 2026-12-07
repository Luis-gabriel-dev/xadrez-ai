import pytest

from xadrez3d.tutor import prompts

CAMPOS = {
    "explicar_lance": {"fatos": "F", "fen": "X", "sujeito": "a IA"},
    "licao": {"tipo": "T", "quantidade": 3, "exemplos": "E"},
    "saudacao": {"nivel": "1", "licao": "L"},
    "comentario": {
        "lance_antes": "Bc4",
        "categoria": "erro",
        "tipo": "t",
        "motivo": "m",
        "lance_agora": "Bd3",
    },
    "sistema_professor": {},
    "sistema_ia": {},
}


@pytest.mark.parametrize("nome", sorted(CAMPOS))
def test_prompts_existem_e_preenchem(nome):
    texto = prompts.montar(nome, **CAMPOS[nome])
    assert texto and "{" not in texto and "}" not in texto
    for valor in CAMPOS[nome].values():
        assert str(valor) in texto


def test_campo_faltando_e_erro():
    with pytest.raises(KeyError):
        prompts.montar("explicar_lance", fatos="F")


def test_prompts_mandam_nao_inventar_lances():
    for nome in ("sistema_professor", "sistema_ia"):
        assert "não invente lances" in prompts.carregar(nome).lower()
