class_name TelaProgresso
extends Control
## O progresso da IA, por cima da tela inicial ou da tela de fim: o nível da IA que
## aprende, a tendência e os erros guardados em cima, o gráfico dos erros graves por
## partida no meio, e embaixo as mudanças de nível e as lições. Tudo vem do campo
## `progresso` do estado; Fechar manda `fechar_progresso`.

signal comando(nome: String, campos: Dictionary)

## Os mesmos textos do `xadrez --progresso`.
const SEM_PARTIDAS := "Nenhuma partida analisada ainda: jogue uma partida para ver o progresso da IA."
const SEM_MUDANCAS := "Ainda sem mudanças de nível ou de ajuste."
const SEM_LICOES := "Ainda sem lições: elas aparecem quando a IA repete um tipo de erro."
const LARGURA := 940.0
const ALTURA := 680.0

var perfil: Label
var subtitulo: Label
var aviso: Label
var conteudo: VBoxContainer
var nivel: Label
var nome_nivel: Label
var tendencia: Label
var frase: Label
var icone_tendencia: TextureRect
var guardados: Label
var grafico: GraficoProgresso
var cartao_grafico: PanelContainer
var vazio: Label
var mudancas: VBoxContainer
var titulo_licoes: Label
var licoes: VBoxContainer
var fechar: Button


func _init() -> void:
	name = "TelaProgresso"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	# O fundo escurecido pega o mouse: nada atrás (tabuleiro, telas) recebe o clique.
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
	topo.add_child(_icone("chart-column", 28, Tema.VIOLETA))
	var titulo := Tema.rotulo("Progresso da IA", 28, Tema.TEXTO, 300)
	titulo.autowrap_mode = TextServer.AUTOWRAP_OFF
	titulo.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	topo.add_child(titulo)
	perfil = Tema.etiqueta("", Tema.VIOLETA)
	perfil.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	topo.add_child(perfil)
	var vao := Control.new()
	vao.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	topo.add_child(vao)
	fechar = Tema.botao("Fechar", "normal", "x")
	fechar.name = "Fechar"
	fechar.pressed.connect(func(): comando.emit("fechar_progresso", {}))
	topo.add_child(fechar)

	aviso = Tema.rotulo("", 16, Tema.TEXTO_FRACO)
	aviso.size_flags_vertical = Control.SIZE_EXPAND_FILL
	aviso.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	aviso.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	coluna.add_child(aviso)

	conteudo = VBoxContainer.new()
	conteudo.size_flags_vertical = Control.SIZE_EXPAND_FILL
	conteudo.add_theme_constant_override("separation", 14)
	coluna.add_child(conteudo)

	# Três números em cima: o nível, a tendência e os erros guardados.
	var numeros := HBoxContainer.new()
	numeros.add_theme_constant_override("separation", 12)
	conteudo.add_child(numeros)
	nivel = Tema.rotulo("", 26, Tema.TEXTO, 600)
	nome_nivel = Tema.rotulo("", 13, Tema.TEXTO_FRACO)
	numeros.add_child(_numero("IA que aprende", "bot", nivel, nome_nivel))
	tendencia = Tema.rotulo("", 26, Tema.TEXTO, 600)
	frase = Tema.rotulo("", 13, Tema.TEXTO_FRACO)
	var cartao_tendencia := _numero("Tendência por 100 lances (1ª → 2ª metade)", "chart-column", tendencia, frase)
	icone_tendencia = cartao_tendencia.find_child("Icone", true, false)
	numeros.add_child(cartao_tendencia)
	guardados = Tema.rotulo("", 26, Tema.TEXTO, 600)
	numeros.add_child(_numero("Erros na memória", "brain", guardados, Tema.rotulo(
		"Lances ruins que a IA evita", 13, Tema.TEXTO_FRACO
	)))

	cartao_grafico = PanelContainer.new()
	cartao_grafico.add_theme_stylebox_override("panel", Tema.cartao(16))
	conteudo.add_child(cartao_grafico)
	var dentro := VBoxContainer.new()
	dentro.add_theme_constant_override("separation", 6)
	cartao_grafico.add_child(dentro)
	subtitulo = Tema.rotulo("", 13, Tema.TEXTO_FRACO, 500)
	dentro.add_child(subtitulo)
	grafico = GraficoProgresso.new()
	grafico.custom_minimum_size.y = 170
	dentro.add_child(grafico)
	vazio = Tema.rotulo(SEM_PARTIDAS, 15, Tema.TEXTO_FRACO)
	vazio.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vazio.custom_minimum_size.y = 80
	vazio.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	dentro.add_child(vazio)

	var listas := HBoxContainer.new()
	listas.size_flags_vertical = Control.SIZE_EXPAND_FILL
	listas.add_theme_constant_override("separation", 12)
	conteudo.add_child(listas)
	mudancas = VBoxContainer.new()
	listas.add_child(_lista(Tema.rotulo("Mudanças de nível", 13, Tema.TEXTO_FRACO, 500), "crown", mudancas))
	titulo_licoes = Tema.rotulo("Lições aprendidas", 13, Tema.TEXTO_FRACO, 500)
	licoes = VBoxContainer.new()
	var cartao_licoes := _lista(titulo_licoes, "graduation-cap", licoes)
	cartao_licoes.size_flags_stretch_ratio = 1.5
	listas.add_child(cartao_licoes)


static func _icone(nome: String, tamanho: int, cor: Color) -> TextureRect:
	var icone := TextureRect.new()
	icone.texture = Tema.icone(nome, tamanho)
	icone.modulate = cor
	icone.stretch_mode = TextureRect.STRETCH_KEEP_CENTERED
	icone.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	return icone


## Um cartão de número: o nome pequeno com ícone, o número grande e uma linha embaixo.
static func _numero(nome: String, nome_icone: String, valor: Label, linha: Label) -> PanelContainer:
	var cartao := PanelContainer.new()
	cartao.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	cartao.add_theme_stylebox_override("panel", Tema.cartao(14))
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 2)
	cartao.add_child(coluna)
	var cabeca := HBoxContainer.new()
	cabeca.add_theme_constant_override("separation", 8)
	coluna.add_child(cabeca)
	var icone := _icone(nome_icone, 16, Tema.VIOLETA)
	icone.name = "Icone"
	cabeca.add_child(icone)
	var rotulo := Tema.rotulo(nome, 13, Tema.TEXTO_FRACO, 500)
	rotulo.autowrap_mode = TextServer.AUTOWRAP_OFF
	cabeca.add_child(rotulo)
	valor.autowrap_mode = TextServer.AUTOWRAP_OFF
	coluna.add_child(valor)
	coluna.add_child(linha)
	return cartao


## Um cartão com título e uma lista que rola.
static func _lista(titulo: Label, nome_icone: String, itens: VBoxContainer) -> PanelContainer:
	var cartao := PanelContainer.new()
	cartao.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	cartao.add_theme_stylebox_override("panel", Tema.cartao(14))
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 8)
	cartao.add_child(coluna)
	var cabeca := HBoxContainer.new()
	cabeca.add_theme_constant_override("separation", 8)
	coluna.add_child(cabeca)
	cabeca.add_child(_icone(nome_icone, 16, Tema.VIOLETA))
	titulo.autowrap_mode = TextServer.AUTOWRAP_OFF
	cabeca.add_child(titulo)
	var rolagem := ScrollContainer.new()
	rolagem.size_flags_vertical = Control.SIZE_EXPAND_FILL
	rolagem.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	coluna.add_child(rolagem)
	itens.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	itens.add_theme_constant_override("separation", 10)
	rolagem.add_child(itens)
	return cartao


## Mostra o progresso (o dicionário `progresso` do estado).
func mostrar(prog: Dictionary) -> void:
	var erro = prog.get("erro")
	var carregando: bool = prog.get("carregando", false)
	perfil.text = str(prog.get("perfil", ""))
	perfil.visible = perfil.text != ""
	aviso.visible = carregando or erro is String
	conteudo.visible = not aviso.visible
	if carregando:
		aviso.text = "Lendo o progresso..."
	elif erro is String:
		aviso.text = erro
	if aviso.visible:
		return

	nivel.text = "Nível %d" % int(prog.get("nivel_atual", 1))
	nome_nivel.text = str(prog.get("nome_nivel", ""))
	var t = prog.get("tendencia")
	if t is Dictionary:
		tendencia.text = "%s → %s" % [GraficoProgresso.numero(float(t["antes"])), GraficoProgresso.numero(float(t["depois"]))]
		frase.text = _maiuscula(str(t["frase"]))
		var melhorou: bool = float(t["depois"]) < float(t["antes"])
		icone_tendencia.texture = Tema.icone("trending-down" if melhorou else "chart-column", 16)
	else:
		tendencia.text = "—"
		frase.text = "Aparece depois de 4 partidas analisadas"
		icone_tendencia.texture = Tema.icone("chart-column", 16)
	guardados.text = str(int(prog.get("erros_guardados", 0)))

	var partidas: Array = prog.get("partidas", [])
	var total := int(prog.get("total_partidas", partidas.size()))
	subtitulo.text = texto_do_subtitulo(partidas.size(), total)
	grafico.visible = not partidas.is_empty()
	vazio.visible = partidas.is_empty()
	grafico.mostrar(partidas)

	_preencher(mudancas, prog.get("mudancas", []).map(
		func(m): return ["%s · nível %d" % [_data(m["data"]), int(m["nivel"])], str(m["motivo"])]
	), SEM_MUDANCAS)
	var lista_licoes: Array = prog.get("licoes", [])
	var total_licoes := int(prog.get("total_licoes", lista_licoes.size()))
	titulo_licoes.text = "Lições aprendidas (%d)" % total_licoes if total_licoes else "Lições aprendidas"
	_preencher(licoes, lista_licoes.map(
		func(l): return ["%s · %s" % [_data(l["data"]), l["tipo"]], "“%s”" % l["texto"]]
	), SEM_LICOES)


static func _maiuscula(texto: String) -> String:
	return texto.left(1).to_upper() + texto.substr(1)


static func texto_do_subtitulo(mostradas: int, total: int) -> String:
	var base := "Erros graves da IA por 100 lances dela, em cada partida analisada"
	if mostradas < total:
		return "%s (as últimas %d de %d)" % [base, mostradas, total]
	return base


static func _data(data: String) -> String:
	var partes := data.split("-")
	return "%s/%s/%s" % [partes[2], partes[1], partes[0]] if partes.size() == 3 else data


## Troca os itens de uma lista: cada um é [linha pequena, texto]. Sem itens, o texto vazio.
static func _preencher(lista: VBoxContainer, itens: Array, sem_itens: String) -> void:
	for filho in lista.get_children():
		lista.remove_child(filho)
		filho.queue_free()
	if itens.is_empty():
		lista.add_child(Tema.rotulo(sem_itens, 14, Tema.TEXTO_FRACO))
		return
	for item in itens:
		var bloco := VBoxContainer.new()
		bloco.add_theme_constant_override("separation", 2)
		bloco.add_child(Tema.rotulo(item[0], 12, Tema.TEXTO_FRACO, 500))
		bloco.add_child(Tema.rotulo(item[1], 14))
		lista.add_child(bloco)
