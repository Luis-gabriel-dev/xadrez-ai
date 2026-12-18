class_name BotaoIcone
extends Button
## Um ícone dentro de um círculo, com o nome embaixo (os botões do painel e as peças da
## promoção). Desenha tudo sozinho; o `text` do Button fica vazio e o nome vai em `legenda`.

var legenda := "":
	set(v):
		legenda = v
		tooltip_text = v
		queue_redraw()
var nome_icone := "":
	set(v):
		nome_icone = v
		_textura = Tema.icone(v, int(raio * 0.9))
		queue_redraw()
## O raio do círculo, em px.
var raio := 22.0
var _textura: Texture2D


func _init(nome: String, texto: String, icone_: String, raio_ := 22.0) -> void:
	name = nome
	raio = raio_
	legenda = texto
	nome_icone = icone_
	focus_mode = Control.FOCUS_NONE
	flat = true
	custom_minimum_size = Vector2(raio * 2.0 + 8.0, raio * 2.0 + 26.0)
	for estado in ["normal", "hover", "pressed", "disabled", "focus", "hover_pressed"]:
		add_theme_stylebox_override(estado, StyleBoxEmpty.new())
	Tema.animar_clique(self)


func _draw() -> void:
	var centro := Vector2(size.x / 2.0, raio + 2.0)
	var modo := get_draw_mode()
	var fundo := Color(1, 1, 1, 0.07)
	var borda := Color(1, 1, 1, 0.1)
	var cor := Tema.TEXTO
	match modo:
		DRAW_HOVER:
			fundo = Color(Tema.VIOLETA, 0.28)
			borda = Color(Tema.VIOLETA, 0.8)
		DRAW_PRESSED, DRAW_HOVER_PRESSED:
			fundo = Color(Tema.VIOLETA, 0.5)
			borda = Tema.VIOLETA
		DRAW_DISABLED:
			fundo = Color(1, 1, 1, 0.03)
			borda = Color(1, 1, 1, 0.04)
			cor = Color(Tema.TEXTO_FRACO, 0.5)
	draw_circle(centro, raio, fundo, true, -1.0, true)
	draw_arc(centro, raio - 0.5, 0.0, TAU, 48, borda, 1.0, true)
	if _textura != null:
		var tamanho := _textura.get_size()
		draw_texture(_textura, (centro - tamanho / 2.0).round(), cor)
	var fonte := Tema.fonte(500)
	var tamanho_letra := 12
	var cor_texto := Tema.TEXTO_FRACO if modo != DRAW_DISABLED else Color(Tema.TEXTO_FRACO, 0.5)
	if modo == DRAW_HOVER:
		cor_texto = Tema.TEXTO
	var base := raio * 2.0 + 4.0 + fonte.get_ascent(tamanho_letra)
	draw_string(fonte, Vector2(0.0, base), legenda, HORIZONTAL_ALIGNMENT_CENTER, size.x, tamanho_letra, cor_texto)
