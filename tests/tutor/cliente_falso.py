"""Cliente LLM falso: respostas fixas, sem Ollama. Guarda as chamadas para os testes."""

from collections.abc import Callable


class ClienteFalso:
    def __init__(self, *respostas: str | None, padrao: str | Callable[[str], str] | None = None):
        """Devolve `respostas` em ordem; acabaram, usa `padrao` (texto ou função do prompt)."""
        self.respostas = list(respostas)
        self.padrao = padrao
        self.chamadas: list[dict] = []

    def gerar(self, prompt, *, sistema, temperatura, max_tokens=300, timeout_s=None):
        self.chamadas.append(
            {
                "prompt": prompt,
                "sistema": sistema,
                "temperatura": temperatura,
                "timeout_s": timeout_s,
            }
        )
        resposta = self.respostas.pop(0) if self.respostas else self.padrao
        return resposta(prompt) if callable(resposta) else resposta
