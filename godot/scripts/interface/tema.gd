class_name Tema
## Cores e estilos da interface, no clima do espaço (docs/VISUAL.md): painéis escuros
## e translúcidos, com borda roxa fina, como os filetes da moldura do tabuleiro.

const FUNDO := Color(0.035, 0.03, 0.07, 0.84)
const BORDA := Color(0.55, 0.42, 1.0, 0.5)
const TEXTO := Color(0.92, 0.9, 1.0)
const TEXTO_FRACO := Color(0.68, 0.65, 0.82)
const BOTAO := Color(0.15, 0.12, 0.27, 0.95)
const ESCOLHIDO := Color(0.55, 0.3, 0.85, 0.95)
const VERDE := Color(0.15, 0.42, 0.3, 0.95)
const VERMELHO := Color(0.5, 0.16, 0.22, 0.95)
const ERRO := Color(1.0, 0.5, 0.45)
const COR_MENSAGEM := {
	"ia": Color(0.6, 0.8, 1.0),
	"tutor": Color(0.95, 0.95, 0.92),
	"aviso": Color(1.0, 0.65, 0.3),
	"tatica": Color(1.0, 0.88, 0.4),
	"info": Color(0.75, 0.75, 0.82),
	"abertura": Color(0.75, 0.75, 0.82),
	"erro": Color(1.0, 0.45, 0.4),
}
const TAMANHO := 16


## O tema de toda a interface (vai no nó raiz dela).
static func criar() -> Theme:
	var t := Theme.new()
	t.default_font_size = TAMANHO
	t.set_stylebox("panel", "PanelContainer", caixa(FUNDO, BORDA, 10, 14))
	t.set_color("font_color", "Label", TEXTO)
	for estado in ["normal", "hover", "pressed", "disabled", "focus"]:
		t.set_stylebox(estado, "Button", estilo_do_botao(BOTAO, estado))
	t.set_color("font_color", "Button", TEXTO)
	t.set_color("font_hover_color", "Button", Color.WHITE)
	t.set_color("font_pressed_color", "Button", Color.WHITE)
	t.set_color("font_disabled_color", "Button", Color(TEXTO_FRACO, 0.5))
	t.set_stylebox("normal", "LineEdit", caixa(Color(0.02, 0.02, 0.05, 0.9), BORDA, 6, 8))
	t.set_stylebox("focus", "LineEdit", caixa(Color(0, 0, 0, 0), Color(BORDA, 1.0), 6, 8))
	t.set_color("font_color", "LineEdit", TEXTO)
	return t


static func caixa(cor: Color, borda: Color, raio: int, margem: int) -> StyleBoxFlat:
	var s := StyleBoxFlat.new()
	s.bg_color = cor
	s.border_color = borda
	s.set_border_width_all(1 if borda.a > 0.0 else 0)
	s.set_corner_radius_all(raio)
	s.set_content_margin_all(margem)
	return s


## O fundo de um botão de cor `cor` num estado (normal, hover, pressed, disabled, focus).
static func estilo_do_botao(cor: Color, estado: String) -> StyleBox:
	if estado == "focus":
		return StyleBoxEmpty.new()
	var c := cor
	match estado:
		"hover":
			c = cor.lightened(0.18)
		"pressed":
			c = cor.lightened(0.3)
		"disabled":
			c = Color(cor.darkened(0.4), 0.5)
	var s := caixa(c, Color(BORDA, 0.35 if estado == "disabled" else 0.6), 6, 6)
	s.content_margin_left = 12
	s.content_margin_right = 12
	return s


static func pintar_botao(b: Button, cor: Color) -> void:
	for estado in ["normal", "hover", "pressed", "disabled"]:
		b.add_theme_stylebox_override(estado, estilo_do_botao(cor, estado))


static func botao(texto: String, cor := BOTAO) -> Button:
	var b := Button.new()
	b.text = texto
	b.focus_mode = Control.FOCUS_NONE
	if cor != BOTAO:
		pintar_botao(b, cor)
	return b


static func rotulo(texto := "", tamanho := TAMANHO, cor := TEXTO) -> Label:
	var l := Label.new()
	l.text = texto
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if tamanho != TAMANHO:
		l.add_theme_font_size_override("font_size", tamanho)
	if cor != TEXTO:
		l.add_theme_color_override("font_color", cor)
	return l


## O JSON traz números como float; para o Python, 1.0 volta como 1.
static func valor_para_enviar(v: Variant) -> Variant:
	if v is float and v == floorf(v):
		return int(v)
	return v
