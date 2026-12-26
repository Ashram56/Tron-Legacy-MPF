shader_type spatial; render_mode unshaded, blend_mix, depth_draw_opaque;
#include "world.gdshaderinc"
uniform float t; uniform vec3 ball; uniform float wave = -1.0; varying vec3 w;
void vertex(){ w = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz; }
void fragment(){
	vec2 px = fwidth(w.xz);
	vec3 c = floor_light(w.xz, px, t);
	float d = length(w - CAMERA_POSITION_WORLD);
	vec3 v = normalize(w - CAMERA_POSITION_WORLD);
	float fr = pow(1.0 - abs(v.y), 5.0);
	c += sky_light(vec3(v.x, abs(v.y), v.z), t) * (0.10 + 0.5 * fr) ;
	float b = length(w.xz - ball.xz);
	c += TEAL * 0.28 * exp(-b * 0.75);
	if (wave > 0.0) c += vec3(0.6,1.0,1.0) * exp(-abs(b - wave) * 0.45) * 0.9 * exp(-wave * 0.012);
	c = mix(c, HAZE * 1.6 + TEAL * 0.35 * exp(-abs(v.x) * 4.0), 1.0 - exp(-d * 0.0042));
	ALBEDO = c;
	ALPHA = clamp(mix(0.70, 0.95, exp(-b * 0.02) * 0.2) + d * 0.002, 0.0, 1.0);
}
