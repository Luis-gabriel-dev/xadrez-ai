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
xadrez --estatisticas                  # erros graves da IA por partida
```

Lances em SAN (`e4`, `Nf3`, `O-O`, `exd5`, `e8=Q`) ou UCI (`e2e4`, `g1f3`). Comandos: `lances`, `desfazer`, `estatisticas`, `ajuda`, `sair`. As partidas ficam salvas em PGN em `data/partidas/`.

## Como a IA aprende

No fim de cada partida, o Stockfish analisa os lances da IA e os erros vão para `data/xadrez.db`. Na próxima vez que a IA chegar na mesma posição, em qualquer nível, ela descarta o lance que foi erro grave e penaliza os outros erros. No modo "IA que aprende", ela também ajusta os próprios parâmetros quando um padrão de erro se repete e sobe de nível quando a taxa de erros graves fica baixa (ou quando não há mais o que ajustar no nível atual). Os limites ficam nas seções `[analise]` e `[aprendizado]` do `config.toml`.

Para medir o aprendizado sem jogar 20 partidas à mão:

```bash
xadrez-simular --partidas 20 --adversario 3   # usa data/simulacao.db, separado das suas partidas
```
