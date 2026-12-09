"""Confere a resposta do LLM antes de mostrar: ele só pode repetir o que está nos fatos.

Regras:
- todo lance citado (Nf3, exd5, O-O, e8=Q...) tem que estar entre os lances dos fatos;
- toda casa solta citada (e4, f7) tem que estar entre as casas dos fatos;
- nada de caracteres chineses, japoneses ou coreanos (o Qwen às vezes troca de idioma);
- nada de afirmações proibidas pelo contexto (ex.: falar em perda de material num erro
  posicional), passadas como expressões regulares;
- respostas longas são cortadas no fim de uma frase.

Um lance com letra de peça em português (Cf3, Dd1, Te1) não bate com os fatos em
notação inglesa e por isso é recusado, como qualquer lance inventado.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

_LANCE = re.compile(
    r"(?<![\w-])("
    r"[O0]-[O0](?:-[O0])?"
    r"|[KQRBNCDT][a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?"
    r"|[a-h]x[a-h][1-8](?:=[QRBN])?"
    r"|[a-h][1-8]=[QRBN]"
    r")[+#]?(?![\w-])"
)
_CASA = re.compile(r"(?<![\w-])([a-h][1-8])[+#]?(?![\w-])")
_PENSAMENTO = re.compile(r"<think>.*?(</think>|$)", re.DOTALL | re.IGNORECASE)
"""Raciocínio de modelos que "pensam em voz alta"; sem o fechamento, vai até o fim."""
_CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿가-힯＀-￯]")
_FIM_DE_FRASE = re.compile(r"(?<=[.!?…])\s+")
_TERMINA_EM_NUMERO_DE_LANCE = re.compile(r"(?:^|\s)\d+\.(?:\.\.)?$")
"""'... era 4.' ou '... jogou 7...': o ponto é do número do lance, não fim de frase."""
_COMECA_COM_LANCE = re.compile(r"[KQRBN][a-h1-8x]|[a-h](?:[1-8]|x[a-h])|O-O")


def normalizar_lance(san: str) -> str:
    return san.rstrip("+#!?").replace("0", "O")  # 0-0 e 0-0-0 viram O-O e O-O-O


def frases(texto: str) -> list[str]:
    """Divide em frases sem cortar "4. d4" ou "7... Kd7" no ponto do número do lance."""
    resultado: list[str] = []
    for parte in _FIM_DE_FRASE.split(texto.strip()):
        if (
            resultado
            and _TERMINA_EM_NUMERO_DE_LANCE.search(resultado[-1])
            and _COMECA_COM_LANCE.match(parte)
        ):
            resultado[-1] += " " + parte
        else:
            resultado.append(parte)
    return resultado


def melhor_lance_trocado(melhor_san: str) -> str:
    """Padrão proibido: "o melhor lance era X" com X diferente do melhor lance dos fatos."""
    melhor = re.escape(normalizar_lance(melhor_san))
    return rf"melhor lance (?:era|seria|é|foi)\s+(?!(?:o\s+)?(?:\d+\.+\s*)?{melhor})"


def lances_citados(texto: str) -> list[str]:
    return [normalizar_lance(m) for m in _LANCE.findall(texto)]


def casas_citadas(texto: str) -> list[str]:
    sem_lances = _LANCE.sub(" ", texto)
    return _CASA.findall(sem_lances)


FALA_DE_MATERIAL = r"\b(perd\w*|ganh\w*|custou|custar)\b[^.!?]{0,30}\bmaterial\b"
"""'perdeu material', 'ganha material'...: só vale quando o erro foi mesmo de material."""

FORMAS_PECA = (
    "rei", "reis", "dama", "damas", "torre", "torres",
    "bispo", "bispos", "cavalo", "cavalos", "peão", "peões",
)  # fmt: skip
FORMAS_COR = ("branca", "brancas", "branco", "brancos", "preta", "pretas", "preto", "pretos")


def palavras_fora_dos_fatos(fatos: str) -> tuple[str, ...]:
    """Padrões proibidos para as peças e cores que não aparecem nos fatos.

    Impede, por exemplo, "capturou para ganhar um peão" quando a peça capturada foi um
    bispo, ou "a dama branca" quando quem jogou foram as pretas. Singular e plural contam
    separados: "peões" quase sempre está nos fatos (a perda é medida em peões), mas
    "um peão" só vale se um peão está mesmo no lance; "as pretas" está nos fatos, mas
    "a dama preta" não. O rei está implícito quando os fatos falam de xeque, mate ou roque."""
    rei_implicito = re.search(r"xeque|mate|roque", fatos, re.IGNORECASE) is not None
    return tuple(
        rf"\b{forma}\b"
        for forma in (*FORMAS_PECA, *FORMAS_COR)
        if not re.search(rf"\b{forma}\b", fatos, re.IGNORECASE)
        and not (rei_implicito and forma in ("rei", "reis"))
    )


def problema(
    texto: str, lances: Iterable[str], casas: Iterable[str], proibidas: Iterable[str] = ()
) -> str | None:
    """Motivo para recusar o texto, ou None se ele pode ser mostrado."""
    if not texto.strip():
        return "resposta vazia"
    if _CJK.search(texto):
        return "resposta fora do português"
    for padrao in proibidas:
        if re.search(padrao, texto, re.IGNORECASE):
            return f"afirmação fora dos fatos: {padrao}"
    permitidos = {normalizar_lance(s) for s in lances}
    for lance in lances_citados(texto):
        if lance not in permitidos:
            return f"lance fora dos fatos: {lance}"
    casas_ok = set(casas) | permitidos  # um lance de peão em SAN ("e4") também é casa
    for casa in casas_citadas(texto):
        if casa not in casas_ok:
            return f"casa fora dos fatos: {casa}"
    return None


def _sem_marcador(linha: str) -> str:
    """Tira '#' de título e '-', '*', '•' de lista do começo da linha."""
    return linha.strip().lstrip("#").strip().lstrip("-*• ").strip()


def limpar(texto: str) -> str:
    """Tira o raciocínio (<think>), marcação de markdown e aspas em volta, e junta as linhas."""
    texto = _PENSAMENTO.sub("", texto)
    texto = texto.replace("**", "").replace("__", "")
    linhas = [_sem_marcador(linha) for linha in texto.splitlines()]
    texto = " ".join(linha for linha in linhas if linha)
    if len(texto) >= 2 and texto[0] in "\"“'" and texto[-1] in "\"”'":
        texto = texto[1:-1].strip()
    if texto.count('"') == 1:  # aspa solta (alguns modelos fecham uma citação que não abriram)
        texto = texto.replace('"', "").strip()
    return texto[:1].upper() + texto[1:]


def cortar(texto: str, max_frases: int, max_caracteres: int) -> str:
    """Fica com as primeiras frases, sem passar do limite de caracteres."""
    resultado = ""
    for frase in frases(texto)[:max_frases]:
        candidato = f"{resultado} {frase}".strip()
        if len(candidato) > max_caracteres:
            break
        resultado = candidato
    if not resultado:  # uma frase só, maior que o limite: corta na palavra
        resultado = texto[:max_caracteres].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return resultado


def validar(
    texto: str | None,
    *,
    lances: Iterable[str] = (),
    casas: Iterable[str] = (),
    max_frases: int = 3,
    max_caracteres: int = 500,
    proibidas: Iterable[str] = (),
) -> str | None:
    """Texto limpo e cortado se passou na validação; None se deve ser descartado."""
    if texto is None:
        return None
    texto = limpar(texto)
    lances, casas = list(lances), list(casas)
    if problema(texto, lances, casas, proibidas) is not None:
        return None
    return cortar(texto, max_frases, max_caracteres)
