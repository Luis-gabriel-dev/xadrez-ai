class_name GraficoProgresso
extends Control
## O gráfico do progresso da IA: uma coluna por partida, da altura dos erros graves da IA
## por 100 lances dela, da mais velha (à esquerda) à mais nova. Uma série só, então sem
## legenda: o título da tela diz o que é. O número fica escrito na última coluna e na
## mais alta; o resto aparece na dica, com o mouse em cima da coluna.

## A coluna nunca passa disso; a sobra da faixa fica de ar.
const LARGURA_MAXIMA := 24.0
## O vão entre colunas vizinhas.
const VAO := 2.0
const RAIO := 4.0
## Espaço para os números do eixo (esquerda), os números das partidas (embaixo) e o
## número escrito em cima da coluna mais alta (topo).
const MARGEM_ESQUERDA := 36.0
const MARGEM_BAIXO := 24.0
const MARGEM_TOPO := 22.0
const TAMANHO_TEXTO := 12
const COR := Tema.VIOLETA
const COR_GRADE := Color(1, 1, 1, 0.07)
const COR_BASE := Color(1, 1, 1, 0.16)

## As partidas do estado (`progresso.partidas`), da mais velha à mais nova.
var partidas: Array = []
## A coluna sob o mouse, ou -1.
var sob_mouse := -1


func _init() -> void:
	name = "Grafico"
	mouse_filter = Control.MOUSE_FILTER_PASS
	mouse_exited.connect(func(): _apontar(-1))


func mostrar(partidas_: Array) -> void:
	partidas = partidas_
	sob_mouse = -1
	queue_redraw()


## O passo do eixo: 1, 2, 2,5 ou 5 vezes uma potência de 10, o primeiro que cobre `bruto`.
static func passo_limpo(bruto: float) -> float:
	if bruto <= 0.0:
		return 1.0
	var potencia := pow(10.0, floorf(log(bruto) / log(10.0)))
	for m in [1.0, 2.0, 2.5, 5.0, 10.0]:
		if m * potencia >= bruto - 0.000001:
			return m * potencia
	return 10.0 * potencia


## As marcas do eixo, de 0 até um número redondo que cobre `maior`, em uns 3 passos.
static func marcas(maior: float) -> Array[float]:
	var passo := passo_limpo(maior / 3.0)
	var topo := maxf(ceilf(maior / passo - 0.000001), 1.0) * passo
	var saida: Array[float] = []
	var v := 0.0
	while v <= topo + passo / 1000.0:
		saida.append(v)
		v += passo
	return saida


## Um número com vírgula: 2,5; inteiros sem casa ("10").
static func numero(v: float) -> String:
	if is_equal_approx(v, roundf(v)):
		return str(int(roundf(v)))
	return ("%.1f" % v).replace(".", ",")


## "2026-12-10" vira "10/12".
static func data_curta(data: String) -> String:
	var partes := data.split("-")
	return "%s/%s" % [partes[2], partes[1]] if partes.size() == 3 else data


## As linhas da dica de uma partida: o número primeiro, depois o resto.
static func linhas_da_dica(p: Dictionary) -> PackedStringArray:
	var graves := int(p.get("erros_graves", 0))
	var lances := int(p.get("lances_ia", 0))
	var modo := (
		"IA que aprende, nível %d" % int(p.get("nivel", 0))
		if p.get("aprende")
		else "Nível fixo %d" % int(p.get("nivel", 0))
	)
	var linhas := PackedStringArray([
		"%s por 100 lances" % numero(float(p.get("por_100", 0.0))),
		"%d %s em %d %s da IA" % [
			graves, "erro grave" if graves == 1 else "erros graves",
			lances, "lance" if lances == 1 else "lances",
		],
		"Partida %d · %s · %s" % [int(p.get("id", 0)), data_curta(str(p.get("data", ""))), modo],
	])
	if int(p.get("repetidos", 0)) > 0:
		linhas.append("%d repetido(s) da memória" % int(p["repetidos"]))
	return linhas


## A área das colunas, sem as margens dos textos.
func area() -> Rect2:
	return Rect2(
		MARGEM_ESQUERDA, MARGEM_TOPO,
		maxf(size.x - MARGEM_ESQUERDA, 1.0), maxf(size.y - MARGEM_TOPO - MARGEM_BAIXO, 1.0)
	)


## A faixa de cada partida (onde o mouse acerta a coluna) e a coluna desenhada dentro dela.
static func faixa(i: int, total: int, a: Rect2) -> Rect2:
	var largura := a.size.x / maxf(total, 1)
	return Rect2(a.position.x + largura * i, a.position.y, largura, a.size.y)


static func largura_da_coluna(total: int, a: Rect2) -> float:
	return clampf(a.size.x / maxf(total, 1) - VAO, 2.0, LARGURA_MAXIMA)


## A altura da coluna em pixels; um erro grave nunca some (pelo menos 2 px).
static func altura(valor: float, topo: float, altura_da_area: float) -> float:
	if valor <= 0.0 or topo <= 0.0:
		return 0.0
	return maxf(altura_da_area * valor / topo, 2.0)


## A partida sob um ponto, ou -1. A faixa inteira vale, não só a coluna pintada.
func indice_em(ponto: Vector2) -> int:
	var a := area()
	if partidas.is_empty() or ponto.x < a.position.x or ponto.x >= a.end.x:
		return -1
	if ponto.y < 0.0 or ponto.y > size.y:
		return -1
	return clampi(int((ponto.x - a.position.x) / (a.size.x / partidas.size())), 0, partidas.size() - 1)


func _gui_input(evento: InputEvent) -> void:
	if evento is InputEventMouseMotion:
		_apontar(indice_em(evento.position))


func _apontar(i: int) -> void:
	if i != sob_mouse:
		sob_mouse = i
		queue_redraw()


## As colunas com o número escrito em cima: a última e a mais alta.
func rotuladas() -> Array[int]:
	var saida: Array[int] = []
	if partidas.is_empty():
		return saida
	var maior := 0
	for i in partidas.size():
		if float(partidas[i].get("por_100", 0.0)) > float(partidas[maior].get("por_100", 0.0)):
			maior = i
	saida.append(partidas.size() - 1)
	if maior != partidas.size() - 1 and float(partidas[maior].get("por_100", 0.0)) > 0.0:
		saida.append(maior)
	return saida


func _draw() -> void:
	if partidas.is_empty():
		return
	var fonte := get_theme_font("font", "Label")
	var forte := Tema.fonte(600)
	var a := area()
	var maior := 0.0
	for p in partidas:
		maior = maxf(maior, float(p.get("por_100", 0.0)))
	var linhas_do_eixo := marcas(maior)
	var topo: float = linhas_do_eixo[-1]

	# Grade e números do eixo, bem apagados.
	for v in linhas_do_eixo:
		var y := a.end.y - a.size.y * v / topo
		draw_line(Vector2(a.position.x, y), Vector2(a.end.x, y), COR_BASE if v == 0.0 else COR_GRADE, 1.0)
		var texto := numero(v)
		var largura := fonte.get_string_size(texto, HORIZONTAL_ALIGNMENT_LEFT, -1, TAMANHO_TEXTO).x
		draw_string(
			fonte, Vector2(a.position.x - 8.0 - largura, y + TAMANHO_TEXTO * 0.35), texto,
			HORIZONTAL_ALIGNMENT_LEFT, -1, TAMANHO_TEXTO, Tema.TEXTO_FRACO
		)

	# As colunas: cantos de cima arredondados, a base reta na linha do zero.
	var largura_coluna := largura_da_coluna(partidas.size(), a)
	var estilo := StyleBoxFlat.new()
	estilo.corner_radius_top_left = int(RAIO)
	estilo.corner_radius_top_right = int(RAIO)
	estilo.anti_aliasing = true
	for i in partidas.size():
		var f := faixa(i, partidas.size(), a)
		var h := altura(float(partidas[i].get("por_100", 0.0)), topo, a.size.y)
		if sob_mouse == i:
			draw_rect(f, Color(1, 1, 1, 0.04))
		if h <= 0.0:
			continue
		estilo.bg_color = COR.lightened(0.25) if sob_mouse == i else COR
		var x := f.position.x + (f.size.x - largura_coluna) / 2.0
		draw_style_box(estilo, Rect2(x, a.end.y - h, largura_coluna, h))

	# O número da última coluna e da mais alta.
	for i in rotuladas():
		var f := faixa(i, partidas.size(), a)
		var valor := float(partidas[i].get("por_100", 0.0))
		var texto := numero(valor)
		var largura := forte.get_string_size(texto, HORIZONTAL_ALIGNMENT_LEFT, -1, TAMANHO_TEXTO).x
		var y := a.end.y - altura(valor, topo, a.size.y) - 6.0
		var x := clampf(f.get_center().x - largura / 2.0, 0.0, size.x - largura)
		draw_string(forte, Vector2(x, y), texto, HORIZONTAL_ALIGNMENT_LEFT, -1, TAMANHO_TEXTO, Tema.TEXTO)

	# Embaixo, o número da primeira e da última partida (e da do meio, se couber).
	var marcadas := [0, partidas.size() - 1]
	if partidas.size() >= 9:
		marcadas.insert(1, partidas.size() / 2)
	for i in marcadas:
		var texto := "nº %d" % int(partidas[i].get("id", 0))
		var largura := fonte.get_string_size(texto, HORIZONTAL_ALIGNMENT_LEFT, -1, TAMANHO_TEXTO).x
		var x := clampf(faixa(i, partidas.size(), a).get_center().x - largura / 2.0, a.position.x, size.x - largura)
		draw_string(
			fonte, Vector2(x, a.end.y + 17.0), texto, HORIZONTAL_ALIGNMENT_LEFT, -1, TAMANHO_TEXTO,
			Tema.TEXTO_FRACO
		)

	if sob_mouse >= 0 and sob_mouse < partidas.size():
		_desenhar_dica(sob_mouse, topo, a, fonte, forte)


## A dica da coluna sob o mouse: o número forte em cima, o resto em texto fraco.
func _desenhar_dica(i: int, topo: float, a: Rect2, fonte: Font, forte: Font) -> void:
	var linhas := linhas_da_dica(partidas[i])
	var largura := 0.0
	for j in linhas.size():
		var f := forte if j == 0 else fonte
		var t := 14 if j == 0 else TAMANHO_TEXTO
		largura = maxf(largura, f.get_string_size(linhas[j], HORIZONTAL_ALIGNMENT_LEFT, -1, t).x)
	var margem := 10.0
	# A primeira linha (14 px) pula 22 px; as outras, 18; mais a descida da última letra.
	var caixa := Vector2(largura + 2.0 * margem, 2.0 * margem + 13.0 + 22.0 + 18.0 * (linhas.size() - 2) + 5.0)
	var f := faixa(i, partidas.size(), a)
	var h := altura(float(partidas[i].get("por_100", 0.0)), topo, a.size.y)
	var pos := Vector2(f.get_center().x + 14.0, a.end.y - h - caixa.y / 2.0)
	if pos.x + caixa.x > size.x:
		pos.x = f.get_center().x - 14.0 - caixa.x
	pos.y = clampf(pos.y, 0.0, maxf(size.y - caixa.y, 0.0))
	var fundo := Tema.caixa(Color(0.11, 0.11, 0.15, 0.97), Tema.BORDA, 10, 0)
	draw_style_box(fundo, Rect2(pos, caixa))
	var y := pos.y + margem + 13.0
	for j in linhas.size():
		var primeira := j == 0
		draw_string(
			forte if primeira else fonte, Vector2(pos.x + margem, y), linhas[j],
			HORIZONTAL_ALIGNMENT_LEFT, -1, 14 if primeira else TAMANHO_TEXTO,
			Tema.TEXTO if primeira else Tema.TEXTO_FRACO
		)
		y += 22.0 if primeira else 18.0
