class_name Sons
extends Node
## Toca os sons que o estado pede (`sons`), os .wav de assets/sons/.
## Eles são gerados pelo Python (aplicacao/sons.py) e ficam fora do projeto Godot, então
## são lidos do disco na hora.

const NOMES := ["lance", "captura", "xeque", "roque", "fim", "aviso"]

var ligado := true
## De 0 a 1 (`[sons] volume` do config.toml, que o xadrez-godot passa como --volume=V).
var volume := 1.0:
	set(v):
		volume = clampf(v, 0.0, 1.0)
		for jogador in _jogadores.values():
			jogador.volume_db = linear_to_db(volume)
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
		jogador.volume_db = linear_to_db(volume)
		add_child(jogador)
		_jogadores[nome] = jogador


## assets/sons/ na raiz do repositório (o projeto Godot fica em godot/).
static func pasta_padrao() -> String:
	return ProjectSettings.globalize_path("res://").path_join("../assets/sons").simplify_path()


## O som pedido na linha de comando: `--volume=V`, `--sem-som` e `--sons=PASTA` (a tela
## exportada não tem o projeto ao lado; "" é a pasta padrão).
static func opcoes_dos_argumentos(argumentos: PackedStringArray) -> Dictionary:
	var opcoes := {"ligado": true, "volume": 1.0, "pasta": ""}
	for a in argumentos:
		if a.begins_with("--sons="):
			opcoes["pasta"] = a.substr(len("--sons="))
		elif a == "--sem-som":
			opcoes["ligado"] = false
		elif a.begins_with("--volume=") and a.substr(len("--volume=")).is_valid_float():
			opcoes["volume"] = clampf(float(a.substr(len("--volume="))), 0.0, 1.0)
	return opcoes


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
