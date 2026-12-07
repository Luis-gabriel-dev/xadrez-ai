"""Tutor com LLM local (Ollama). Só explica fatos já calculados; nunca escolhe lances."""

from xadrez3d.tutor.cliente import ClienteLLM, ClienteOllama
from xadrez3d.tutor.personalidade import Personalidade
from xadrez3d.tutor.tutor import Explicacao, Tutor, momentos_decisivos

__all__ = [
    "ClienteLLM",
    "ClienteOllama",
    "Explicacao",
    "Personalidade",
    "Tutor",
    "momentos_decisivos",
]
