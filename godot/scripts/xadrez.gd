class_name Xadrez
## Conversões entre casas ("e4"), posições na cena e o FEN, e o raio do clique.
## Nenhuma regra de xadrez: os lances legais, o xeque e o fim vêm prontos do Python.
##
## A casa tem 1 unidade de lado e o tabuleiro fica centrado na origem, com as brancas
## do lado +z: a1 = (-3.5, 0, 3.5) e h8 = (3.5, 0, -3.5). O topo das casas é y = 0.

const COLUNAS := "abcdefgh"
const FEN_INICIAL := "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"

## Para o clique, cada peça é um cilindro em pé com este raio e a altura do tipo.
## As alturas são as dos modelos em godot/modelos/ (um teste confere).
const RAIO_PECA := 0.3
const ALTURA_PECA := {"p": 0.93, "r": 1.05, "n": 1.3, "b": 1.48, "q": 1.56, "k": 1.64}


static func casa_para_pos(casa: String) -> Vector3:
	var coluna := COLUNAS.find(casa[0])
	var linha := int(casa[1]) - 1
	return Vector3(coluna - 3.5, 0.0, 3.5 - linha)


## A casa embaixo do ponto, ou "" fora do tabuleiro.
static func pos_para_casa(ponto: Vector3) -> String:
	var coluna := floori(ponto.x + 4.0)
	var linha := floori(4.0 - ponto.z)
	if coluna < 0 or coluna > 7 or linha < 0 or linha > 7:
		return ""
	return COLUNAS[coluna] + str(linha + 1)


## {casa: letra} com as peças do FEN ("P" peão branco, "k" rei preto...).
static func pecas_da_fen(fen: String) -> Dictionary:
	var pecas := {}
	var linhas := fen.split(" ")[0].split("/")
	for i in linhas.size():
		var linha := 7 - i
		var coluna := 0
		for letra in linhas[i]:
			if letra.is_valid_int():
				coluna += int(letra)
			else:
				pecas[COLUNAS[coluna] + str(linha + 1)] = letra
				coluna += 1
	return pecas


static func altura(letra: String) -> float:
	return ALTURA_PECA[letra.to_lower()]


## A casa que o raio toca: a peça mais próxima no caminho, senão o tabuleiro.
## Assim, clicar na cabeça de uma peça escolhe a casa dela, e não a de trás.
static func casa_do_raio(origem: Vector3, direcao: Vector3, pecas: Dictionary) -> String:
	var melhor_t := INF
	var melhor := ""
	for casa in pecas:
		var t_peca := _raio_no_cilindro(origem, direcao, casa_para_pos(casa), altura(pecas[casa]))
		if t_peca < melhor_t:
			melhor_t = t_peca
			melhor = casa
	if melhor != "":
		return melhor
	if absf(direcao.y) < 1e-6:
		return ""
	var t := -origem.y / direcao.y
	if t <= 0.0:
		return ""
	return pos_para_casa(origem + direcao * t)


## Distância ao longo do raio até o cilindro (lado ou tampa), ou INF se não toca.
static func _raio_no_cilindro(o: Vector3, d: Vector3, base: Vector3, h: float) -> float:
	var melhor := INF
	var ox := o.x - base.x
	var oz := o.z - base.z
	var a := d.x * d.x + d.z * d.z
	if a > 1e-9:
		var b := 2.0 * (ox * d.x + oz * d.z)
		var c := ox * ox + oz * oz - RAIO_PECA * RAIO_PECA
		var delta := b * b - 4.0 * a * c
		if delta >= 0.0:
			var t := (-b - sqrt(delta)) / (2.0 * a)
			var y := o.y + d.y * t
			if t > 0.0 and y >= base.y and y <= base.y + h:
				melhor = t
	if absf(d.y) > 1e-9:
		var t := (base.y + h - o.y) / d.y
		if t > 0.0 and t < melhor:
			var p := o + d * t
			if Vector2(p.x - base.x, p.z - base.z).length() <= RAIO_PECA:
				melhor = t
	return melhor
