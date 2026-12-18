// As casas do tabuleiro: pedra polida com veios leves de mármore (docs/VISUAL.md).
// O veio usa a posição no mundo, então cada casa sai diferente com o mesmo material.
shader_type spatial;

#include "res://shaders/ruido.gdshaderinc"

uniform vec3 cor : source_color = vec3(0.85, 0.85, 0.88);
uniform vec3 cor_veio : source_color = vec3(0.55, 0.55, 0.62);
uniform float forca_veio : hint_range(0.0, 1.0) = 0.4;
uniform float rugosidade : hint_range(0.0, 1.0) = 0.08;
uniform float escala = 1.3;

varying vec3 pos_mundo;

void vertex() {
	pos_mundo = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec3 p = pos_mundo * escala;
	float n = fbm(p + vec3(fbm(p * 1.7)) * 2.0);
	float veio = pow(1.0 - abs(sin((p.x + p.z * 0.6 + n * 3.0) * 2.5)), 10.0);
	ALBEDO = mix(cor, cor_veio, clamp(veio * forca_veio + (n - 0.5) * 0.15, 0.0, 1.0));
	ROUGHNESS = rugosidade + veio * 0.08;
	SPECULAR = 0.6;
}
