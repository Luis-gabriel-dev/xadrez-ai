class_name Balao
extends PanelContainer
## As últimas falas da IA, do tutor e os avisos, embaixo à esquerda, num cartão de vidro.
## A mais nova fica embaixo; cada fala tem o ícone e a etiqueta do tipo, na cor dele
## (Tema.TIPO_MENSAGEM e Tema.COR_MENSAGEM).

const MAXIMO := 3
const LARGURA := 600
const MARGEM := 12
const RAIO_ICONE := 15.0

var linhas: VBoxContainer


func _init() -> void:
	name = "Balao"
	set_anchors_preset(Control.PRESET_BOTTOM_LEFT)
	offset_left = MARGEM
	offset_right = MARGEM + LARGURA
	offset_bottom = -MARGEM
	offset_top = -MARGEM
	custom_minimum_size.x = LARGURA
	grow_vertical = Control.GROW_DIRECTION_BEGIN
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_theme_stylebox_override("panel", Tema.caixa(Tema.GRAFITE, Tema.BORDA, Tema.RAIO_CARTAO, 14))
	Tema.vidro(self)
	linhas = VBoxContainer.new()
	linhas.add_theme_constant_override("separation", 12)
	add_child(linhas)
	visible = false


## Mostra as últimas `MAXIMO` mensagens (`[{texto, tipo}]` do estado).
func mostrar(mensagens: Array) -> void:
	for filho in linhas.get_children():
		linhas.remove_child(filho)
		filho.queue_free()
	for m in mensagens.slice(-MAXIMO):
		linhas.add_child(_linha(str(m.get("tipo", "info")), str(m.get("texto", ""))))
	visible = linhas.get_child_count() > 0
	# Encolhe até a base; a caixa cresce para cima até caber o texto.
	offset_top = offset_bottom


## Uma fala: o ícone redondo do tipo, a etiqueta e o texto.
func _linha(tipo: String, texto: String) -> HBoxContainer:
	var cor: Color = Tema.COR_MENSAGEM.get(tipo, Tema.TEXTO)
	var info: Array = Tema.TIPO_MENSAGEM.get(tipo, ["info", tipo.capitalize()])
	var linha := HBoxContainer.new()
	linha.add_theme_constant_override("separation", 12)
	var icone := Control.new()
	icone.name = "Icone"
	icone.custom_minimum_size = Vector2.ONE * (RAIO_ICONE * 2.0 + 2.0)
	icone.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	var textura := Tema.icone(info[0], 16)
	icone.draw.connect(func():
		var centro := icone.size / 2.0
		icone.draw_circle(centro, RAIO_ICONE, Color(cor, 0.16), true, -1.0, true)
		icone.draw_texture(textura, (centro - textura.get_size() / 2.0).round(), cor)
	)
	linha.add_child(icone)
	var coluna := VBoxContainer.new()
	coluna.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	coluna.add_theme_constant_override("separation", 3)
	linha.add_child(coluna)
	var etiqueta := Tema.etiqueta(info[1], cor)
	etiqueta.name = "Etiqueta"
	coluna.add_child(etiqueta)
	var rotulo := Tema.rotulo(texto, 15)
	rotulo.name = "Texto"
	coluna.add_child(rotulo)
	return linha


func textos() -> PackedStringArray:
	var saida := PackedStringArray()
	for filho in linhas.get_children():
		saida.append((filho.find_child("Texto", true, false) as Label).text)
	return saida


## A etiqueta de cada fala ("IA", "Tutor", ...).
func etiquetas() -> PackedStringArray:
	var saida := PackedStringArray()
	for filho in linhas.get_children():
		saida.append((filho.find_child("Etiqueta", true, false) as Label).text)
	return saida
