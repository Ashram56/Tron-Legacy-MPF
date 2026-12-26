shader_type spatial; render_mode unshaded, cull_disabled;
#include "world.gdshaderinc"
// The corridor's walls: one swept shell each side. UV.y = 0 at the floor, 1 at the lip; the pattern is fixed to the world.
uniform float t; uniform float wave = -1.0; uniform vec3 ball; uniform float level = 0.0;
varying vec3 w; varying vec3 n; varying float side;
void vertex(){ w = (MODEL_MATRIX * vec4(VERTEX,1.0)).xyz; n = normalize(mat3(MODEL_MATRIX) * NORMAL); side = sign(w.x); }
float line(float x, float wd, float px){ return (1.0 - smoothstep(wd, wd + px * 1.5, abs(x))) * clamp(wd * 2.5 / max(px, 1e-4), 0.15, 1.0); }
void fragment(){
	vec3 v = normalize(w - CAMERA_POSITION_WORLD); float d = length(w - CAMERA_POSITION_WORLD);
	float h = UV.y; float z = -w.z; float px = fwidth(z), ph = fwidth(h);
	vec3 N = normalize(n); vec3 r = reflect(v, N);
	vec3 c = vec3(0.004, 0.018, 0.026);
	c += sky_light(vec3(r.x, abs(r.y), r.z), t) * (0.25 + 0.9 * pow(1.0 - abs(dot(v, N)), 3.0));     // polished shell
	float bay = 42.0; float s = z + h * h * 16.0;                       // ribs sweep forward as they rise
	float id = floor(s / bay); float u = fract(s / bay); float k = h21(vec2(id, side * 3.0 + 9.0));
	// long seams that run along the wall, rising and falling from bay to bay
	float bend = 0.045 * sin(z * 0.045 + side) + 0.02 * sin(z * 0.11);
	float seamA = h - (0.36 + bend), seamB = h - (0.62 + bend * 0.6), lip = h - 0.965;
	c += TEAL * (line(seamA, 0.008, ph) * 1.2 + 0.42 * exp(-abs(seamA) * 26.0));
	c += TEAL * (line(seamB, 0.004, ph) * 0.8 + 0.16 * exp(-abs(seamB) * 30.0));
	c += vec3(0.55, 0.98, 1.0) * (line(lip, 0.012, ph) * 1.3 + 0.45 * exp(-abs(lip) * 20.0));
	// light washing up from the floor
	c += TEAL * 0.42 * exp(-h * 9.0);
	// swept ribs: a dark groove lit from inside
	float rib = (u - 0.5) * bay;
	c *= 1.0 - 0.6 * exp(-abs(rib) * 1.1);
	c += TEAL * (line(rib - 0.9, 0.09, px) + 0.35 * exp(-abs(rib - 0.9) * 1.6)) * smoothstep(0.02, 0.2, h) * (0.55 + 0.45 * sin(t * 1.6 + id * 1.7));
	// soft light panels between the ribs, breathing
	float pan = smoothstep(0.62, 0.70, u) * smoothstep(0.95, 0.88, u) * smoothstep(0.42 + bend, 0.45 + bend, h) * smoothstep(0.60 + bend * 0.6, 0.57 + bend * 0.6, h);
	c += mix(TEAL, vec3(0.5, 0.95, 1.0), 0.3) * pan * step(0.35, k) * (0.22 + 0.22 * sin(t * 2.2 + k * 20.0));
	// packets of light chased along the seams
	float run = fract(z / 170.0 - t * (0.42 + level * 0.06) + side * 0.23);
	c += vec3(0.7, 1.0, 1.0) * smoothstep(0.90, 1.0, run) * exp(-abs(seamA) * 60.0) * 1.7;
	float run2 = fract(z / 230.0 + t * 0.30 + side * 0.4);
	c += vec3(1.0, 0.70, 0.30) * smoothstep(0.965, 1.0, 1.0 - run2) * exp(-abs(seamB) * 90.0) * 1.5;
	// the ball lights the wall it comes near; a loaded level runs down the corridor
	c += TEAL * 0.35 * exp(-length(w - ball) * 0.12);
	if (wave > 0.0) c += vec3(1.0, 0.72, 0.32) * exp(-abs(length(w.xz - ball.xz) - wave) * 0.13) * 0.7 * exp(-wave * 0.006);
	ALBEDO = mix(HAZE * 1.7, c, exp(-d * 0.0042));
}
