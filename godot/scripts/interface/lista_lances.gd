class_name ListaLances
extends ScrollContainer
## Os lances da partida numa tabela (número, brancas, pretas), com rolagem; o último lance
## fica numa pílula violeta e a lista desce sozinha até ele.

## A largura da célula de cada lance, em px.
const LARGURA_LANCE := 96

var grade: GridContainer
var _linhas: Array = []


func _init() -> void:
	name = "Lances"
	horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	grade = GridContainer.new()
	grade.columns = 3
	grade.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	grade.add_theme_constant_override("h_separation", 6)
	grade.add_theme_constant_override("v_separation", 2)
	add_child(grade)


## `linhas` é o `historico` do estado: ["1. e4 e5", "2. Nf3", ...].
func mostrar(linhas: Array) -> void:
	if linhas == _linhas:
		return
	_linhas = linhas.duplicate()
	for filho in grade.get_children():
		grade.remove_child(filho)
		filho.queue_free()
	var ultima := linhas.size() - 1
	for i in linhas.size():
		var partes := dividir(str(linhas[i]))
		var numero := Tema.rotulo(partes[0], 14, Tema.TEXTO_FRACO)
		numero.custom_minimum_size.x = 34
		grade.add_child(numero)
		var ultimo_lance := 2 if partes[2] != "" else 1
		for coluna in [1, 2]:
			# A célula tem largura fixa (as colunas ficam alinhadas); a pílula abraça o lance.
			var celula := HBoxContainer.new()
			celula.custom_minimum_size.x = LARGURA_LANCE
			grade.add_child(celula)
			var lance := Tema.rotulo(partes[coluna], 15, Tema.TEXTO, 500)
			lance.autowrap_mode = TextServer.AUTOWRAP_OFF
			lance.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
			var s := StyleBoxFlat.new()
			s.bg_color = Color(0, 0, 0, 0)
			if i == ultima and coluna == ultimo_lance:
				s.bg_color = Color(Tema.VIOLETA, 0.3)
			s.set_corner_radius_all(8)
			s.content_margin_left = 8
			s.content_margin_right = 8
			s.content_margin_top = 1
			s.content_margin_bottom = 1
			s.anti_aliasing = true
			lance.add_theme_stylebox_override("normal", s)
			celula.add_child(lance)
	_descer.call_deferred()


## "12. Nf3 Nc6" → ["12.", "Nf3", "Nc6"]; "3... e5" (começou nas pretas) → ["3.", "…", "e5"].
static func dividir(linha: String) -> Array:
	var partes := linha.split(" ", false)
	if partes.is_empty():
		return ["", "", ""]
	var numero := partes[0]
	if numero.ends_with("..."):
		return [numero.trim_suffix(".."), "…", partes[1] if partes.size() > 1 else ""]
	return [numero, partes[1] if partes.size() > 1 else "", partes[2] if partes.size() > 2 else ""]


## As linhas mostradas, como vieram ("1. e4 e5\n2. Nf3").
func texto() -> String:
	return "\n".join(PackedStringArray(_linhas))


## O lance em destaque (o último), ou "".
func destacado() -> String:
	for rotulo in grade.find_children("*", "Label", true, false):
		var s := (rotulo as Label).get_theme_stylebox("normal") as StyleBoxFlat
		if s != null and s.bg_color.a > 0.0:
			return (rotulo as Label).text
	return ""


func _descer() -> void:
	if is_inside_tree():
		await get_tree().process_frame
		scroll_vertical = int(get_v_scroll_bar().max_value)
