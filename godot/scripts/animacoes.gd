class_name Animacoes
extends Node
## Anima os lances que chegam do servidor (`ultimo_lance` do estado), um de cada vez.
##
## Cada lance chega num estado separado (o do jogador e, logo depois, o da IA), então eles
## entram numa fila. O lance só é animado se ele leva o que está desenhado à FEN nova;
## senão (desfazer, reconexão, estado pulado), as peças vão direto para a FEN. No fim de
## cada lance a FEN é aplicada de novo, então ela sempre ganha. Nenhuma regra de xadrez
## aqui: os movimentos (roque e en passant inclusos) vêm prontos do Python.

## A fila esvaziou e as peças estão paradas.
signal terminou
## Um lance pousou (ou foi direto para a FEN): hora dos sons que vieram com ele.
signal pousou(sons: Array)

const DURACAO := 0.3
const DURACAO_CAVALO := 0.4
const ALTURA_ARCO := 0.2
const ALTURA_CAVALO := 0.9
const DURACAO_CAPTURA := 0.35
const PROFUNDIDADE_CAPTURA := 1.4
const DURACAO_PROMOCAO := 0.35

var pecas: Pecas

var _fila: Array[Dictionary] = []
var _tocando := false
var _tween: Tween
var _saindo: Array[Node3D] = []


## Põe um estado novo do tabuleiro na fila. `lance` é o `ultimo_lance` do estado (ou null);
## `sons` tocam quando ele pousar.
func receber(fen: String, lance: Variant, sons: Array = []) -> void:
	_fila.append({"fen": fen, "lance": lance, "sons": sons})
	if not _tocando:
		_proximo()


## Para tudo e desenha a FEN na hora (tela inicial, primeira conexão).
func sincronizar_ja(fen: String) -> void:
	_fila.clear()
	if _tween:
		_tween.kill()
		_tween = null
	_limpar_saindo()
	pecas.sincronizar(fen)
	if _tocando:
		_tocando = false
		terminou.emit()


## Se ainda há peça andando ou lance na fila.
func ocupada() -> bool:
	return _tocando


## O ponto do arco de `a` até `b` em `t` (0 a 1): sobe e desce numa parábola de altura `altura`.
static func ponto_do_arco(a: Vector3, b: Vector3, altura: float, t: float) -> Vector3:
	return a.lerp(b, t) + Vector3(0.0, altura * 4.0 * t * (1.0 - t), 0.0)


## A altura do arco de uma peça (letra do FEN): o cavalo pula, as outras deslizam num arco baixo.
static func altura_do_arco(letra: String) -> float:
	return ALTURA_CAVALO if letra.to_lower() == "n" else ALTURA_ARCO


## Se o lance leva as peças desenhadas (`letras`, {casa: letra}) exatamente à `fen`.
## Na promoção, a peça do destino troca de letra.
static func lance_bate(letras: Dictionary, lance: Variant, fen: String) -> bool:
	if not lance is Dictionary or lance.get("movimentos", []).is_empty():
		return false
	var simulado := letras.duplicate()
	var capturada = lance.get("capturada")
	if capturada:
		if not simulado.has(capturada):
			return false
		simulado.erase(capturada)
	var chegando := {}
	for movimento in lance["movimentos"]:
		var de: String = movimento[0]
		if not simulado.has(de):
			return false
		chegando[movimento[1]] = simulado[de]
		simulado.erase(de)
	for casa in chegando:
		if simulado.has(casa):
			return false  # pousaria em cima de uma peça que não foi capturada
		simulado[casa] = chegando[casa]
	var esperado := Xadrez.pecas_da_fen(fen)
	if lance.get("promocao"):
		var destino: String = lance["movimentos"][0][1]
		if simulado.has(destino) and esperado.has(destino):
			simulado[destino] = esperado[destino]
	if simulado.size() != esperado.size():
		return false
	for casa in esperado:
		if simulado.get(casa) != esperado[casa]:
			return false
	return true


func _proximo() -> void:
	while not _fila.is_empty():
		var item: Dictionary = _fila.pop_front()
		if lance_bate(pecas.letras(), item["lance"], item["fen"]):
			_tocando = true
			_animar(item)
			return
		pecas.sincronizar(item["fen"])
		pousou.emit(item["sons"])
	if _tocando:
		_tocando = false
		terminou.emit()


func _animar(item: Dictionary) -> void:
	var lance: Dictionary = item["lance"]
	_tween = create_tween().set_parallel(true)
	var capturada = lance.get("capturada")
	if capturada:
		var vitima := pecas.retirar(capturada)
		_saindo.append(vitima)
		# Afunda no tabuleiro quando a outra já vem chegando.
		_tween.tween_property(vitima, "position:y", -PROFUNDIDADE_CAPTURA, DURACAO_CAPTURA) \
			.set_delay(DURACAO * 0.5).set_trans(Tween.TRANS_QUAD).set_ease(Tween.EASE_IN)
		_tween.tween_property(vitima, "scale", Vector3.ONE * 0.6, DURACAO_CAPTURA) \
			.set_delay(DURACAO * 0.5)
	for movimento in lance["movimentos"]:
		var letra: String = pecas.letras()[movimento[0]]
		var no := pecas.mover(movimento[0], movimento[1])
		var a := Xadrez.casa_para_pos(movimento[0])
		var b := Xadrez.casa_para_pos(movimento[1])
		var altura := altura_do_arco(letra)
		var duracao := DURACAO_CAVALO if letra.to_lower() == "n" else DURACAO
		_tween.tween_method(
			func(t: float): no.position = ponto_do_arco(a, b, altura, t), 0.0, 1.0, duracao
		).set_trans(Tween.TRANS_SINE).set_ease(Tween.EASE_IN_OUT)
	_tween.chain().tween_callback(_terminar_lance.bind(item))


func _terminar_lance(item: Dictionary) -> void:
	_tween = null
	_limpar_saindo()
	pecas.sincronizar(item["fen"])
	pousou.emit(item["sons"])
	var lance: Dictionary = item["lance"]
	if lance.get("promocao"):
		# A peça nova cresce no lugar do peão.
		var nova := pecas.no_em(lance["movimentos"][0][1])
		if nova:
			nova.scale = Vector3.ONE * 0.3
			_tween = create_tween()
			_tween.tween_property(nova, "scale", Vector3.ONE, DURACAO_PROMOCAO) \
				.set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)
			_tween.tween_callback(_proximo)
			return
	_proximo()


func _limpar_saindo() -> void:
	for no in _saindo:
		if is_instance_valid(no):
			no.queue_free()
	_saindo.clear()
