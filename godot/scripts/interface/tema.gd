class_name Tema
## Cores, letra, ícones e estilos da interface (docs/VISUAL.md, Interface): grafite quase
## preto e translúcido com vidro fosco, cartões arredondados, botões em pílula, violeta
## como cor principal e lima só no que pede ação.

const GRAFITE := Color(0.07, 0.07, 0.095)  # o fundo dos painéis, misturado ao vidro
const OPACIDADE_VIDRO := 0.72
const BORDA := Color(0.2, 0.2, 0.25)  # a borda dos painéis (fica sobre o vidro)
const CARTAO := Color(1, 1, 1, 0.045)
const BORDA_CARTAO := Color(1, 1, 1, 0.07)
const TEXTO := Color(0.95, 0.945, 0.97)
const TEXTO_FRACO := Color(0.56, 0.55, 0.64)
const TEXTO_ESCURO := Color(0.08, 0.08, 0.1)
const VIOLETA := Color(0.545, 0.486, 0.965)  # #8B7CF6
const LIMA := Color(0.784, 0.961, 0.376)  # #C8F560
const VERMELHO := Color(0.94, 0.38, 0.43)
const BOTAO := Color(1, 1, 1, 0.07)
const ESCOLHIDO := VIOLETA
const ERRO := Color(1.0, 0.5, 0.45)
const COR_MENSAGEM := {
	"ia": Color(0.68, 0.64, 1.0),
	"tutor": LIMA,
	"aviso": Color(1.0, 0.65, 0.3),
	"tatica": Color(1.0, 0.86, 0.35),
	"info": Color(0.62, 0.78, 1.0),
	"abertura": Color(0.62, 0.78, 1.0),
	"erro": Color(1.0, 0.45, 0.4),
}
## O ícone e o nome de cada tipo de fala do balão.
const TIPO_MENSAGEM := {
	"ia": ["bot", "IA"],
	"tutor": ["graduation-cap", "Tutor"],
	"aviso": ["info", "Aviso"],
	"tatica": ["swords", "Tática"],
	"info": ["info", "Info"],
	"abertura": ["book-open", "Abertura"],
	"erro": ["x", "Erro"],
}
const TAMANHO := 16
const RAIO_CARTAO := 18
const RAIO_PILULA := 100  # a StyleBoxFlat limita à metade da altura: vira pílula
## Os tipos de botão: normal (cinza), escolhido (violeta), destaque (lima), perigo (contorno vermelho).
const TIPOS := ["normal", "escolhido", "destaque", "perigo"]

const FONTE := "res://fontes/Outfit.ttf"
const PASTA_ICONES := "res://icones"
const VIDRO := preload("res://shaders/vidro_interface.gdshader")

static var _fonte_base: FontFile
static var _fontes := {}  # peso -> FontVariation
static var _icones := {}  # "nome@tamanho" -> Texture2D
static var _material_vidro: ShaderMaterial


## O tema de toda a interface (vai no nó raiz dela).
static func criar() -> Theme:
	var t := Theme.new()
	t.default_font = fonte(400)
	t.default_font_size = TAMANHO
	t.set_stylebox("panel", "PanelContainer", caixa(GRAFITE, BORDA, RAIO_CARTAO, 18))
	t.set_color("font_color", "Label", TEXTO)
	t.set_font("font", "Button", fonte(500))
	for estado in ["normal", "hover", "pressed", "disabled", "focus"]:
		t.set_stylebox(estado, "Button", estilo_do_botao("normal", estado))
	var cores := cores_do_texto("normal")
	for chave in cores:
		t.set_color(chave, "Button", cores[chave])
	t.set_constant("h_separation", "Button", 8)
	var campo := caixa(Color(1, 1, 1, 0.06), BORDA_CARTAO, RAIO_PILULA, 10)
	campo.content_margin_left = 16
	campo.content_margin_right = 16
	t.set_stylebox("normal", "LineEdit", campo)
	var campo_foco := campo.duplicate() as StyleBoxFlat
	campo_foco.border_color = VIOLETA
	t.set_stylebox("focus", "LineEdit", campo_foco)
	t.set_color("font_color", "LineEdit", TEXTO)
	t.set_color("font_placeholder_color", "LineEdit", TEXTO_FRACO)
	t.set_color("caret_color", "LineEdit", LIMA)
	t.set_color("selection_color", "LineEdit", Color(VIOLETA, 0.45))
	t.set_stylebox("panel", "TooltipPanel", caixa(Color(0.1, 0.1, 0.13, 0.96), BORDA, 10, 8))
	t.set_color("font_color", "TooltipLabel", TEXTO)
	# Barra de rolagem fina, sem setas.
	var trilho := StyleBoxEmpty.new()
	var pegador := caixa(Color(1, 1, 1, 0.14), Color(0, 0, 0, 0), RAIO_PILULA, 0)
	pegador.content_margin_left = 3
	pegador.content_margin_right = 3
	for estado in ["grabber", "grabber_highlight", "grabber_pressed"]:
		t.set_stylebox(estado, "VScrollBar", pegador)
	t.set_stylebox("scroll", "VScrollBar", trilho)
	t.set_stylebox("scroll_focus", "VScrollBar", trilho)
	return t


## A Outfit no peso pedido (100 a 900; o padrão do arquivo é o mais fino).
static func fonte(peso: int) -> Font:
	if not _fontes.has(peso):
		if _fonte_base == null:
			_fonte_base = FontFile.new()
			_fonte_base.load_dynamic_font(FONTE)
		var v := FontVariation.new()
		v.base_font = _fonte_base
		# A chave é o código numérico do eixo; o nome em texto ("wght") é ignorado.
		v.variation_opentype = {TextServerManager.get_primary_interface().name_to_tag("wght"): peso}
		_fontes[peso] = v
	return _fontes[peso]


## Um ícone do Lucide (godot/icones/nome.svg), desenhado em branco com `tamanho` px.
## Sem o arquivo, uma textura vazia do mesmo tamanho (a interface não quebra).
static func icone(nome: String, tamanho := 20) -> Texture2D:
	var chave := "%s@%d" % [nome, tamanho]
	if not _icones.has(chave):
		var caminho := PASTA_ICONES.path_join(nome + ".svg")
		var imagem := Image.new()
		var svg := FileAccess.get_file_as_string(caminho).replace("currentColor", "#ffffff")
		if svg == "" or imagem.load_svg_from_string(svg, tamanho / 24.0) != OK:
			imagem = Image.create_empty(tamanho, tamanho, false, Image.FORMAT_RGBA8)
		_icones[chave] = ImageTexture.create_from_image(imagem)
	return _icones[chave]


## Põe o vidro fosco num painel: o espaço atrás aparece desfocado, puxado para o grafite.
static func vidro(painel: Control) -> void:
	if _material_vidro == null:
		_material_vidro = ShaderMaterial.new()
		_material_vidro.shader = VIDRO
		_material_vidro.set_shader_parameter("opacidade", OPACIDADE_VIDRO)
	painel.material = _material_vidro


static func caixa(cor: Color, borda: Color, raio: int, margem: int) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = cor
	s.border_color = borda
	s.set_border_width_all(1 if borda.a > 0.0 else 0)
	s.set_corner_radius_all(raio)
	s.set_content_margin_all(margem)
	s.anti_aliasing = true
	return s


## Um cartão de dentro do painel (um pouco mais claro que ele).
static func cartao(margem := 12) -> StyleBoxFlat:
	return caixa(CARTAO, BORDA_CARTAO, 14, margem)


## O fundo de um botão de `tipo` (TIPOS) num estado (normal, hover, pressed, disabled, focus).
static func estilo_do_botao(tipo: String, estado: String) -> StyleBox:
	if estado == "focus":
		return StyleBoxEmpty.new()
	var fundo := BOTAO
	var borda := Color(1, 1, 1, 0.06)
	match tipo:
		"escolhido":
			fundo = VIOLETA
			borda = Color(0, 0, 0, 0)
		"destaque":
			fundo = LIMA
			borda = Color(0, 0, 0, 0)
		"perigo":
			fundo = Color(VERMELHO, 0.08)
			borda = Color(VERMELHO, 0.75)
	match estado:
		"hover":
			fundo = fundo.lightened(0.12) if fundo.a > 0.5 else Color(1, 1, 1, fundo.a + 0.06)
			borda = Color(borda, minf(borda.a + 0.15, 1.0))
		"pressed":
			fundo = fundo.darkened(0.12) if fundo.a > 0.5 else Color(1, 1, 1, fundo.a + 0.1)
		"disabled":
			fundo = Color(1, 1, 1, 0.03)
			borda = Color(1, 1, 1, 0.04)
	var s := caixa(fundo, borda, RAIO_PILULA, 8)
	s.content_margin_left = 18
	s.content_margin_right = 18
	if tipo == "destaque" and estado != "disabled":
		s.shadow_color = Color(LIMA, 0.28 if estado == "hover" else 0.18)
		s.shadow_size = 14
	return s


## As cores do texto e do ícone de um botão de `tipo`.
static func cores_do_texto(tipo: String) -> Dictionary:
	var cor := TEXTO
	match tipo:
		"escolhido":
			cor = Color.WHITE
		"destaque":
			cor = TEXTO_ESCURO
		"perigo":
			cor = VERMELHO.lightened(0.2)
	var cores := {}
	for estado in ["", "_hover", "_pressed", "_hover_pressed", "_focus"]:
		cores["font%s_color" % estado] = cor
		cores["icon%s_color" % ("_normal" if estado == "" else estado)] = cor
	cores["font_disabled_color"] = Color(TEXTO_FRACO, 0.5)
	cores["icon_disabled_color"] = Color(TEXTO_FRACO, 0.5)
	return cores


## Pinta um botão como `tipo` (TIPOS) e guarda o tipo nele (`tipo_do_botao`).
static func pintar_botao(b: Button, tipo: String) -> void:
	for estado in ["normal", "hover", "pressed", "disabled"]:
		b.add_theme_stylebox_override(estado, estilo_do_botao(tipo, estado))
	var cores := cores_do_texto(tipo)
	for chave in cores:
		b.add_theme_color_override(chave, cores[chave])
	b.set_meta("tipo", tipo)


static func tipo_do_botao(b: Button) -> String:
	return b.get_meta("tipo", "normal")


## Um botão em pílula, com ícone opcional à esquerda.
static func botao(texto: String, tipo := "normal", nome_icone := "") -> Button:
	var b := Button.new()
	b.text = texto
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size.y = 40
	if nome_icone != "":
		b.icon = icone(nome_icone, 18)
	pintar_botao(b, tipo)
	animar_clique(b)
	return b


## O botão encolhe um pouco ao ser apertado e volta ao soltar.
static func animar_clique(b: Control) -> void:
	b.resized.connect(func(): b.pivot_offset = b.size / 2.0)
	var apertar := func(escala: float):
		if b.is_inside_tree():
			b.create_tween().tween_property(b, "scale", Vector2.ONE * escala, 0.08)
	if b is BaseButton:
		(b as BaseButton).button_down.connect(apertar.bind(0.95))
		(b as BaseButton).button_up.connect(apertar.bind(1.0))


static func rotulo(texto := "", tamanho := TAMANHO, cor := TEXTO, peso := 400) -> Label:
	var l := Label.new()
	l.text = texto
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if tamanho != TAMANHO:
		l.add_theme_font_size_override("font_size", tamanho)
	if cor != TEXTO:
		l.add_theme_color_override("font_color", cor)
	if peso != 400:
		l.add_theme_font_override("font", fonte(peso))
	return l


## Uma etiqueta em pílula (a abertura, o modo iniciante, o tipo da fala).
static func etiqueta(texto: String, cor: Color) -> Label:
	var l := rotulo(texto, 12, cor, 600)
	l.autowrap_mode = TextServer.AUTOWRAP_OFF
	var s := caixa(Color(cor, 0.14), Color(0, 0, 0, 0), RAIO_PILULA, 0)
	s.content_margin_left = 10
	s.content_margin_right = 10
	s.content_margin_top = 2
	s.content_margin_bottom = 2
	l.add_theme_stylebox_override("normal", s)
	l.size_flags_horizontal = Control.SIZE_SHRINK_BEGIN
	return l


## O JSON traz números como float; para o Python, 1.0 volta como 1.
static func valor_para_enviar(v: Variant) -> Variant:
	if v is float and v == floorf(v):
		return int(v)
	return v
