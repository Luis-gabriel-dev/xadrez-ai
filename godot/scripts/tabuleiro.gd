class_name Tabuleiro
extends Node3D
## As 64 casas, a moldura, as letras e os destaques. Desenha o que o estado manda:
## a casa escolhida, os destinos (com o tipo), o último lance e o rei em xeque.

## Pedra polida preta e branca, com veios (shaders/pedra_polida.gdshader; docs/VISUAL.md).
const PEDRA := preload("res://shaders/pedra_polida.gdshader")
const CLARA := {"cor": Color(0.56, 0.56, 0.62), "cor_veio": Color(0.34, 0.31, 0.46), "forca_veio": 0.45}
const ESCURA := {"cor": Color(0.015, 0.012, 0.022), "cor_veio": Color(0.24, 0.19, 0.32), "forca_veio": 0.5}
const MOLDURA := Color(0.02, 0.015, 0.035)
const LETRAS := Color(0.78, 0.74, 1.0)
const FILETE := Color(0.55, 0.42, 1.0)

## As cores da interface (Tema): violeta no último lance, lima no que pede ação (a peça
## escolhida e para onde ela vai), vermelho no xeque e na captura.
const COR_DESTAQUE := {
	"ultimo": Color(Tema.VIOLETA, 0.42),
	"selecionada": Color(Tema.LIMA, 0.55),
	"xeque": Color(Tema.VERMELHO, 0.70),
}
const COR_DESTINO := {
	"normal": Color(Tema.LIMA, 0.90),
	"captura": Color(Tema.VERMELHO, 0.90),
	"roque": Color(0.66, 0.62, 0.97, 0.90),  # o violeta mais claro
	"promocao": Color(1.0, 0.78, 0.35, 0.90),
}

var _destaques := {}  # casa -> MeshInstance3D (um plano sobre a casa)
var _marcas := {}  # casa -> MeshInstance3D (disco ou anel do destino)
var _disco: CylinderMesh
var _xeque := ""  # a casa do rei em xeque, que pisca
var _anel: TorusMesh


func _init() -> void:
	# No _init, e não no _ready: as casas existem mesmo antes de o nó entrar na árvore.
	_construir()


## Mostra os destaques da partida (um dicionário `partida` do estado; vazio limpa tudo).
func mostrar(partida: Dictionary) -> void:
	for casa in _destaques:
		_destaques[casa].visible = false
		_marcas[casa].visible = false
	var ultimo = partida.get("ultimo_lance")
	if ultimo:
		_destacar(ultimo["uci"].substr(0, 2), "ultimo")
		_destacar(ultimo["uci"].substr(2, 2), "ultimo")
	if partida.get("selecionada"):
		_destacar(partida["selecionada"], "selecionada")
	_xeque = ""
	if partida.get("xeque"):
		_xeque = partida["xeque"]
		_destacar(_xeque, "xeque")
	var destinos = partida.get("destinos")
	if destinos:
		for casa in destinos:
			_marcar(casa, destinos[casa])


## A opacidade do destaque do xeque no instante `segundos`: pulsa umas duas vezes por segundo.
static func alfa_do_xeque(segundos: float) -> float:
	return COR_DESTAQUE["xeque"].a * (0.45 + 0.55 * (0.5 + 0.5 * sin(segundos * TAU * 1.8)))


func _process(_delta: float) -> void:
	if _xeque != "":
		var cor: Color = COR_DESTAQUE["xeque"]
		cor.a = alfa_do_xeque(Time.get_ticks_msec() / 1000.0)
		(_destaques[_xeque].material_override as StandardMaterial3D).albedo_color = cor


func destaque_visivel(casa: String) -> bool:
	return _destaques[casa].visible


func marca_visivel(casa: String) -> bool:
	return _marcas[casa].visible


func _destacar(casa: String, tipo: String) -> void:
	var plano: MeshInstance3D = _destaques[casa]
	(plano.material_override as StandardMaterial3D).albedo_color = COR_DESTAQUE[tipo]
	plano.visible = true


func _marcar(casa: String, tipo: String) -> void:
	var marca: MeshInstance3D = _marcas[casa]
	var malha: Mesh = _disco
	if tipo == "captura":
		malha = _anel
	marca.mesh = malha
	(marca.material_override as StandardMaterial3D).albedo_color = COR_DESTINO.get(
		tipo, COR_DESTINO["normal"]
	)
	marca.visible = true


func _construir() -> void:
	var clara := _pedra(CLARA)
	var escura := _pedra(ESCURA)
	var bloco := BoxMesh.new()
	bloco.size = Vector3(1.0, 0.1, 1.0)
	var plano := PlaneMesh.new()
	plano.size = Vector2(1.0, 1.0)
	_disco = CylinderMesh.new()
	_disco.top_radius = 0.14
	_disco.bottom_radius = 0.14
	_disco.height = 0.02
	_anel = TorusMesh.new()
	_anel.inner_radius = 0.36
	_anel.outer_radius = 0.44

	for coluna in 8:
		for linha in 8:
			var casa := Xadrez.COLUNAS[coluna] + str(linha + 1)
			var pos := Xadrez.casa_para_pos(casa)
			var quadrado := MeshInstance3D.new()
			quadrado.name = "Casa_" + casa
			quadrado.mesh = bloco
			# a1 é escura.
			quadrado.material_override = escura if (coluna + linha) % 2 == 0 else clara
			quadrado.position = pos + Vector3(0.0, -0.05, 0.0)
			add_child(quadrado)

			var destaque := MeshInstance3D.new()
			destaque.mesh = plano
			destaque.material_override = _material_transparente()
			destaque.position = pos + Vector3(0.0, 0.003, 0.0)
			destaque.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			destaque.visible = false
			add_child(destaque)
			_destaques[casa] = destaque

			var marca := MeshInstance3D.new()
			marca.material_override = _material_transparente()
			marca.position = pos + Vector3(0.0, 0.012, 0.0)
			marca.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			marca.visible = false
			add_child(marca)
			_marcas[casa] = marca

	var moldura := MeshInstance3D.new()
	moldura.name = "Moldura"
	var caixa := BoxMesh.new()
	caixa.size = Vector3(9.0, 0.16, 9.0)
	moldura.mesh = caixa
	var verniz := StandardMaterial3D.new()
	verniz.albedo_color = MOLDURA
	verniz.metallic = 0.4
	verniz.roughness = 0.12
	moldura.material_override = verniz
	moldura.position = Vector3(0.0, -0.09, 0.0)
	add_child(moldura)
	_filetes()

	for i in 8:
		var coluna := Xadrez.COLUNAS[i]
		_letra(coluna, Vector3(i - 3.5, 0.0, 4.25), 0.0)
		_letra(coluna, Vector3(i - 3.5, 0.0, -4.25), 180.0)
		_letra(str(i + 1), Vector3(-4.25, 0.0, 3.5 - i), 0.0)
		_letra(str(i + 1), Vector3(4.25, 0.0, 3.5 - i), 180.0)


## Dois filetes de luz na moldura: um na borda de fora e outro em volta das casas.
func _filetes() -> void:
	var luz := StandardMaterial3D.new()
	luz.albedo_color = Color(0.0, 0.0, 0.0)
	luz.emission_enabled = true
	luz.emission = FILETE
	luz.emission_energy_multiplier = 2.5
	for meio in [4.47, 4.03]:
		var lado: float = meio * 2.0 + 0.03
		for i in 4:
			var barra := MeshInstance3D.new()
			var caixa := BoxMesh.new()
			caixa.size = Vector3(lado, 0.012, 0.03)
			barra.mesh = caixa
			barra.material_override = luz
			barra.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
			barra.rotation_degrees.y = 90.0 * i
			barra.position = Vector3(0.0, -0.004, meio).rotated(Vector3.UP, deg_to_rad(90.0 * i))
			add_child(barra)


func _letra(texto: String, pos: Vector3, giro: float) -> void:
	var rotulo := Label3D.new()
	rotulo.text = texto
	rotulo.font_size = 48
	rotulo.pixel_size = 0.006
	rotulo.modulate = LETRAS
	rotulo.outline_size = 0
	rotulo.shaded = false
	rotulo.double_sided = false
	rotulo.position = pos + Vector3(0.0, 0.002, 0.0)
	# Deitada sobre a moldura, para ser lida do lado de quem está naquela ponta.
	rotulo.rotation_degrees = Vector3(-90.0, giro, 0.0)
	add_child(rotulo)


func _pedra(parametros: Dictionary) -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = PEDRA
	for nome in parametros:
		m.set_shader_parameter(nome, parametros[nome])
	return m


func _material_transparente() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	return m
