"""Prompts do tutor: textos em `tutor/prompts/*.md`, com campos `{nome}` preenchidos aqui."""

from __future__ import annotations

from functools import cache
from importlib import resources


@cache
def carregar(nome: str) -> str:
    arquivo = resources.files("xadrez3d.tutor").joinpath("prompts", f"{nome}.md")
    return arquivo.read_text(encoding="utf-8").strip()


def montar(nome: str, **campos: object) -> str:
    """Preenche o prompt `nome`. Falta de campo é erro de programação (KeyError)."""
    return carregar(nome).format(**campos)
