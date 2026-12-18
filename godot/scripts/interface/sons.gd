class_name Sons
extends Node
## Toca os sons que o estado pede (`sons`), os mesmos .wav do Ursina, em assets/sons/.
## Eles são gerados pelo Python (aplicacao/sons.py) e ficam fora do projeto Godot, então
## são lidos do disco na hora.

const NOMES := ["lance", "captura", "xeque", "roque", "fim", "aviso"]

var ligado := true
var _jogadores := {}  # nome -> AudioStreamPlayer


func _init(pasta := "") -> void:
	name = "Sons"
	if pasta == "":
		pasta = pasta_padrao()
	for nome in NOMES:
		var caminho := pasta.path_join(nome + ".wav")
		if not FileAccess.file_exists(caminho):
			continue
		var audio := AudioStreamWAV.load_from_file(caminho)
		if audio == null:
			continue
		var jogador := AudioStreamPlayer.new()
		jogador.name = nome
		jogador.stream = audio
		add_child(jogador)
		_jogadores[nome] = jogador


## assets/sons/ na raiz do repositório (o projeto Godot fica em godot/).
static func pasta_padrao() -> String:
	return ProjectSettings.globalize_path("res://").path_join("../assets/sons").simplify_path()


func carregados() -> Array:
	return _jogadores.keys()


func tocar(nomes: Array) -> void:
	if not ligado:
		return
	for nome in nomes:
		if _jogadores.has(nome):
			_jogadores[nome].play()


func alternar() -> bool:
	ligado = not ligado
	return ligado
