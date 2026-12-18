"""Cliente de embeddings falso: vetores feitos de palavras-chave, sem Ollama."""

TEMAS = ("cavalo", "bispo", "mate", "troca")


class EmbeddingsFalso:
    """Um vetor por tema: 1 se a palavra aparece no texto. Anota as chamadas.
    `modelo=""` faz de conta que o Ollama está fora do ar."""

    def __init__(self, modelo="falso") -> None:
        self.modelo = modelo
        self.chamadas: list[tuple[list[str], bool]] = []
        self.ultimo_erro = None

    def vetores(self, textos, *, consulta):
        self.chamadas.append((list(textos), consulta))
        if not self.modelo:
            self.ultimo_erro = "Ollama fora do ar"
            return "", []
        return self.modelo, [[float(t in x.lower()) for t in TEMAS] + [0.1] for x in textos]
