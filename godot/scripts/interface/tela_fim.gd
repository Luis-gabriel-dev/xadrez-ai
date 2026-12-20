class_name TelaFim
extends Control
## O resultado, a análise do Stockfish e o resumo explicado (se pedido), por cima do
## tabuleiro, fora do painel. Tudo vem do campo `fim` do estado. Aparece devagar depois
## do anúncio (`aparecer`) e minimiza para mostrar a posição final (`minimizar`): fica só
## uma pílula para voltar, e o mouse passa para a câmera.

signal comando(nome: String, campos: Dictionary)
## A tela foi minimizada (true) ou voltou (false).
signal minimizou(sim: bool)

const LINHAS_RESUMO := 14
const APARECER_S := 0.9
const MINIMIZAR_S := 0.25

var titulo: Label
var analise: Label
var resumo: Label
var cartao_analise: PanelContainer
var cartao_resumo: PanelContainer
var botao_resumo: Button
var botao_lichess: Button
var progresso: Button
var replay: Button
var nova: Button
var sair: Button
var caixa: PanelContainer
var botao_minimizar: Button
## A pílula que traz a tela de volta, no alto do tabuleiro.
var botao_voltar: Button
var minimizada := false
var _tween: Tween


func _init() -> void:
	name = "TelaFim"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	offset_right = -Painel.LARGURA - Painel.MARGEM
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	caixa = PanelContainer.new()
	caixa.name = "Caixa"
	caixa.set_anchors_preset(Control.PRESET_FULL_RECT)
	caixa.offset_left = 40
	caixa.offset_right = -28
	caixa.offset_top = 40
	caixa.offset_bottom = -40
	caixa.add_theme_stylebox_override("panel", Tema.caixa(Tema.GRAFITE, Tema.BORDA, 26, 28))
	Tema.vidro(caixa)
	add_child(caixa)
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 16)
	caixa.add_child(coluna)

	var topo := HBoxContainer.new()
	topo.add_theme_constant_override("separation", 14)
	coluna.add_child(topo)
	var coroa := TextureRect.new()
	coroa.texture = Tema.icone("crown", 30)
	coroa.modulate = Tema.LIMA
	coroa.stretch_mode = TextureRect.STRETCH_KEEP_CENTERED
	coroa.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	topo.add_child(coroa)
	titulo = Tema.rotulo("", 30, Tema.TEXTO, 300)
	titulo.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	topo.add_child(titulo)
	# No alto, os dois jeitos de olhar o tabuleiro: rever a partida e ver a posição final.
	replay = Tema.botao("Replay", "normal", "film")
	replay.name = "Replay"
	replay.tooltip_text = "Rever a partida lance a lance"
	replay.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	replay.custom_minimum_size.y = 40
	replay.pressed.connect(func(): comando.emit("abrir_replay", {}))
	topo.add_child(replay)
	botao_minimizar = Tema.botao("Ver tabuleiro", "normal", "minimize-2")
	botao_minimizar.name = "Minimizar"
	botao_minimizar.tooltip_text = "Esconde esta tela para ver a posição final (Esc volta)"
	botao_minimizar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	botao_minimizar.custom_minimum_size.y = 40
	botao_minimizar.pressed.connect(minimizar.bind(true))
	topo.add_child(botao_minimizar)

	var rolagem := ScrollContainer.new()
	rolagem.size_flags_vertical = Control.SIZE_EXPAND_FILL
	rolagem.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	coluna.add_child(rolagem)
	var textos := VBoxContainer.new()
	textos.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	textos.add_theme_constant_override("separation", 12)
	rolagem.add_child(textos)
	analise = Tema.rotulo("", 15)
	resumo = Tema.rotulo("", 15)
	cartao_analise = _cartao("Análise do Stockfish", "sparkles", analise)
	cartao_resumo = _cartao("Resumo explicado", "graduation-cap", resumo)
	textos.add_child(cartao_analise)
	textos.add_child(cartao_resumo)

	var linha := HBoxContainer.new()
	linha.alignment = BoxContainer.ALIGNMENT_CENTER
	linha.add_theme_constant_override("separation", 10)
	coluna.add_child(linha)
	botao_resumo = Tema.botao("Resumo explicado", "normal", "graduation-cap")
	botao_resumo.name = "Resumo"
	botao_resumo.pressed.connect(func(): comando.emit("resumo", {}))
	botao_lichess = Tema.botao("Abrir no Lichess", "normal", "book-open")
	botao_lichess.name = "Lichess"
	botao_lichess.pressed.connect(_abrir_lichess)
	progresso = Tema.botao("Progresso da IA", "normal", "chart-column")
	progresso.name = "Progresso"
	progresso.pressed.connect(func(): comando.emit("ver_progresso", {}))
	sair = Tema.botao("Sair", "normal", "log-out")
	sair.name = "Sair"
	sair.pressed.connect(func(): comando.emit("sair", {}))
	nova = Tema.botao("Nova partida", "destaque", "rotate-ccw")
	nova.name = "NovaPartida"
	nova.add_theme_font_override("font", Tema.fonte(600))
	nova.pressed.connect(func(): comando.emit("nova_partida", {}))
	for b in [botao_resumo, botao_lichess, progresso, sair, nova]:
		b.custom_minimum_size.y = 44
		linha.add_child(b)

	botao_voltar = Tema.botao("Voltar ao resultado", "escolhido", "maximize-2")
	botao_voltar.name = "Voltar"
	botao_voltar.custom_minimum_size.y = 44
	botao_voltar.set_anchors_preset(Control.PRESET_CENTER_TOP)
	botao_voltar.grow_horizontal = Control.GROW_DIRECTION_BOTH
	botao_voltar.offset_top = 24
	botao_voltar.visible = false
	botao_voltar.pressed.connect(minimizar.bind(false))
	add_child(botao_voltar)
	for b in [botao_minimizar, botao_voltar]:
		Tema.animar_clique(b)


## Um cartão com um título pequeno (ícone e nome) e o texto embaixo.
static func _cartao(nome: String, nome_icone: String, texto: Label) -> PanelContainer:
	var cartao := PanelContainer.new()
	cartao.add_theme_stylebox_override("panel", Tema.cartao(16))
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 8)
	cartao.add_child(coluna)
	var cabeca := HBoxContainer.new()
	cabeca.add_theme_constant_override("separation", 8)
	coluna.add_child(cabeca)
	var icone := TextureRect.new()
	icone.texture = Tema.icone(nome_icone, 16)
	icone.modulate = Tema.VIOLETA
	icone.stretch_mode = TextureRect.STRETCH_KEEP_CENTERED
	cabeca.add_child(icone)
	var rotulo := Tema.rotulo(nome, 13, Tema.TEXTO_FRACO, 500)
	rotulo.autowrap_mode = TextServer.AUTOWRAP_OFF
	cabeca.add_child(rotulo)
	coluna.add_child(texto)
	return cartao


## Mostra o fim da partida (o dicionário `fim` do estado).
func mostrar(fim: Dictionary) -> void:
	titulo.text = fim.get("descricao", "Partida encerrada.")
	analise.text = fim.get("analise", "")
	botao_resumo.disabled = not fim.get("pode_pedir_resumo", false)
	# Só depois da análise: o gráfico já traz a partida que acabou.
	progresso.disabled = fim.get("analisando", false)
	botao_lichess.visible = fim.get("pode_abrir_lichess", false)
	# Sem lances, não há o que rever (o mesmo vale para o Lichess).
	replay.visible = botao_lichess.visible
	var linhas = fim.get("resumo")
	if fim.get("preparando_resumo"):
		resumo.text = "Preparando o resumo..."
	elif linhas is Array:
		resumo.text = "\n".join(PackedStringArray(linhas.slice(0, LINHAS_RESUMO)))
	else:
		resumo.text = ""
	cartao_analise.visible = analise.text != ""
	cartao_resumo.visible = resumo.text != ""


## Volta ao começo (numa partida nova): o texto do Lichess e a tela inteira, sem minimizar.
func limpar() -> void:
	botao_lichess.text = "Abrir no Lichess"
	if _tween != null:
		_tween.kill()
	minimizada = false
	modulate.a = 1.0
	caixa.visible = true
	caixa.modulate.a = 1.0
	botao_voltar.visible = false


## Aparece devagar (depois do anúncio do fim).
func aparecer() -> void:
	visible = true
	if _tween != null:
		_tween.kill()
	if not is_inside_tree():
		return
	modulate.a = 0.0
	_tween = create_tween()
	_tween.tween_property(self, "modulate:a", 1.0, APARECER_S) \
		.set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_OUT)


## Se ainda está aparecendo ou minimizando.
func animando() -> bool:
	return _tween != null and _tween.is_valid() and _tween.is_running()


## Esconde a caixa e deixa só a pílula de voltar (true), ou traz a caixa de volta (false).
func minimizar(sim: bool) -> void:
	if sim == minimizada:
		return
	minimizada = sim
	if _tween != null:
		_tween.kill()
	modulate.a = 1.0
	botao_voltar.visible = sim
	caixa.visible = true
	if is_inside_tree():
		_tween = create_tween()
		if sim:
			_tween.tween_property(caixa, "modulate:a", 0.0, MINIMIZAR_S)
			_tween.tween_callback(func(): caixa.visible = false)
		else:
			_tween.tween_property(caixa, "modulate:a", 1.0, MINIMIZAR_S)
	else:
		caixa.visible = not sim
		caixa.modulate.a = 0.0 if sim else 1.0
	minimizou.emit(sim)


func _abrir_lichess() -> void:
	comando.emit("lichess", {})
	botao_lichess.text = "Aberto no navegador"
