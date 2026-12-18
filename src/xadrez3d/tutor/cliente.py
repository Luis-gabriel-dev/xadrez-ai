"""Cliente do LLM local. `ClienteLLM` é o contrato; `ClienteOllama` fala com o Ollama.

O projeto não depende de um modelo específico: o cliente recebe uma lista de modelos
(o principal e as reservas, da configuração) e usa o primeiro que funcionar. Qualquer
modelo do Ollama serve, inclusive os baixados do Hugging Face (`hf.co/...`).

O cliente nunca levanta erro para quem chama: se o Ollama não responde, devolve None
e o jogo segue sem o texto.
- Modelo não instalado, ou que não carrega (falta de memória): passa para a reserva
  seguinte. Sem reservas, para de tentar até o fim da sessão.
- Ollama fora do ar: para de tentar até o fim da sessão, para não atrasar cada lance
  esperando uma conexão que não vem.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Sequence
from typing import Any, Protocol

import httpx
import ollama

MANTER_CARREGADO = "30m"
"""Quanto tempo o Ollama mantém o modelo na memória depois do último uso."""
TIMEOUT_CARGA_S = 180
"""Carregar um modelo do disco pode levar dezenas de segundos."""
PREFIXOS_EMBEDDINGS = {
    "embeddinggemma": ("task: search result | query: ", "title: none | text: "),
}
"""(consulta, documento): o texto que cada família de modelo de embeddings espera na frente.
Os outros modelos recebem o texto puro."""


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
        modelos: str | Sequence[str],
        *,
        timeout_s: float = 30,
        host: str | None = None,
        fabrica: Any = None,
    ) -> None:
        """`modelos`: um nome ou a lista em ordem de preferência (principal e reservas).

        `fabrica(host=..., timeout=...)` cria o cliente do pacote `ollama` (trocável nos
        testes). Um cliente por timeout, porque o timeout é fixado na criação."""
        self.modelos = (modelos,) if isinstance(modelos, str) else tuple(modelos)
        if not self.modelos:
            raise ValueError("informe pelo menos um modelo")
        self.timeout_s = timeout_s
        self.host = host
        self._fabrica = fabrica or ollama.Client
        self._clientes: dict[float, Any] = {}
        self._indice = 0
        self._trava = threading.Lock()
        self._sem_pensar: set[str] = set()
        """Modelos que recusaram o parâmetro `think` (versões antigas do Ollama)."""
        self.fora_do_ar = False
        self.ultimo_erro: str | None = None
        self.pulados: list[str] = []
        """Por que cada modelo anterior ao atual foi deixado de lado."""

    @property
    def modelo(self) -> str:
        """O modelo em uso agora."""
        return self.modelos[min(self._indice, len(self.modelos) - 1)]

    def _cliente(self, timeout_s: float) -> Any:
        if timeout_s not in self._clientes:
            self._clientes[timeout_s] = self._fabrica(host=self.host, timeout=timeout_s)
        return self._clientes[timeout_s]

    def _chat(
        self, modelo: str, prompt: str, sistema: str, opcoes: dict[str, Any], timeout_s: float
    ) -> Any:
        extra: dict[str, Any] = {}
        if modelo not in self._sem_pensar:
            # Modelos com "modo de pensar" escreveriam o raciocínio antes do texto,
            # gastando tempo e tokens. O tutor só precisa da frase final.
            extra["think"] = False
        return self._cliente(timeout_s).chat(
            model=modelo,
            messages=[
                {"role": "system", "content": sistema},
                {"role": "user", "content": prompt},
            ],
            options=opcoes,
            keep_alive=MANTER_CARREGADO,
            **extra,
        )

    def _com_reservas(self, chamar: Callable[[str], Any]) -> Any | None:
        """`chamar(modelo)` com o modelo atual; se ele não roda, passa para a reserva.

        Devolve o que `chamar` devolveu, ou None se não deu (o motivo fica em `ultimo_erro`).
        """
        while not self.fora_do_ar:
            modelo = self.modelo
            try:
                return chamar(modelo)
            except ConnectionError as e:  # o pacote ollama converte a falha de conexão nisto
                self._desligar(f"Ollama fora do ar: {e}")
            except ollama.ResponseError as e:
                erro = str(e.error)
                if "think" in erro.lower() and modelo not in self._sem_pensar:
                    self._sem_pensar.add(modelo)  # tenta de novo sem o parâmetro
                elif e.status_code == 404:
                    self._pular(modelo, f"modelo {modelo} não está instalado no Ollama")
                elif e.status_code >= 500:  # ex.: o modelo não coube na memória ao carregar
                    self._pular(modelo, f"o Ollama não conseguiu rodar {modelo}: {erro[:200]}")
                else:
                    self.ultimo_erro = f"{modelo}: {erro[:200]}"
                    return None
            except httpx.TimeoutException:
                self.ultimo_erro = f"{modelo} demorou demais para responder"
                return None
            except Exception as e:  # qualquer outra falha: segue sem o texto
                self.ultimo_erro = f"{type(e).__name__}: {e}"
                return None
        return None

    def gerar(
        self,
        prompt: str,
        *,
        sistema: str,
        temperatura: float,
        max_tokens: int = 300,
        timeout_s: float | None = None,
    ) -> str | None:
        opcoes = {"temperature": temperatura, "num_predict": max_tokens}
        timeout = timeout_s or self.timeout_s
        resposta = self._com_reservas(
            lambda modelo: self._chat(modelo, prompt, sistema, opcoes, timeout)
        )
        if resposta is None:
            return None
        texto = (resposta["message"]["content"] or "").strip()
        return texto or None

    def vetores(self, textos: Sequence[str], *, consulta: bool) -> tuple[str, list[list[float]]]:
        """Vetores de texto (embeddings) de `textos`, com o nome do modelo que os fez.

        `consulta`: o texto é uma busca (True) ou um documento guardado (False); alguns
        modelos pedem prefixos diferentes. Vetores de modelos diferentes não se comparam.
        Devolve ("", []) se não deu (o motivo fica em `ultimo_erro`)."""
        if not textos:
            return "", []

        def chamar(modelo: str) -> tuple[str, list[list[float]]]:
            prefixos = PREFIXOS_EMBEDDINGS.get(modelo.split(":")[0].split("/")[-1], ("", ""))
            prefixo = prefixos[0] if consulta else prefixos[1]
            resposta = self._cliente(TIMEOUT_CARGA_S).embed(
                model=modelo, input=[prefixo + t for t in textos], keep_alive=MANTER_CARREGADO
            )
            return modelo, [list(v) for v in resposta["embeddings"]]

        resultado = self._com_reservas(chamar)
        return resultado if resultado is not None else ("", [])

    def aquecer(self) -> bool:
        """Carrega o modelo na memória sem gerar nada, para a primeira fala não esperar.

        Pensado para rodar numa thread enquanto o jogador escolhe o nível ou enquanto o
        Stockfish analisa. Se o modelo não carrega, já passa para a reserva aqui."""
        return (
            self._com_reservas(
                lambda modelo: self._cliente(TIMEOUT_CARGA_S).generate(
                    model=modelo, prompt="", keep_alive=MANTER_CARREGADO
                )
            )
            is not None
        )

    def descarregar(self) -> None:
        """Tira o modelo atual da memória agora (a bancada faz isso entre um modelo e outro)."""
        try:
            self._cliente(self.timeout_s).generate(model=self.modelo, prompt="", keep_alive=0)
        except Exception as e:
            self.ultimo_erro = f"não consegui descarregar {self.modelo}: {e}"

    def modelos_instalados(self) -> list[str] | None:
        """Nomes dos modelos instalados no Ollama, ou None se ele não respondeu."""
        try:
            lista = self._cliente(self.timeout_s).list()
        except Exception as e:
            self.ultimo_erro = f"não consegui falar com o Ollama: {e}"
            return None
        return sorted(m["model"] for m in lista["models"])

    def _pular(self, modelo: str, motivo: str) -> None:
        with self._trava:
            if modelo != self.modelo:  # outra thread já pulou este modelo
                return
            self.pulados.append(motivo)
            self.ultimo_erro = motivo
            self._indice += 1
            if self._indice >= len(self.modelos):
                self._indice = len(self.modelos) - 1
                self.fora_do_ar = True

    def _desligar(self, motivo: str) -> None:
        self.fora_do_ar = True
        self.ultimo_erro = motivo
