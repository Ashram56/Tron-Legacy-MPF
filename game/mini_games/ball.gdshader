shader_type spatial; render_mode unshaded;
#include "world.gdshaderinc"
uniform float t; varying vec3 w; varying vec3 n;
void vertex(){ w = (MODEL_MATRIX * vec4(VERTEX,1.0)).xyz; n = normalize(mat3(MODEL_MATRIX) * NORMAL); }
void fragment(){
	vec3 v = normalize(w - CAMERA_POSITION_WORLD); vec3 N = normalize(n);
	vec3 r = reflect(v, N);
	vec3 c;
	if (r.y < -0.002) { vec2 q = w.xz + r.xz * (w.y / -r.y); float far = length(q - w.xz);
		c = floor_light(q, fwidth(q) + 0.02, t) * 1.15 * exp(-far * 0.02) + HAZE * (1.0 - exp(-far * 0.03)) * 2.0;
		c *= smoothstep(0.0, 0.9, w.y) * 0.8 + 0.2; }
	else c = sky_light(r, t) * 1.9;
	// chrome: a cold key light above, a softer one on each side, a bright rim
	float key = max(dot(r, normalize(vec3(-0.35, 0.85, 0.35))), 0.0);
	c += vec3(0.95, 1.0, 1.0) * (smoothstep(0.93, 0.965, key) * 1.1 + pow(key, 7.0) * 0.45);
	c += vec3(0.55, 0.72, 0.78) * smoothstep(0.55, 0.95, r.x * 0.8 + r.y * 0.45) * 0.35;
	c += vec3(0.62, 0.70, 0.74) * (0.10 + 0.28 * max(N.y, 0.0));
	c += vec3(0.45, 0.95, 1.0) * pow(1.0 - abs(dot(v, N)), 3.5) * 0.8;
	ALBEDO = c;
}
