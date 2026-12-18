class_name Balao
extends PanelContainer
## As últimas falas da IA, do tutor e os avisos, embaixo à esquerda. A mais nova fica
## embaixo; cada tipo tem a sua cor (Tema.COR_MENSAGEM).

const MAXIMO := 3
const LARGURA := 600
const MARGEM := 12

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
	linhas = VBoxContainer.new()
	linhas.add_theme_constant_override("separation", 6)
	add_child(linhas)
	visible = false


## Mostra as últimas `MAXIMO` mensagens (`[{texto, tipo}]` do estado).
func mostrar(mensagens: Array) -> void:
	for filho in linhas.get_children():
		linhas.remove_child(filho)
		filho.queue_free()
	for m in mensagens.slice(-MAXIMO):
		var prefixo := "IA: " if m.get("tipo") == "ia" else ""
		var cor: Color = Tema.COR_MENSAGEM.get(m.get("tipo"), Tema.TEXTO)
		linhas.add_child(Tema.rotulo(prefixo + str(m.get("texto", "")), 15, cor))
	visible = linhas.get_child_count() > 0
	# Encolhe até a base; a caixa cresce para cima até caber o texto.
	offset_top = offset_bottom


func textos() -> PackedStringArray:
	var saida := PackedStringArray()
	for filho in linhas.get_children():
		saida.append((filho as Label).text)
	return saida
