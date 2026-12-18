// Vidro fosco dos painéis da interface (docs/VISUAL.md, Interface): o que está atrás
// (o espaço, o tabuleiro) aparece desfocado e puxado para a cor do painel. A cor e o
// formato vêm da StyleBox (COLOR); a borda arredondada fica no alfa.
shader_type canvas_item;

uniform sampler2D tela : hint_screen_texture, filter_linear_mipmap;
// Quanto da cor do painel cobre o fundo (0 = vidro limpo, 1 = opaco).
uniform float opacidade : hint_range(0.0, 1.0) = 0.8;
// O nível de mipmap do desfoque (cada nível dobra o raio).
uniform float desfoque : hint_range(0.0, 6.0) = 3.5;

void fragment() {
	vec4 cor = COLOR;
	vec2 passo = SCREEN_PIXEL_SIZE * exp2(desfoque) * 0.75;
	vec3 fundo = textureLod(tela, SCREEN_UV, desfoque).rgb * 0.2;
	fundo += textureLod(tela, SCREEN_UV + vec2(passo.x, passo.y), desfoque).rgb * 0.1;
	fundo += textureLod(tela, SCREEN_UV + vec2(-passo.x, passo.y), desfoque).rgb * 0.1;
	fundo += textureLod(tela, SCREEN_UV + vec2(passo.x, -passo.y), desfoque).rgb * 0.1;
	fundo += textureLod(tela, SCREEN_UV + vec2(-passo.x, -passo.y), desfoque).rgb * 0.1;
	fundo += textureLod(tela, SCREEN_UV + vec2(2.0 * passo.x, 0.0), desfoque).rgb * 0.1;
	fundo += textureLod(tela, SCREEN_UV + vec2(-2.0 * passo.x, 0.0), desfoque).rgb * 0.1;
	fundo += textureLod(tela, SCREEN_UV + vec2(0.0, 2.0 * passo.y), desfoque).rgb * 0.1;
	fundo += textureLod(tela, SCREEN_UV + vec2(0.0, -2.0 * passo.y), desfoque).rgb * 0.1;
	COLOR = vec4(mix(fundo, cor.rgb, opacidade), cor.a);
}
