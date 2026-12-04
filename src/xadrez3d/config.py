"""Leitura da configuração do projeto (config.toml + config.local.toml opcional).

É o único lugar que lê esses arquivos. Os outros módulos recebem um `Config`
por parâmetro, sem ler a configuração por conta própria.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

RAIZ_PROJETO = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class ConfigStockfish:
    caminho: Path
    profundidade: int


@dataclass(frozen=True)
class ConfigOllama:
    modelo: str
    temperatura: float
    timeout_s: float


@dataclass(frozen=True)
class Config:
    stockfish: ConfigStockfish
    ollama: ConfigOllama
    pasta_dados: Path


def _mesclar(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    """Junta dois dicionários. Os valores de `extra` ganham, inclusive dentro das seções."""
    resultado = dict(base)
    for chave, valor in extra.items():
        if isinstance(valor, dict) and isinstance(resultado.get(chave), dict):
            resultado[chave] = _mesclar(resultado[chave], valor)
        else:
            resultado[chave] = valor
    return resultado


def _resolver(raiz: Path, caminho: str) -> Path:
    p = Path(caminho)
    return p if p.is_absolute() else raiz / p


def carregar_config(raiz: Path | None = None) -> Config:
    """Lê `config.toml` da raiz e aplica `config.local.toml` por cima, se ele existir."""
    raiz = raiz or RAIZ_PROJETO
    with open(raiz / "config.toml", "rb") as f:
        dados = tomllib.load(f)

    local = raiz / "config.local.toml"
    if local.exists():
        with open(local, "rb") as f:
            dados = _mesclar(dados, tomllib.load(f))

    sf, ol = dados["stockfish"], dados["ollama"]
    return Config(
        stockfish=ConfigStockfish(
            caminho=_resolver(raiz, sf["caminho"]),
            profundidade=int(sf["profundidade"]),
        ),
        ollama=ConfigOllama(
            modelo=str(ol["modelo"]),
            temperatura=float(ol["temperatura"]),
            timeout_s=float(ol["timeout_s"]),
        ),
        pasta_dados=_resolver(raiz, dados["dados"]["pasta"]),
    )
