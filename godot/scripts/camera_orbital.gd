class_name CameraOrbital
extends Node3D
## Pivô no centro do tabuleiro, com a Camera3D como filha. Botão direito arrastando gira,
## a roda aproxima e afasta. Os valores pedidos são alvos; a câmera chega neles suavemente.

const SUAVIDADE := 10.0
const GRAUS_POR_PIXEL := 0.3
const ELEVACAO_MIN := 20.0
const ELEVACAO_MAX := 85.0
const DISTANCIA_MIN := 5.0
const DISTANCIA_MAX := 20.0
const PASSO_ZOOM := 1.1

## Alvos: 0° olha do lado das brancas, 180° do lado das pretas.
var azimute := 0.0
var elevacao := 55.0
var distancia := 14.0
## Quantos pixels o centro do tabuleiro anda para a esquerda, para não ficar embaixo do
## painel (metade da largura dele). Muda suave, como o resto.
var deslocamento_px := 0.0
## Quantos pixels o tabuleiro sobe na tela, para caber o seu relógio embaixo dele.
var subida_px := 0.0
## As luzes da cena giram junto com a câmera em volta do tabuleiro (só no giro, não na
## inclinação): o sol fica sempre do mesmo lado de quem olha, e o reflexo dele na pedra
## polida nunca vem direto para a câmera, nem do lado das pretas.
var luzes: Node3D

var _azimute := azimute
var _elevacao := elevacao
var _distancia := distancia
var _deslocamento_px := deslocamento_px
var _subida_px := subida_px

@onready var camera: Camera3D = $Camera3D


func _ready() -> void:
	_aplicar()


## Olha do lado da cor; `imediato` pula a suavização (a primeira vez que a partida aparece).
func olhar_de(cor: String, imediato := false) -> void:
	azimute = 0.0 if cor == "brancas" else 180.0
	if imediato:
		_azimute = azimute
		_elevacao = elevacao
		_distancia = distancia
		_aplicar()


func virar() -> void:
	azimute += 180.0


func _unhandled_input(evento: InputEvent) -> void:
	if evento is InputEventMouseMotion and evento.button_mask & MOUSE_BUTTON_MASK_RIGHT:
		azimute -= evento.relative.x * GRAUS_POR_PIXEL
		elevacao = clampf(elevacao + evento.relative.y * GRAUS_POR_PIXEL, ELEVACAO_MIN, ELEVACAO_MAX)
	elif evento is InputEventMouseButton and evento.pressed:
		if evento.button_index == MOUSE_BUTTON_WHEEL_UP:
			distancia = clampf(distancia / PASSO_ZOOM, DISTANCIA_MIN, DISTANCIA_MAX)
		elif evento.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			distancia = clampf(distancia * PASSO_ZOOM, DISTANCIA_MIN, DISTANCIA_MAX)


func _process(delta: float) -> void:
	var k := 1.0 - exp(-SUAVIDADE * delta)
	_azimute = lerpf(_azimute, azimute, k)
	_elevacao = lerpf(_elevacao, elevacao, k)
	_distancia = lerpf(_distancia, distancia, k)
	_deslocamento_px = lerpf(_deslocamento_px, deslocamento_px, k)
	_subida_px = lerpf(_subida_px, subida_px, k)
	_aplicar()


func _aplicar() -> void:
	rotation_degrees = Vector3(-_elevacao, _azimute, 0.0)
	if luzes != null:
		luzes.rotation_degrees = Vector3(0.0, _azimute, 0.0)
	camera.position = Vector3(0.0, 0.0, _distancia)
	var altura := camera.get_viewport().get_visible_rect().size.y if camera.is_inside_tree() else 800.0
	camera.h_offset = deslocamento_lateral(_deslocamento_px, _distancia, camera.fov, altura)
	# A câmera desce para o tabuleiro subir (mesma conta, na vertical).
	camera.v_offset = -deslocamento_lateral(_subida_px, _distancia, camera.fov, altura)


## O h_offset da câmera que leva o centro do tabuleiro `px` pixels para a esquerda: na
## distância `distancia`, um pixel cobre 2·d·tan(fov/2)/altura unidades do mundo.
static func deslocamento_lateral(px: float, distancia: float, fov_graus: float, altura: float) -> float:
	return px * 2.0 * distancia * tan(deg_to_rad(fov_graus) / 2.0) / maxf(altura, 1.0)
