# Origem dos modelos

Os formatos das peças (`peao.res`, `torre.res`, `cavalo.res`, `bispo.res`, `dama.res`, `rei.res`) vêm do **"Chess Set"** do Poly Haven, de Riley Queen: <https://polyhaven.com/a/chess_set>.

- **Licença:** CC0 (domínio público). Pode usar, mudar e distribuir, até comercialmente, sem pedir permissão nem dar crédito. O crédito fica aqui por organização.
- **O que foi usado:** só a geometria das peças brancas (uma de cada tipo), sem texturas nem materiais. A cor e o vidro são do próprio jogo.
- **Como foram gerados:** `ferramentas/preparar_pecas.gd` lê o glTF baixado, aumenta a escala em 17,27 vezes para a casa medir 1 e salva uma malha por tipo. Os avisos sobre texturas que faltam são esperados, porque elas não são baixadas.

```bash
tools/godot/Godot_v4.8-stable_win64_console.exe --headless --path godot \
  --script res://ferramentas/preparar_pecas.gd -- <pasta>/chess_set_1k.gltf
```
