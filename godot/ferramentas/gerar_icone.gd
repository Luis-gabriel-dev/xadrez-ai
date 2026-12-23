extends SceneTree
## Gera o godot/icone.ico (o ícone dos executáveis) a partir do godot/icone.svg:
##   godot --headless --path godot --script res://ferramentas/gerar_icone.gd [-- <pasta das prévias>]
## Cada tamanho é desenhado direto do SVG (fica mais nítido que reduzir o de 256 px) e entra
## no .ico como PNG, que o Windows lê desde o Vista. Com a pasta, grava também um PNG de
## cada tamanho, para conferir o desenho.

const SVG := "res://icone.svg"
const ICO := "res://icone.ico"
const TAMANHOS: Array[int] = [16, 20, 24, 32, 40, 48, 64, 128, 256]


func _init() -> void:
	var argumentos := OS.get_cmdline_user_args()
	var previas := argumentos[0] if argumentos.size() > 0 else ""
	quit(gerar(previas))


func gerar(previas: String) -> int:
	var svg := FileAccess.get_file_as_string(SVG)
	if svg.is_empty():
		push_error("Não li %s." % SVG)
		return 1
	var pngs: Array[PackedByteArray] = []
	for tamanho in TAMANHOS:
		var imagem := desenhar(svg, tamanho)
		if imagem == null:
			push_error("Não desenhei o ícone em %d px." % tamanho)
			return 1
		pngs.append(imagem.save_png_to_buffer())
		if previas != "":
			imagem.save_png(previas.path_join("icone_%d.png" % tamanho))
	var arquivo := FileAccess.open(ICO, FileAccess.WRITE)
	if arquivo == null:
		push_error("Não gravei %s." % ICO)
		return 1
	arquivo.store_buffer(montar_ico(TAMANHOS, pngs))
	arquivo.close()
	print("Ícone gravado: %s (%d tamanhos)" % [ProjectSettings.globalize_path(ICO), TAMANHOS.size()])
	return 0


## O SVG desenhado em `tamanho` x `tamanho` pixels.
static func desenhar(svg: String, tamanho: int) -> Image:
	var imagem := Image.new()
	if imagem.load_svg_from_string(svg, tamanho / 256.0) != OK:
		return null
	if imagem.get_width() != tamanho or imagem.get_height() != tamanho:
		imagem.resize(tamanho, tamanho, Image.INTERPOLATE_LANCZOS)
	return imagem


## Um .ico com uma imagem PNG por tamanho: o cabeçalho, uma entrada de 16 bytes para cada
## imagem e depois as imagens. No cabeçalho, 256 px vira 0.
static func montar_ico(tamanhos: Array[int], pngs: Array[PackedByteArray]) -> PackedByteArray:
	var saida := StreamPeerBuffer.new()
	saida.big_endian = false
	saida.put_u16(0)
	saida.put_u16(1)
	saida.put_u16(tamanhos.size())
	var posicao := 6 + 16 * tamanhos.size()
	for i in tamanhos.size():
		var lado := tamanhos[i] % 256
		saida.put_u8(lado)
		saida.put_u8(lado)
		saida.put_u8(0)
		saida.put_u8(0)
		saida.put_u16(1)
		saida.put_u16(32)
		saida.put_u32(pngs[i].size())
		saida.put_u32(posicao)
		posicao += pngs[i].size()
	for png in pngs:
		saida.put_data(png)
	return saida.data_array
