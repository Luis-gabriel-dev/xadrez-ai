class_name SeletorPerfil
extends VBoxContainer
## O perfil da tela inicial: um botão com o perfil escolhido que, clicado, abre por cima
## uma lista com busca e rolagem, para muitos perfis não bagunçarem a tela. Escolher, clicar
## fora (o clique só fecha, não aperta o que estava atrás) ou o Esc fecham a lista.

signal escolheu(chave: String)

const LARGURA := 240.0
const LARGURA_LISTA := 280.0
const ALTURA_ITEM := 38.0
## A lista rola depois de tantos perfis.
const ITENS_VISIVEIS := 6
## Os nomes no botão e na lista são cortados aqui (o perfil tem até 20 letras).
const LETRAS := 20

var rotulo: Label
var botao: Button
## A lista que abre: fica por cima de tudo (top_level), embaixo do botão.
var lista: PanelContainer
var busca: LineEdit
var rolagem: ScrollContainer
var itens: VBoxContainer

## [{chave, nome}] na ordem do estado (o principal primeiro).
var perfis: Array = []
var escolhido := ""


func _init() -> void:
	name = "SeletorPerfil"
	add_theme_constant_override("separation", 6)
	rotulo = Tema.rotulo("Perfil", 13, Tema.TEXTO_FRACO, 500)
	add_child(rotulo)
	botao = Tema.botao("", "normal", "chevron-down")
	botao.name = "Escolher"
	botao.custom_minimum_size = Vector2(LARGURA, 42)
	botao.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	botao.alignment = HORIZONTAL_ALIGNMENT_LEFT
	botao.icon_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	botao.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	botao.clip_text = true
	botao.pressed.connect(func(): fechar() if lista.visible else abrir())
	add_child(botao)

	lista = PanelContainer.new()
	lista.name = "Lista"
	lista.top_level = true
	lista.custom_minimum_size.x = LARGURA_LISTA
	lista.add_theme_stylebox_override("panel", Tema.caixa(Tema.GRAFITE, Tema.BORDA, Tema.RAIO_CARTAO, 10))
	Tema.vidro(lista)
	lista.visible = false
	add_child(lista)
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 8)
	lista.add_child(coluna)
	busca = LineEdit.new()
	busca.name = "Busca"
	busca.placeholder_text = "Buscar perfil"
	busca.right_icon = Tema.icone("search", 16)
	busca.custom_minimum_size.y = 38
	busca.text_changed.connect(func(_t): _preencher())
	busca.text_submitted.connect(func(_t): escolher_primeiro())
	# O Esc com o cursor na busca: o campo fica com a tecla, então fecha por aqui.
	busca.gui_input.connect(func(e: InputEvent):
		if e is InputEventKey and e.pressed and e.keycode == KEY_ESCAPE:
			fechar()
			busca.accept_event()
	)
	coluna.add_child(busca)
	rolagem = ScrollContainer.new()
	rolagem.name = "Rolagem"
	rolagem.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	coluna.add_child(rolagem)
	itens = VBoxContainer.new()
	itens.name = "Itens"
	itens.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	itens.add_theme_constant_override("separation", 2)
	rolagem.add_child(itens)


## Mostra os perfis e o escolhido (do estado da tela inicial).
func mostrar(perfis_: Array, escolhido_: Variant) -> void:
	perfis = perfis_
	escolhido = str(escolhido_) if escolhido_ != null else ""
	botao.text = nome_de(perfis, escolhido).left(LETRAS)
	botao.tooltip_text = nome_de(perfis, escolhido)
	if lista.visible:
		_preencher()


## O nome do perfil `chave`, ou a própria chave se ele não está na lista.
static func nome_de(perfis_: Array, chave: String) -> String:
	for p in perfis_:
		if str(p.get("chave")) == chave:
			return str(p.get("nome"))
	return chave


## O texto sem acentos e em minúsculas, para a busca achar "Jose" em "José".
static func normalizar(texto: String) -> String:
	var de := "áàâãäéèêëíìîïóòôõöúùûüç"
	var para := "aaaaaeeeeiiiiooooouuuuc"
	var saida := texto.to_lower()
	for i in de.length():
		saida = saida.replace(de[i], para[i])
	return saida


## Os perfis cujo nome contém `texto` (sem diferença de acento e maiúscula), na mesma ordem.
static func filtrar(perfis_: Array, texto: String) -> Array:
	var procurado := normalizar(texto.strip_edges())
	if procurado == "":
		return perfis_.duplicate()
	return perfis_.filter(func(p): return normalizar(str(p.get("nome"))).contains(procurado))


func abrir() -> void:
	busca.text = ""
	_preencher()
	var tela := get_viewport_rect().size if is_inside_tree() else Vector2(1280, 800)
	var pos := botao.global_position + Vector2(0.0, botao.size.y + 6.0)
	lista.position = Vector2(pos.x, minf(pos.y, maxf(tela.y - lista.get_combined_minimum_size().y - 12.0, 12.0)))
	lista.visible = true
	if busca.is_inside_tree():
		busca.grab_focus()


func fechar() -> void:
	lista.visible = false
	if busca.is_inside_tree() and busca.has_focus():
		busca.release_focus()


## A altura da parte que rola: até `ITENS_VISIVEIS` perfis, todos; com mais, meio item a
## mais aparece cortado embaixo, para mostrar que a lista continua.
static func altura_da_lista(quantos: int) -> float:
	if quantos > ITENS_VISIVEIS:
		return ALTURA_ITEM * (ITENS_VISIVEIS + 0.5)
	return ALTURA_ITEM * maxi(quantos, 1)


## Os nomes que a lista mostra agora (para os testes).
func nomes_na_lista() -> PackedStringArray:
	var nomes := PackedStringArray()
	for item in itens.get_children():
		if item is Button:
			nomes.append(item.tooltip_text)
	return nomes


## Enter na busca: escolhe o primeiro perfil que aparece.
func escolher_primeiro() -> void:
	var achados := filtrar(perfis, busca.text)
	if not achados.is_empty():
		_escolher(str(achados[0]["chave"]))


func _escolher(chave: String) -> void:
	fechar()
	if chave != escolhido:
		escolheu.emit(chave)


func _preencher() -> void:
	for filho in itens.get_children():
		itens.remove_child(filho)
		filho.queue_free()
	var achados := filtrar(perfis, busca.text)
	for p in achados:
		var chave := str(p["chave"])
		var b := Tema.botao(str(p["nome"]).left(LETRAS), "escolhido" if chave == escolhido else "normal")
		b.name = "Perfil_" + chave
		b.tooltip_text = str(p["nome"])
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size.y = ALTURA_ITEM - 2.0
		if chave != escolhido:
			# Fora do escolhido, só o texto; o fundo aparece com o mouse em cima.
			var vazio := Tema.estilo_do_botao("normal", "normal") as StyleBoxFlat
			vazio.bg_color = Color(0, 0, 0, 0)
			vazio.border_color = Color(0, 0, 0, 0)
			b.add_theme_stylebox_override("normal", vazio)
		b.pressed.connect(_escolher.bind(chave))
		itens.add_child(b)
	if achados.is_empty():
		itens.add_child(Tema.rotulo("Nenhum perfil com esse nome.", 13, Tema.TEXTO_FRACO))
	rolagem.custom_minimum_size.y = altura_da_lista(achados.size())
	# Por cima de tudo (top_level), a caixa não encolhe sozinha quando a busca filtra.
	lista.reset_size()


## Um clique (botão esquerdo ou direito) fora da lista aberta fecha a lista e fica por
## aqui. Olhado antes de todos (_input), porque a lista fica por cima de tudo (top_level).
func clique_fora(evento: InputEvent) -> bool:
	if not lista.visible or not evento is InputEventMouseButton or not evento.pressed:
		return false
	if evento.button_index not in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT]:
		return false
	return not lista.get_global_rect().has_point(evento.position)


func _input(evento: InputEvent) -> void:
	if clique_fora(evento):
		fechar()
		get_viewport().set_input_as_handled()


func _unhandled_key_input(evento: InputEvent) -> void:
	if lista.visible and evento is InputEventKey and evento.pressed and evento.keycode == KEY_ESCAPE:
		fechar()
		get_viewport().set_input_as_handled()


func _notification(o_que: int) -> void:
	# A tela inicial sumiu (a partida começou): a lista não fica aberta sozinha na tela.
	if o_que == NOTIFICATION_VISIBILITY_CHANGED and not is_visible_in_tree():
		fechar()
