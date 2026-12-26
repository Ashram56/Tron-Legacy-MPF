shader_type canvas_item;
// The storm sky of MEMORY RUN, drawn once into a texture: seven layers of noise a pixel are too slow for every frame.
const vec3 TEAL = vec3(0.10, 0.78, 0.88);
float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
	return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y); }
float fbm(vec2 p){ float s = 0.0, a = 0.5; for (int i = 0; i < 6; i++){ s += a * vn(p); p = mat2(vec2(1.6,1.2), vec2(-1.2,1.6)) * p; a *= 0.5; } return s; }
vec3 sky_light(vec3 d, float t){
	float up = max(d.y, 0.0);
	vec2 q = d.xz / (up + 0.16);
	float n = fbm(q * 0.75 + vec2(t * 0.012, t * 0.02));
	float m = fbm(q * 1.7 + n * 2.2 + 7.0);
	float cl = smoothstep(0.32, 0.85, n * 0.55 + m * 0.6);
	vec3 c = mix(vec3(0.002, 0.012, 0.018), vec3(0.035, 0.21, 0.25), cl * cl * 1.5);
	c += vec3(0.10, 0.45, 0.50) * pow(clamp(m * 1.25 - 0.42, 0.0, 1.0), 3.0) * 2.2;
	c *= 0.55 + 0.7 * exp(-abs(d.x) * 1.3);
	c += TEAL * 0.50 * exp(-up * 13.0) * (0.25 + 1.0 * exp(-abs(d.x) * 3.0));
	return c;
}
void fragment(){
	float a = (UV.x - 0.5) * 6.2831853, e = (1.0 - UV.y) * 1.5707963;
	vec3 c = sky_light(vec3(sin(a) * cos(e), sin(e), -cos(a) * cos(e)), 0.0);
	COLOR = vec4(pow(c, vec3(1.0 / 2.2)), 1.0);
}
