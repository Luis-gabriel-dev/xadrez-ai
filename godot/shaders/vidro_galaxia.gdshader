// As peças: vidro por fora e uma galáxia azul e rosa por dentro (docs/VISUAL.md).
//
// A galáxia é um raymarching curto no espaço do objeto: da superfície da frente, o raio
// anda para dentro da peça somando nebulosa e estrelas. Como é 3D, ela tem profundidade
// e muda quando a câmera gira. As brancas e as pretas usam este mesmo shader com
// parâmetros diferentes (scripts/pecas.gd).
//
// Alfa pré-multiplicado: ALPHA é quanto o vidro esconde do fundo; a galáxia (EMISSION)
// e o brilho do vidro somam por cima sem serem apagados pela transparência.
shader_type spatial;
render_mode blend_premul_alpha, depth_draw_always, cull_back;

#include "res://shaders/ruido.gdshaderinc"

uniform vec3 cor_vidro : source_color = vec3(0.85, 0.9, 1.0);
// Quanto o vidro esconde do fundo no centro (as bordas escondem mais, pelo fresnel).
uniform float opacidade : hint_range(0.0, 1.0) = 0.2;
uniform vec3 cor_borda : source_color = vec3(0.7, 0.8, 1.0);
uniform float brilho_borda = 1.0;
uniform vec3 cor_azul : source_color = vec3(0.1, 0.45, 1.0);
uniform vec3 cor_rosa : source_color = vec3(1.0, 0.3, 0.7);
uniform float brilho_galaxia = 2.0;
uniform float densidade_galaxia = 1.0;
uniform float brilho_estrelas = 3.0;
uniform float escala_galaxia = 3.0;
uniform float velocidade = 0.03;
uniform float rugosidade : hint_range(0.0, 1.0) = 0.04;
// Cada peça tem a sua, para as galáxias não saírem iguais (pecas.gd).
instance uniform float semente = 0.0;

const int PASSOS = 20;

varying vec3 pos_obj;
varying vec3 cam_obj;

void vertex() {
	pos_obj = VERTEX;
	cam_obj = (inverse(MODEL_MATRIX) * vec4(CAMERA_POSITION_WORLD, 1.0)).xyz;
}

void fragment() {
	vec3 dir = normalize(pos_obj - cam_obj);
	// Um raio que entra a uma distância r do eixo atravessa no máximo 2r da peça.
	float alcance = clamp(length(pos_obj.xz) * 2.0, 0.08, 0.8);
	float passo = alcance / float(PASSOS);
	vec3 deslocamento = vec3(semente * 17.0, semente * 5.0 + TIME * velocidade, semente * 11.0);

	vec3 luz = vec3(0.0);
	float transmissao = 1.0;
	for (int i = 0; i < PASSOS; i++) {
		vec3 p = pos_obj + dir * (passo * (float(i) + 0.5));
		vec3 q = p * escala_galaxia + deslocamento;
		// Nebulosa com redemoinho (o ruído deforma a própria entrada).
		float n = fbm3(q + vec3(fbm3(q * 0.7 + vec3(4.0)) * 1.6));
		float densidade = smoothstep(0.42, 0.85, n) * densidade_galaxia;
		float mistura = ruido(q * 0.6 + vec3(3.0));
		vec3 cor = mix(cor_azul, cor_rosa, smoothstep(0.35, 0.65, mistura));
		// Estrelas: no máximo uma por célula de uma grade fina.
		vec3 g = q * 6.0;
		vec3 celula = floor(g);
		vec3 h = hash33(celula);
		float estrela = 0.0;
		if (h.x < 0.045) {
			vec3 centro = celula + 0.5 + (h - 0.5) * 0.6;
			estrela = smoothstep(0.3, 0.0, length(g - centro)) * (0.3 + 0.7 * h.y * h.y);
		}
		luz += transmissao * (cor * densidade + vec3(0.9, 0.9, 1.0) * estrela * brilho_estrelas) * passo * 6.0;
		transmissao *= exp(-densidade * passo * 5.0);
	}

	float fresnel = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 3.0);
	float alfa = clamp(opacidade + fresnel * 0.55, 0.0, 1.0);
	// Vidro quase não tem luz difusa: o que aparece é o reflexo (especular) e o que está dentro.
	ALBEDO = cor_vidro * alfa * 0.5;
	ROUGHNESS = rugosidade;
	SPECULAR = 0.7;
	EMISSION = luz * brilho_galaxia + cor_borda * fresnel * brilho_borda;
	ALPHA = alfa;
}
