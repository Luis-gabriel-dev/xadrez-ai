class_name TelaReplays
extends Control
## A lista das partidas gravadas do perfil, por cima da tela inicial: as favoritas antes,
## depois as mais novas, com o filtro Todas/Favoritas. Cada linha tem a estrela (manda
## `marcar_replay`) e o Assistir (`abrir_replay`). Tudo vem do campo `replays` do estado.

signal comando(nome: String, campos: Dictionary)

const LARGURA := 860.0
const ALTURA := 640.0
const SEM_PARTIDAS := "Nenhuma partida gravada ainda: jogue uma partida para ver o replay dela aqui."
const SEM_FAVORITAS := "Nenhuma favorita ainda: marque uma partida com a estrela."
const FILTROS := [["Todas", "todas"], ["Favoritas", "favoritas"]]

var perfil: Label
var filtro: LinhaOpcoes
var aviso: Label
var rolagem: ScrollContainer
var linhas: VBoxContainer
var fechar: Button
## "todas" ou "favoritas" (o filtro é só da tela).
var mostrando := "todas"
var _lista: Dictionary = {}
var _desenhado := ""


func _init() -> void:
	name = "TelaReplays"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# O fundo escurecido pega o mouse: nada atrás recebe o clique.
	var fundo := ColorRect.new()
	fundo.name = "Fundo"
	fundo.color = Color(0, 0, 0, 0.45)
	fundo.set_anchors_preset(Control.PRESET_FULL_RECT)
	fundo.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(fundo)

	var caixa := PanelContainer.new()
	caixa.name = "Caixa"
	caixa.set_anchors_preset(Control.PRESET_CENTER)
	caixa.grow_horizontal = Control.GROW_DIRECTION_BOTH
	caixa.grow_vertical = Control.GROW_DIRECTION_BOTH
	caixa.custom_minimum_size = Vector2(LARGURA, ALTURA)
	caixa.add_theme_stylebox_override("panel", Tema.caixa(Tema.GRAFITE, Tema.BORDA, 26, 28))
	Tema.vidro(caixa)
	add_child(caixa)
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 14)
	caixa.add_child(coluna)

	var topo := HBoxContainer.new()
	topo.add_theme_constant_override("separation", 12)
	coluna.add_child(topo)
	var icone := TextureRect.new()
	icone.texture = Tema.icone("film", 28)
	icone.modulate = Tema.VIOLETA
	icone.stretch_mode = TextureRect.STRETCH_KEEP_CENTERED
	topo.add_child(icone)
	var titulo := Tema.rotulo("Replays", 28, Tema.TEXTO, 300)
	titulo.autowrap_mode = TextServer.AUTOWRAP_OFF
	titulo.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	topo.add_child(titulo)
	perfil = Tema.etiqueta("", Tema.VIOLETA)
	perfil.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	topo.add_child(perfil)
	var vao := Control.new()
	vao.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	topo.add_child(vao)
	filtro = LinhaOpcoes.new("")
	filtro.rotulo.visible = false
	filtro.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	filtro.escolheu.connect(func(v): mostrando = str(v); _desenhar())
	topo.add_child(filtro)
	fechar = Tema.botao("Fechar", "normal", "x")
	fechar.name = "Fechar"
	fechar.pressed.connect(func(): comando.emit("fechar_replays", {}))
	topo.add_child(fechar)

	coluna.add_child(Tema.rotulo(
		"Todas as partidas ficam guardadas (são pequenas). A estrela separa as que você quer achar depois.",
		13, Tema.TEXTO_FRACO,
	))
	aviso = Tema.rotulo("", 16, Tema.TEXTO_FRACO)
	aviso.size_flags_vertical = Control.SIZE_EXPAND_FILL
	aviso.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	aviso.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	coluna.add_child(aviso)
	rolagem = ScrollContainer.new()
	rolagem.name = "Rolagem"
	rolagem.size_flags_vertical = Control.SIZE_EXPAND_FILL
	rolagem.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	coluna.add_child(rolagem)
	linhas = VBoxContainer.new()
	linhas.name = "Linhas"
	linhas.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	linhas.add_theme_constant_override("separation", 8)
	rolagem.add_child(linhas)
	filtro.mostrar(FILTROS, mostrando)


## Mostra a lista (o campo `replays` do estado). `abrindo` é o campo `replay` enquanto ele
## é lido do banco (ou deu erro): a lista mostra o aviso.
func mostrar(lista: Dictionary, abrindo: Variant = null) -> void:
	_lista = lista
	perfil.text = str(lista.get("perfil", ""))
	perfil.visible = perfil.text != ""
	if abrindo is Dictionary and abrindo.get("erro"):
		_avisar(str(abrindo["erro"]))
	elif abrindo is Dictionary and abrindo.get("carregando"):
		_avisar("Abrindo o replay...")
	elif lista.get("carregando"):
		_avisar("Lendo as partidas...")
	elif lista.get("erro"):
		_avisar(str(lista["erro"]))
	else:
		_desenhar()


func _avisar(texto: String) -> void:
	aviso.text = texto
	aviso.visible = true
	rolagem.visible = false
	_desenhado = ""


## As linhas do filtro escolhido; refeitas só quando algo muda.
func _desenhar() -> void:
	filtro.mostrar(FILTROS, mostrando)
	var itens := itens_filtrados(_lista.get("itens", []), mostrando)
	var marca := "%s|%s" % [mostrando, JSON.stringify(itens)]
	aviso.visible = itens.is_empty()
	rolagem.visible = not itens.is_empty()
	aviso.text = SEM_FAVORITAS if mostrando == "favoritas" else SEM_PARTIDAS
	if marca == _desenhado:
		return
	_desenhado = marca
	for filho in linhas.get_children():
		linhas.remove_child(filho)
		filho.queue_free()
	for item in itens:
		linhas.add_child(_linha(item))


static func itens_filtrados(itens: Array, filtro_: String) -> Array:
	if filtro_ != "favoritas":
		return itens
	return itens.filter(func(i): return bool(i.get("favorita")))


## Uma partida: a estrela, o resultado com a data, os detalhes e o Assistir.
func _linha(item: Dictionary) -> PanelContainer:
	var id = Tema.valor_para_enviar(item.get("id"))
	var cartao := PanelContainer.new()
	cartao.name = "Partida%s" % id
	cartao.add_theme_stylebox_override("panel", Tema.cartao(12))
	var fila := HBoxContainer.new()
	fila.add_theme_constant_override("separation", 14)
	cartao.add_child(fila)

	var estrela := Tema.botao("", "normal", "star")
	estrela.name = "Estrela"
	estrela.custom_minimum_size = Vector2(44, 40)
	estrela.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var favorita := bool(item.get("favorita"))
	PainelReplay.pintar_estrela(estrela, favorita)
	estrela.pressed.connect(func(): comando.emit("marcar_replay", {"id": id, "favorita": not favorita}))
	fila.add_child(estrela)

	var textos := VBoxContainer.new()
	textos.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	textos.add_theme_constant_override("separation", 2)
	fila.add_child(textos)
	var cima := HBoxContainer.new()
	cima.add_theme_constant_override("separation", 10)
	textos.add_child(cima)
	var cor: Color = PainelReplay.COR_DO_DESFECHO.get(str(item.get("desfecho", "")), Tema.TEXTO)
	var resultado := Tema.etiqueta(str(item.get("texto", "")), cor)
	resultado.name = "Resultado"
	resultado.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	cima.add_child(resultado)
	var data := Tema.rotulo(str(item.get("data", "")), 15, Tema.TEXTO, 500)
	data.autowrap_mode = TextServer.AUTOWRAP_OFF
	cima.add_child(data)
	var n := int(item.get("lances", 0))
	var detalhes := Tema.rotulo("Você de %s · %s · %d lance%s" % [
		item.get("cor_jogador", ""), item.get("ia", ""), n, "" if n == 1 else "s",
	], 13, Tema.TEXTO_FRACO)
	detalhes.name = "Detalhes"
	textos.add_child(detalhes)
	var abertura := str(item.get("abertura", ""))
	if abertura != "":
		var rotulo := Tema.rotulo(abertura, 13, Tema.COR_MENSAGEM["abertura"])
		rotulo.name = "Abertura"
		textos.add_child(rotulo)

	var assistir := Tema.botao("Assistir", "escolhido", "play")
	assistir.name = "Assistir"
	assistir.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	assistir.pressed.connect(func(): comando.emit("abrir_replay", {"id": id}))
	fila.add_child(assistir)
	return cartao


## Os cartões na tela agora, na ordem.
func cartoes() -> Array:
	return linhas.get_children().filter(func(c): return not c.is_queued_for_deletion())
