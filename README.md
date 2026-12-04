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
xadrez --ascii                         # peças em letras, se o terminal não mostrar ♔♕♖
```

Lances em SAN (`e4`, `Nf3`, `O-O`, `exd5`, `e8=Q`) ou UCI (`e2e4`, `g1f3`). Comandos: `lances`, `desfazer`, `ajuda`, `sair`. As partidas ficam salvas em PGN em `data/partidas/`.
