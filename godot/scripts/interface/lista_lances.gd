class_name ListaLances
extends ScrollContainer
## Os lances da partida numa tabela (número, brancas, pretas), com rolagem; o lance em
## destaque (o último, na partida; o atual, no replay) fica numa pílula violeta e a lista
## rola sozinha até ele. No replay os lances são clicáveis (`clicavel`).

## Clicou no lance `meio_lance` (1 é o primeiro lance da partida).
signal escolheu(meio_lance: int)

## A largura da célula de cada lance, em px.
const LARGURA_LANCE := 96

var grade: GridContainer
## Se os lances respondem ao clique (o replay).
var clicavel := false
var _linhas: Array = []
## Os rótulos dos lances, na ordem em que foram jogados (o índice + 1 é o meio-lance).
var _lances: Array[Label] = []
var _destaque := -2


func _init() -> void:
	name = "Lances"
	horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	grade = GridContainer.new()
	grade.columns = 3
	grade.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	grade.add_theme_constant_override("h_separation", 6)
	grade.add_theme_constant_override("v_separation", 2)
	add_child(grade)


## `linhas` é o `historico` do estado: ["1. e4 e5", "2. Nf3", ...]. `destaque` é o
## meio-lance em destaque (1 é o primeiro; 0, nenhum; -1, o último).
func mostrar(linhas: Array, destaque := -1) -> void:
	if linhas != _linhas:
		_linhas = linhas.duplicate()
		_montar()
		_destaque = -2
	var alvo := _lances.size() if destaque < 0 else mini(destaque, _lances.size())
	if alvo == _destaque:
		return
	_destaque = alvo
	for i in _lances.size():
		var s := _lances[i].get_theme_stylebox("normal") as StyleBoxFlat
		s.bg_color = Color(Tema.VIOLETA, 0.3) if i + 1 == alvo else Color(0, 0, 0, 0)
	_rolar.call_deferred()


func _montar() -> void:
	for filho in grade.get_children():
		grade.remove_child(filho)
		filho.queue_free()
	_lances.clear()
	for linha in _linhas:
		var partes := dividir(str(linha))
		var numero := Tema.rotulo(partes[0], 14, Tema.TEXTO_FRACO)
		numero.custom_minimum_size.x = 34
		grade.add_child(numero)
		for coluna in [1, 2]:
			# A célula tem largura fixa (as colunas ficam alinhadas); a pílula abraça o lance.
			var celula := HBoxContainer.new()
			celula.custom_minimum_size.x = LARGURA_LANCE
			grade.add_child(celula)
			var texto: String = partes[coluna]
			var lance := Tema.rotulo(texto, 15, Tema.TEXTO, 500)
			lance.autowrap_mode = TextServer.AUTOWRAP_OFF
			lance.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
			var s := StyleBoxFlat.new()
			s.bg_color = Color(0, 0, 0, 0)
			s.set_corner_radius_all(8)
			s.content_margin_left = 8
			s.content_margin_right = 8
			s.content_margin_top = 1
			s.content_margin_bottom = 1
			s.anti_aliasing = true
			lance.add_theme_stylebox_override("normal", s)
			celula.add_child(lance)
			if texto == "" or texto == "…":
				continue
			_lances.append(lance)
			if clicavel:
				var meio_lance := _lances.size()
				lance.mouse_filter = Control.MOUSE_FILTER_STOP
				lance.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
				lance.gui_input.connect(func(e: InputEvent): _ao_clicar(e, meio_lance))


func _ao_clicar(evento: InputEvent, meio_lance: int) -> void:
	if evento is InputEventMouseButton and evento.pressed and evento.button_index == MOUSE_BUTTON_LEFT:
		escolheu.emit(meio_lance)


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


## O lance em destaque, ou "".
func destacado() -> String:
	if _destaque >= 1 and _destaque <= _lances.size():
		return _lances[_destaque - 1].text
	return ""


## O rótulo do meio-lance `n` (1 é o primeiro), ou null.
func rotulo_do_lance(n: int) -> Label:
	return _lances[n - 1] if n >= 1 and n <= _lances.size() else null


## Rola até o lance em destaque (no fim, se é o último).
func _rolar() -> void:
	if not is_inside_tree():
		return
	await get_tree().process_frame
	if _destaque >= _lances.size() or _destaque < 1:
		scroll_vertical = int(get_v_scroll_bar().max_value) if _destaque >= 1 else 0
	else:
		ensure_control_visible(_lances[_destaque - 1])
