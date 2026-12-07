# xadrez3d

Xadrez 3D em Python com uma IA que aprende com os próprios erros (Stockfish + SQLite) e um tutor local (Ollama) que explica as jogadas.

O plano do projeto está em [docs/PLANO.md](docs/PLANO.md).

## Instalação

```bash
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
```

O Stockfish 19 fica em `tools/stockfish/stockfish.exe`, que não vai para o git. Baixe o build `stockfish-windows-x86-64-universal` em <https://github.com/official-stockfish/Stockfish/releases>. Para usar outro caminho, crie um `config.local.toml`:

```toml
[stockfish]
caminho = "C:/caminho/para/stockfish.exe"
```

## Testes

```bash
pytest
```

## Jogar no terminal

Com o `.venv` ativado:

```bash
xadrez                                 # pergunta o nível e a cor
xadrez --nivel 3 --cor pretas          # direto
xadrez --nivel A                       # "IA que aprende": começa fraca e sobe de nível
xadrez --ascii                         # peças em letras, se o terminal não mostrar ♔♕♖
xadrez --estatisticas                  # erros graves da IA por partida e lições
xadrez --resumo                        # resumo explicado da última partida (ou --resumo N)
```

Lances em SAN (`e4`, `Nf3`, `O-O`, `exd5`, `e8=Q`) ou UCI (`e2e4`, `g1f3`). Comandos: `lances`, `desfazer`, `estatisticas`, `ajuda`, `sair`. As partidas ficam salvas em PGN em `data/partidas/`.

## Como a IA aprende

No fim de cada partida, o Stockfish analisa os lances da IA e os erros vão para `data/xadrez.db`. Na próxima vez que a IA chegar na mesma posição, em qualquer nível, ela descarta o lance que foi erro grave e penaliza os outros erros. No modo "IA que aprende", ela também ajusta os próprios parâmetros quando um padrão de erro se repete e sobe de nível quando a taxa de erros graves fica baixa (ou quando não há mais o que ajustar no nível atual). Os limites ficam nas seções `[analise]` e `[aprendizado]` do `config.toml`.

Para medir o aprendizado sem jogar 20 partidas à mão:

```bash
xadrez-simular --partidas 20 --adversario 3   # usa data/simulacao.db, separado das suas partidas
```

## Tutor (LLM local)

O tutor usa o Ollama (modelo em `[ollama]` no `config.toml`, padrão `qwen3:4b-instruct`). Ele só transforma em texto fatos que o Stockfish e o `python-chess` já calcularam; nunca escolhe nem sugere lances. Toda resposta passa por uma validação que descarta lances ou casas que não estão nos fatos.

- **Resumo:** no fim da partida o jogo pergunta se você quer o resumo com os 3 momentos decisivos (seus e da IA), explicados. Depois, `xadrez --resumo` mostra de novo.
- **Lições:** quando a IA acumula 3 erros do mesmo tipo, ela escreve uma lição para si mesma ("Eu costumo..."), guardada no banco e listada em `xadrez --estatisticas`.
- **Personalidade:** a IA cumprimenta citando a última lição e comenta quando chega a uma posição em que já errou antes. Desligue com `personalidade = false` em `[tutor]`.

Sem o Ollama rodando, o jogo continua normal: o resumo sai com textos montados só a partir da análise, e as lições e os comentários ficam para depois.
