"""Cliente do LLM local. `ClienteLLM` é o contrato; `ClienteOllama` fala com o Ollama.

O cliente nunca levanta erro para quem chama: se o Ollama não responde, devolve None
e o jogo segue sem o texto. Depois de uma falha de conexão (Ollama fora do ar ou
modelo não instalado), ele para de tentar até o fim da sessão, para não atrasar
cada lance esperando uma conexão que não vem.
"""

from __future__ import annotations

from typing import Any, Protocol

import httpx
import ollama


class ClienteLLM(Protocol):
    def gerar(
        self,
        prompt: str,
        *,
        sistema: str,
        temperatura: float,
        max_tokens: int = 300,
        timeout_s: float | None = None,
    ) -> str | None:
        """Texto gerado, ou None se não deu (fora do ar, timeout, erro)."""
        ...


class ClienteOllama:
    def __init__(
        self,
        modelo: str,
        *,
        timeout_s: float = 30,
        host: str | None = None,
        fabrica: Any = None,
    ) -> None:
        """`fabrica(host=..., timeout=...)` cria o cliente do pacote `ollama` (trocável nos
        testes). Um cliente por timeout, porque o timeout é fixado na criação."""
        self.modelo = modelo
        self.timeout_s = timeout_s
        self.host = host
        self._fabrica = fabrica or ollama.Client
        self._clientes: dict[float, Any] = {}
        self.fora_do_ar = False
        self.ultimo_erro: str | None = None

    def _cliente(self, timeout_s: float) -> Any:
        if timeout_s not in self._clientes:
            self._clientes[timeout_s] = self._fabrica(host=self.host, timeout=timeout_s)
        return self._clientes[timeout_s]

    def gerar(
        self,
        prompt: str,
        *,
        sistema: str,
        temperatura: float,
        max_tokens: int = 300,
        timeout_s: float | None = None,
    ) -> str | None:
        if self.fora_do_ar:
            return None
        try:
            resposta = self._cliente(timeout_s or self.timeout_s).chat(
                model=self.modelo,
                messages=[
                    {"role": "system", "content": sistema},
                    {"role": "user", "content": prompt},
                ],
                options={"temperature": temperatura, "num_predict": max_tokens},
                keep_alive="15m",
            )
        except ConnectionError as e:  # o pacote ollama converte a falha de conexão nisto
            self._desligar(f"Ollama fora do ar: {e}")
            return None
        except ollama.ResponseError as e:
            if e.status_code == 404:  # modelo não instalado
                self._desligar(f"modelo {self.modelo} não encontrado no Ollama")
            elif e.status_code >= 500:  # ex.: o modelo não coube na memória ao carregar
                self._desligar(f"o Ollama não conseguiu rodar {self.modelo}: {e.error[:200]}")
            else:
                self.ultimo_erro = str(e)
            return None
        except httpx.TimeoutException:
            self.ultimo_erro = "o Ollama demorou demais para responder"
            return None
        except Exception as e:  # qualquer outra falha: segue sem o texto
            self.ultimo_erro = f"{type(e).__name__}: {e}"
            return None
        texto = (resposta["message"]["content"] or "").strip()
        return texto or None

    def _desligar(self, motivo: str) -> None:
        self.fora_do_ar = True
        self.ultimo_erro = motivo
