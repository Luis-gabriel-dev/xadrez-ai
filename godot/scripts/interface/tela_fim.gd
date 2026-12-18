class_name TelaFim
extends Control
## O resultado, a análise do Stockfish e o resumo explicado (se pedido), por cima do
## tabuleiro, fora do painel. Tudo vem do campo `fim` do estado.

signal comando(nome: String, campos: Dictionary)

const LINHAS_RESUMO := 14

var titulo: Label
var analise: Label
var resumo: Label
var botao_resumo: Button
var botao_lichess: Button
var nova: Button
var sair: Button


func _init() -> void:
	name = "TelaFim"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	offset_right = -Painel.LARGURA - Painel.MARGEM
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	var caixa := PanelContainer.new()
	caixa.set_anchors_preset(Control.PRESET_FULL_RECT)
	caixa.offset_left = 40
	caixa.offset_right = -28
	caixa.offset_top = 40
	caixa.offset_bottom = -40
	add_child(caixa)
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 12)
	caixa.add_child(coluna)
	titulo = Tema.rotulo("", 26)
	coluna.add_child(titulo)
	var rolagem := ScrollContainer.new()
	rolagem.size_flags_vertical = Control.SIZE_EXPAND_FILL
	rolagem.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	coluna.add_child(rolagem)
	var textos := VBoxContainer.new()
	textos.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	textos.add_theme_constant_override("separation", 16)
	rolagem.add_child(textos)
	analise = Tema.rotulo("", 15)
	resumo = Tema.rotulo("", 15, Tema.COR_MENSAGEM["tutor"])
	textos.add_child(analise)
	textos.add_child(resumo)

	var linha := HBoxContainer.new()
	linha.alignment = BoxContainer.ALIGNMENT_CENTER
	linha.add_theme_constant_override("separation", 12)
	coluna.add_child(linha)
	botao_resumo = Tema.botao("Ver resumo explicado")
	botao_resumo.name = "Resumo"
	botao_resumo.pressed.connect(func(): comando.emit("resumo", {}))
	nova = Tema.botao("Nova partida", Tema.VERDE)
	nova.name = "NovaPartida"
	nova.pressed.connect(func(): comando.emit("nova_partida", {}))
	sair = Tema.botao("Sair")
	sair.name = "Sair"
	sair.pressed.connect(func(): comando.emit("sair", {}))
	botao_lichess = Tema.botao("Abrir no Lichess")
	botao_lichess.name = "Lichess"
	botao_lichess.pressed.connect(_abrir_lichess)
	for b in [botao_resumo, nova, sair, botao_lichess]:
		linha.add_child(b)


## Mostra o fim da partida (o dicionário `fim` do estado).
func mostrar(fim: Dictionary) -> void:
	titulo.text = fim.get("descricao", "Partida encerrada.")
	analise.text = fim.get("analise", "")
	botao_resumo.disabled = not fim.get("pode_pedir_resumo", false)
	botao_lichess.visible = fim.get("pode_abrir_lichess", false)
	var linhas = fim.get("resumo")
	if fim.get("preparando_resumo"):
		resumo.text = "Preparando o resumo..."
	elif linhas is Array:
		resumo.text = "\n".join(PackedStringArray(linhas.slice(0, LINHAS_RESUMO)))
	else:
		resumo.text = ""


## Volta o botão do Lichess ao texto de antes (numa partida nova).
func limpar() -> void:
	botao_lichess.text = "Abrir no Lichess"


func _abrir_lichess() -> void:
	comando.emit("lichess", {})
	botao_lichess.text = "Aberto no navegador"
