class_name Tabuleiro
extends Node3D
## As 64 casas, a moldura, as letras e os destaques. Desenha o que o estado manda:
## a casa escolhida, os destinos (com o tipo), o último lance e o rei em xeque.

const CLARA := Color(0.87, 0.80, 0.66)
const ESCURA := Color(0.46, 0.31, 0.20)
const MOLDURA := Color(0.24, 0.15, 0.09)
const LETRAS := Color(0.93, 0.88, 0.78)

const COR_DESTAQUE := {
	"ultimo": Color(0.55, 0.75, 0.95, 0.40),
	"selecionada": Color(0.98, 0.85, 0.20, 0.60),
	"xeque": Color(0.95, 0.15, 0.10, 0.65),
}
const COR_DESTINO := {
	"normal": Color(0.20, 0.80, 0.30, 0.80),
	"captura": Color(0.95, 0.30, 0.20, 0.85),
	"roque": Color(0.30, 0.60, 1.00, 0.85),
	"promocao": Color(0.80, 0.40, 1.00, 0.85),
}

var _destaques := {}  # casa -> MeshInstance3D (um plano sobre a casa)
var _marcas := {}  # casa -> MeshInstance3D (disco ou anel do destino)
var _disco: CylinderMesh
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
	if partida.get("xeque"):
		_destacar(partida["xeque"], "xeque")
	var destinos = partida.get("destinos")
	if destinos:
		for casa in destinos:
			_marcar(casa, destinos[casa])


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
	marca.mesh = _anel if tipo == "captura" else _disco
	(marca.material_override as StandardMaterial3D).albedo_color = COR_DESTINO.get(
		tipo, COR_DESTINO["normal"]
	)
	marca.visible = true


func _construir() -> void:
	var clara := _material(CLARA)
	var escura := _material(ESCURA)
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
	moldura.material_override = _material(MOLDURA)
	moldura.position = Vector3(0.0, -0.09, 0.0)
	add_child(moldura)

	for i in 8:
		var coluna := Xadrez.COLUNAS[i]
		_letra(coluna, Vector3(i - 3.5, 0.0, 4.25), 0.0)
		_letra(coluna, Vector3(i - 3.5, 0.0, -4.25), 180.0)
		_letra(str(i + 1), Vector3(-4.25, 0.0, 3.5 - i), 0.0)
		_letra(str(i + 1), Vector3(4.25, 0.0, 3.5 - i), 180.0)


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


func _material(cor: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = cor
	m.roughness = 0.6
	return m


func _material_transparente() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	return m
