class_name Conexao
extends Node
## O cliente WebSocket do servidor Python (docs/PROTOCOLO.md). Só repassa as mensagens:
## o estado chega inteiro e os comandos saem como {"comando": ..., campos}.

signal conectou
signal estado_recebido(estado: Dictionary)
signal erro_recebido(mensagem: String)
signal caiu

## O servidor pode demorar um pouco para abrir a porta; até lá, tenta de novo.
const TEMPO_PARA_CONECTAR_S := 10.0
const INTERVALO_TENTATIVAS_S := 0.25
## O estado com o resumo e as mensagens pode passar dos 64 KiB padrão do WebSocketPeer.
const TAMANHO_BUFFER := 4 * 1024 * 1024

var _ws: WebSocketPeer
var _url := ""
var _ligado := false
var _desde_s := 0.0
var _proxima_tentativa_s := 0.0


func conectar(porta: int) -> void:
	_url = "ws://127.0.0.1:%d" % porta
	_desde_s = _agora_s()
	_abrir()


func ligado() -> bool:
	return _ligado


func enviar(comando: String, campos: Dictionary = {}) -> void:
	if not _ligado:
		return
	var mensagem := {"comando": comando}
	mensagem.merge(campos)
	_ws.send_text(JSON.stringify(mensagem))


func fechar() -> void:
	if _ws:
		_ws.close()


func _abrir() -> void:
	_ws = WebSocketPeer.new()
	_ws.inbound_buffer_size = TAMANHO_BUFFER
	_ws.connect_to_url(_url)


func _process(_delta: float) -> void:
	if _url == "" or _ws == null:
		return
	_ws.poll()
	match _ws.get_ready_state():
		WebSocketPeer.STATE_OPEN:
			if not _ligado:
				_ligado = true
				conectou.emit()
			while _ws.get_available_packet_count() > 0:
				_receber(_ws.get_packet().get_string_from_utf8())
		WebSocketPeer.STATE_CLOSED:
			if _ligado:
				_desligar()
			elif _agora_s() - _desde_s > TEMPO_PARA_CONECTAR_S:
				_desligar()
			elif _agora_s() >= _proxima_tentativa_s:
				_proxima_tentativa_s = _agora_s() + INTERVALO_TENTATIVAS_S
				_abrir()


func _desligar() -> void:
	_ligado = false
	_url = ""
	caiu.emit()


func _receber(texto: String) -> void:
	var mensagem = JSON.parse_string(texto)
	if typeof(mensagem) != TYPE_DICTIONARY:
		push_warning("mensagem inválida do servidor: " + texto.left(200))
		return
	match mensagem.get("tipo"):
		"estado":
			estado_recebido.emit(mensagem)
		"erro":
			erro_recebido.emit(str(mensagem.get("mensagem", "")))


func _agora_s() -> float:
	return Time.get_ticks_msec() / 1000.0
