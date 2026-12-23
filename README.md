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

## Executável (sem instalar Python)

```bash
pip install -e ".[empacotar]"   # o PyInstaller, só no venv
python empacotar.py              # cria dist/xadrez3d/ (leva uns 3 minutos)
```

Além do PyInstaller, o empacotamento precisa da Godot em `tools/godot/` e do modelo de exportação da Godot 4.8 para Windows em `tools/godot/modelos/windows_release_x86_64.exe`. Esse arquivo vem dentro do `Godot_v4.8-stable_export_templates.tpz` (um zip, na [página da versão](https://godotengine.org/download/archive/4.8-stable)), em `templates/windows_release_x86_64.exe`; o resto do arquivo não é usado.

A pasta `dist/xadrez3d/` tem o `xadrez-godot.exe` (o jogo em 3D, com dois cliques), o `xadrez.exe` (o jogo no terminal), a tela Godot exportada em `tela/`, o `config.toml`, os sons e o Stockfish. Ela pode ser copiada para outro computador com Windows. O `xadrez-godot.exe` não abre console: o que ele escreve fica em `data/xadrez-godot.log`, e se algo impedir o jogo de abrir, uma janela mostra o motivo. No fim, o `empacotar.py` confere o pacote abrindo uma partida de verdade e tirando uma captura (a janela aparece por alguns segundos). A memória da IA e as partidas ficam em `dist/xadrez3d/data/`, separadas das do projeto; para levar as suas, copie a pasta `data/` para lá. Empacotar de novo guarda e devolve o `data/` e o `config.local.toml` que estiverem na pasta. O ícone dos executáveis é o `godot/icone.ico`; se mudar o desenho em `godot/icone.svg`, gere o `.ico` de novo com `tools/godot/Godot_v4.8-stable_win64_console.exe --headless --path godot --script res://ferramentas/gerar_icone.gd`. O Ollama não vai junto: sem ele, o jogo funciona sem os textos do tutor. O python-chess e o Stockfish são GPL 3; se for distribuir o executável, o código do projeto vai junto com a mesma licença (a Godot é MIT).

## Testes

```bash
pytest
```

## Jogar em 3D

A tela 3D, com o tema espacial, roda na Godot 4.8; o jogo, a IA e o tutor continuam em Python e conversam com ela por WebSocket (`docs/PROTOCOLO.md`). A Godot fica em `tools/godot/` (fora do git) ou onde `[godot] executavel` apontar no `config.local.toml`. Com o `.venv` ativado:

```bash
xadrez-godot                           # tela inicial: perfil, cor, relógio, nível e modo iniciante
xadrez-godot --perfil Ana              # já com o perfil da Ana escolhido
xadrez-godot --relogio 10+5            # já com o relógio de 10 minutos + 5 s por lance
xadrez-godot --nivel 2 --cor pretas    # direto para a partida
xadrez-godot --iniciante               # já com o modo iniciante ligado
xadrez-godot --exemplo en_passant      # começa na posição de exemplo de um termo do glossário
xadrez-godot --janela 1600x1000        # a interface acompanha o tamanho da janela
xadrez-godot --nivel 2 --cor brancas --captura tela.png --cliques e2,e4,dica
                                       # joga os cliques, salva a imagem e fecha
```

Na primeira vez ele prepara o projeto Godot (leva um minuto). Fechar a janela fecha tudo.

Clique na peça e depois no destino. As cores dos destinos: lima é lance normal, vermelho é captura, violeta é roque e âmbar é promoção. O botão direito do mouse gira a câmera e a roda dá zoom. O painel da direita tem Dica, Explicar, Desfazer, Virar (o tabuleiro, ou a tecla V), Som e Encerrar. As falas da IA e as explicações do tutor aparecem no balão, embaixo, e somem depois do tempo de ler. No fim da partida, um anúncio grande (Xeque-mate!, Empate...) aparece sobre o tabuleiro, e depois a tela mostra a análise do Stockfish, oferece o resumo explicado e um botão para abrir a partida no Lichess. O **Ver tabuleiro** esconde essa tela para olhar a posição final com a câmera (Esc volta).

**Replays:** toda partida fica guardada (o PGN tem uns 3 KB), então dá para rever qualquer uma. O botão Replay, na tela de fim, mostra a partida que acabou; o botão Replays, na tela inicial, lista as partidas do perfil, e a estrela guarda as favoritas (com o filtro Favoritas). O replay toca sozinho, em 1×, 2× ou 4×; os lances da lista e a barra levam a qualquer posição; as setas andam um lance, o espaço toca e pausa, Home e End vão ao começo e ao fim, e Esc fecha. Aberto pela lista, ele começa olhando de cima; a câmera gira à vontade nos dois.

O botão no alto, ao lado do painel da direita (ou a tecla P), esconde o painel e deixa o tabuleiro no meio da tela; ele volta sozinho no fim da partida.

Com relógio, o tempo de cada um fica junto do tabuleiro: o da IA acima das peças dela e o seu embaixo da borda do seu lado. Quem zera perde (ou empata, se o adversário não tiver material para dar mate). A IA divide o tempo que tem entre os lances. No terminal, o seu tempo conta enquanto você digita.

O botão **Progresso da IA**, na tela inicial e na tela de fim, mostra o mesmo que o `xadrez --progresso`, com um gráfico de verdade: os erros graves da IA por 100 lances em cada partida (com o mouse em cima da coluna, os detalhes da partida), a tendência, o nível da IA que aprende, as mudanças de nível e as lições.

Os sons (lance, captura, xeque, roque, fim e aviso) são gerados pelo próprio jogo em `assets/sons/`, sem arquivos de terceiros. O aviso toca antes de um lance perigoso no modo iniciante e quando o seu relógio passa de 10 s. Para desligar de vez, ou mudar o volume, use `[sons]` no `config.local.toml`. Depois de mudar a síntese em `aplicacao/sons.py`, rode `python -m xadrez3d.aplicacao.sons` para gravar os arquivos de novo.

Para o Lichess vão só os lances (e a posição inicial, se a partida começou de um exemplo): sem nomes, sem conta e sem criar partida pública. Partidas muito longas vão até onde o endereço permite.

O mesmo jogo existe no terminal (abaixo). As duas interfaces usam a mesma memória, a mesma análise e o mesmo tutor.

### Aberturas e perfis

A IA conhece umas 60 aberturas (lista própria, em `src/xadrez3d/core/dados/aberturas.tsv`) e varia o começo das partidas entre elas. O nome da abertura aparece no jogo e no PGN.

Cada perfil tem a própria memória de erros, o próprio nível da IA que aprende, as próprias lições e as próprias partidas, em `data/perfis/<nome>/`. Assim a IA aprende os padrões de cada pessoa. Sem perfil, vale o "principal" (`data/`).

## Jogar no terminal

Com o `.venv` ativado:

```bash
xadrez                                 # pergunta o nível e a cor
xadrez --nivel 3 --cor pretas          # direto
xadrez --nivel A                       # "IA que aprende": começa fraca e sobe de nível
xadrez --relogio 10+5                  # com relógio: 10 minutos + 5 s por lance; quem zera perde
xadrez --ascii                         # peças em letras, se o terminal não mostrar ♔♕♖
xadrez --estatisticas                  # erros graves da IA por partida e lições
xadrez --progresso                     # gráfico dos erros graves, mudanças de nível e lições
xadrez --licoes "cavalo sem defesa"    # as lições da IA mais parecidas com o texto
xadrez --resumo                        # resumo explicado da última partida (ou --resumo N)
xadrez --iniciante                     # modo iniciante (abaixo)
xadrez --exemplo roque                 # começa na posição de exemplo de um termo do glossário
xadrez --perfil Ana                    # joga com o perfil da Ana (criado se não existir)
xadrez --perfis                        # lista os perfis
xadrez --partidas                      # lista as partidas gravadas
xadrez --exportar minhas.pgn           # todas as partidas num PGN (ou só uma: --partida N)
xadrez --lichess                       # abre a análise da última partida no Lichess (ou --lichess N)
```

A busca nas lições compara o significado dos textos com o modelo de embeddings do Ollama (`[ollama] embeddings`, padrão `bge-m3`, com `embeddinggemma` de reserva): "perdi o cavalo" acha "Eu deixo meus cavalos sem defesa". Sem o modelo, ela compara as palavras. No resumo da partida, quando um erro da IA parece uma lição que ela já tinha antes, a lição aparece junto do erro.

Lances em SAN (`e4`, `Nf3`, `O-O`, `exd5`, `e8=Q`) ou UCI (`e2e4`, `g1f3`). Comandos: `lances`, `desfazer`, `estatisticas`, `glossario [termo]`, `ajuda`, `sair`. As partidas ficam salvas em PGN em `data/partidas/`.

### Modo iniciante

Para quem está aprendendo. Liga com `xadrez --iniciante`, ou para sempre com `ligado = true` em `[iniciante]` no `config.toml`.

- **Escolher a peça:** digite a casa de uma peça sua (`e1`) e o jogo lista para onde ela pode ir, marcando captura, xeque, roque, en passant e promoção. Depois, digite a casa de destino (`g1`).
- **Aviso:** antes de um lance que entrega peça ou permite mate, o jogo pergunta "Tem certeza?". Desligue com `avisos = false`.
- **`dica`:** a primeira aponta a peça, a segunda o tipo de ideia, a terceira o lance exato. As dicas usadas aparecem em `estatisticas`.
- **Táticas:** quando acontece um garfo, cravada, espeto ou ataque descoberto (seu ou da IA), o jogo aponta e explica. Desligue com `taticas = false`.
- **`explicar`:** explica o último lance da IA.
- **`glossario`:** roque, en passant, promoção, xeque, xeque-mate, afogamento e as táticas, cada um com um tabuleiro de exemplo. Para praticar, use `xadrez --exemplo TERMO`.

Os avisos e as dicas usam o Stockfish em profundidade baixa (`profundidade` em `[iniciante]`). Sem o Stockfish, usam o próprio motor do jogo. O LLM só escreve as frases de explicação; sem o Ollama, o modo iniciante funciona igual, com textos prontos.

## Como a IA aprende

No fim de cada partida, o Stockfish analisa os lances da IA e os erros vão para `data/xadrez.db`. Na próxima vez que a IA chegar na mesma posição, em qualquer nível, ela descarta o lance que foi erro grave e penaliza os outros erros. No modo "IA que aprende", ela também ajusta os próprios parâmetros quando um padrão de erro se repete e sobe de nível quando a taxa de erros graves fica baixa (ou quando não há mais o que ajustar no nível atual). Os limites ficam nas seções `[analise]` e `[aprendizado]` do `config.toml`.

Para medir o aprendizado sem jogar 20 partidas à mão:

```bash
xadrez-simular --partidas 20 --adversario 3   # usa data/simulacao.db, separado das suas partidas
```

## Tutor (LLM local)

O tutor usa o Ollama (modelo em `[ollama]` no `config.toml`, padrão `gemma4:12b-it-qat`, com `qwen3.5:9b` e `qwen3:4b-instruct` de reserva). Ele só transforma em texto fatos que o Stockfish e o `python-chess` já calcularam; nunca escolhe nem sugere lances. Toda resposta passa por uma validação que descarta lances ou casas que não estão nos fatos.

- **Resumo:** no fim da partida o jogo pergunta se você quer o resumo com os 3 momentos decisivos (seus e da IA), explicados. Depois, `xadrez --resumo` mostra de novo.
- **Lições:** quando a IA acumula 3 erros do mesmo tipo, ela escreve uma lição para si mesma ("Eu costumo..."), guardada no banco e listada em `xadrez --estatisticas`.
- **Personalidade:** a IA cumprimenta citando a última lição e comenta quando chega a uma posição em que já errou antes. Desligue com `personalidade = false` em `[tutor]`.

Sem o Ollama rodando, o jogo continua normal: o resumo sai com textos montados só a partir da análise, e as lições e os comentários ficam para depois.

### Trocar o modelo

O projeto não depende de um modelo específico. Qualquer modelo de texto do Ollama serve, inclusive os do Hugging Face (`ollama pull hf.co/usuario/repo:Q4_K_M`).

```bash
xadrez --modelos                        # modelos instalados, com o principal e as reservas marcados
xadrez --testar-modelos A B C           # compara modelos com casos fixos (sem nomes: os da configuração)
xadrez --modelo gemma4:12b-it-qat       # joga com outro modelo só desta vez
```

Para trocar de vez, ponha no `config.local.toml`:

```toml
[ollama]
modelo = "nome-do-modelo"
reservas = ["qwen3:4b-instruct"]   # tentados em ordem se o principal não estiver instalado ou não carregar
```

A bancada (`--testar-modelos`) passa 12 tarefas fixas (8 explicações de lances reais, uma lição, uma saudação e dois comentários) pelo mesmo tutor e pela mesma validação do jogo, e mostra quantas respostas foram aceitas, quantas explicações citaram o melhor lance e o tempo de resposta. O jogo carrega o modelo em segundo plano enquanto você escolhe o nível e enquanto o Stockfish analisa, para modelos maiores não atrasarem as falas.
