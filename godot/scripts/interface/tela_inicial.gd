class_name TelaInicial
extends Control
## Perfil, cor, relógio, nível e modo iniciante, como a tela inicial do Ursina, em grupos
## de pílulas. As opções e o que está escolhido vêm do estado (`inicial`); cada botão
## manda um `escolher`.

signal comando(nome: String, campos: Dictionary)

## Quantos perfis cabem na linha (o principal e o escolhido sempre aparecem).
const PERFIS_MOSTRADOS := 4

var perfil: LinhaOpcoes
var cor: LinhaOpcoes
var relogio: LinhaOpcoes
var nivel: LinhaOpcoes
var iniciante: LinhaOpcoes
var campo_perfil: LineEdit
var erro: Label
var progresso: Button
var jogar: Button


func _init() -> void:
	name = "TelaInicial"
	set_anchors_preset(Control.PRESET_FULL_RECT)
	var caixa := PanelContainer.new()
	caixa.name = "Caixa"
	caixa.set_anchors_preset(Control.PRESET_CENTER)
	caixa.grow_horizontal = Control.GROW_DIRECTION_BOTH
	caixa.grow_vertical = Control.GROW_DIRECTION_BOTH
	caixa.custom_minimum_size.x = 800
	var estilo := Tema.caixa(Tema.GRAFITE, Tema.BORDA, 26, 32)
	caixa.add_theme_stylebox_override("panel", estilo)
	Tema.vidro(caixa)
	add_child(caixa)
	var coluna := VBoxContainer.new()
	coluna.add_theme_constant_override("separation", 18)
	caixa.add_child(coluna)

	# Título: "Xadrez" fino e "3D" grosso em violeta.
	var titulo := HBoxContainer.new()
	titulo.add_theme_constant_override("separation", 10)
	coluna.add_child(titulo)
	var xadrez := Tema.rotulo("Xadrez", 48, Tema.TEXTO, 300)
	xadrez.autowrap_mode = TextServer.AUTOWRAP_OFF
	var tres_d := Tema.rotulo("3D", 48, Tema.VIOLETA, 600)
	tres_d.autowrap_mode = TextServer.AUTOWRAP_OFF
	titulo.add_child(xadrez)
	titulo.add_child(tres_d)
	var subtitulo := Tema.rotulo(
		"Uma IA que começa fraca, guarda os próprios erros e melhora de verdade.", 16, Tema.TEXTO_FRACO
	)
	coluna.add_child(subtitulo)
	coluna.add_child(_espaco(2))

	var linha_perfil := HBoxContainer.new()
	linha_perfil.add_theme_constant_override("separation", 28)
	coluna.add_child(linha_perfil)
	perfil = LinhaOpcoes.new("Perfil")
	perfil.escolheu.connect(func(v): _escolher("perfil", v))
	linha_perfil.add_child(perfil)
	var novo := VBoxContainer.new()
	novo.add_theme_constant_override("separation", 6)
	linha_perfil.add_child(novo)
	novo.add_child(Tema.rotulo("Novo perfil", 13, Tema.TEXTO_FRACO, 500))
	var linha_novo := HBoxContainer.new()
	linha_novo.add_theme_constant_override("separation", 6)
	novo.add_child(linha_novo)
	campo_perfil = LineEdit.new()
	campo_perfil.name = "CampoPerfil"
	campo_perfil.placeholder_text = "Nome"
	campo_perfil.custom_minimum_size = Vector2(160, 42)
	campo_perfil.max_length = 20
	campo_perfil.text_submitted.connect(func(_t): _criar_perfil())
	linha_novo.add_child(campo_perfil)
	var criar := Tema.botao("Criar", "normal", "check")
	criar.name = "Criar"
	criar.custom_minimum_size.y = 42
	criar.pressed.connect(_criar_perfil)
	linha_novo.add_child(criar)
	erro = Tema.rotulo("", 13, Tema.ERRO)
	erro.custom_minimum_size.x = 240
	novo.add_child(erro)

	var linha_cor := HBoxContainer.new()
	linha_cor.add_theme_constant_override("separation", 28)
	coluna.add_child(linha_cor)
	cor = LinhaOpcoes.new("Sua cor")
	cor.escolheu.connect(func(v): _escolher("cor", v))
	linha_cor.add_child(cor)
	relogio = LinhaOpcoes.new("Relógio (minutos + segundos por lance)")
	relogio.escolheu.connect(func(v): _escolher("relogio", v))
	linha_cor.add_child(relogio)

	nivel = LinhaOpcoes.new("Nível da IA")
	nivel.escolheu.connect(func(v): _escolher("nivel", v))
	coluna.add_child(nivel)
	iniciante = LinhaOpcoes.new("Modo iniciante (destinos, avisos, dicas, táticas)")
	iniciante.escolheu.connect(func(v): _escolher("iniciante", v))
	coluna.add_child(iniciante)
	coluna.add_child(_espaco(4))

	# Embaixo: a ajuda do mouse à esquerda e o Jogar, em lima, à direita.
	var rodape := HBoxContainer.new()
	rodape.add_theme_constant_override("separation", 24)
	coluna.add_child(rodape)
	var ajuda := Tema.rotulo(
		"Clique na peça e depois no destino. Botão direito gira a câmera; a roda dá zoom; "
		+ "V vira o tabuleiro.",
		13,
		Tema.TEXTO_FRACO,
	)
	ajuda.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	ajuda.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	rodape.add_child(ajuda)
	progresso = Tema.botao("Progresso da IA", "normal", "chart-column")
	progresso.name = "Progresso"
	progresso.custom_minimum_size.y = 52
	progresso.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	progresso.pressed.connect(func(): comando.emit("ver_progresso", {}))
	rodape.add_child(progresso)
	jogar = Tema.botao("Jogar", "destaque", "play")
	jogar.name = "Jogar"
	jogar.custom_minimum_size = Vector2(200, 52)
	jogar.add_theme_font_size_override("font_size", 20)
	jogar.add_theme_font_override("font", Tema.fonte(600))
	jogar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	jogar.pressed.connect(func(): comando.emit("jogar", {}))
	rodape.add_child(jogar)


static func _espaco(altura: int) -> Control:
	var c := Control.new()
	c.custom_minimum_size.y = altura
	return c


## Mostra a tela inicial (o dicionário `inicial` do estado).
func mostrar(inicial: Dictionary) -> void:
	var e: Dictionary = inicial.get("escolhas", {})
	perfil.mostrar(perfis_mostrados(inicial.get("perfis", []), e.get("perfil")), e.get("perfil"))
	cor.mostrar([["Brancas", "brancas"], ["Pretas", "pretas"]], e.get("cor"))
	relogio.mostrar(_pares(inicial.get("relogios", [])), e.get("relogio"))
	nivel.mostrar(_pares(inicial.get("niveis", [])), e.get("nivel"))
	iniciante.mostrar([["Ligado", true], ["Desligado", false]], e.get("iniciante"))
	var texto_erro = inicial.get("erro")
	erro.text = texto_erro if texto_erro is String else ""
	erro.visible = erro.text != ""


## Os perfis da linha: o principal, o escolhido e os outros até `PERFIS_MOSTRADOS`.
static func perfis_mostrados(perfis: Array, escolhido: Variant) -> Array:
	if perfis.is_empty():
		return []
	var mostrados := [perfis[0]]
	for p in perfis.slice(1):
		if p.get("chave") == escolhido:
			mostrados.append(p)
	for p in perfis.slice(1):
		if mostrados.size() >= PERFIS_MOSTRADOS:
			break
		if not mostrados.has(p):
			mostrados.append(p)
	return mostrados.map(func(p): return [str(p["nome"]).left(12), p["chave"]])


static func _pares(opcoes: Array) -> Array:
	return opcoes.map(func(o): return [o["nome"], o["valor"]])


func _escolher(campo: String, valor: Variant) -> void:
	comando.emit("escolher", {campo: Tema.valor_para_enviar(valor)})


func _criar_perfil() -> void:
	var nome := campo_perfil.text.strip_edges()
	if nome == "":
		return
	comando.emit("criar_perfil", {"nome": nome})
	campo_perfil.text = ""
	if campo_perfil.is_inside_tree():
		campo_perfil.release_focus()
