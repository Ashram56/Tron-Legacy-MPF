// MEMORY RUN: what the floor, the walls, the data and the ball's mirror share.
const vec3 TEAL = vec3(0.10, 0.78, 0.88);
const vec3 HAZE = vec3(0.012, 0.17, 0.205);
float h21(vec2 p){ p = fract(p * vec2(123.34, 456.21)); p += dot(p, p + 45.32); return fract(p.x * p.y); }
float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
	return mix(mix(h21(i), h21(i+vec2(1,0)), f.x), mix(h21(i+vec2(0,1)), h21(i+vec2(1,1)), f.x), f.y); }
// a line of light every `step`: thin core plus halo, faded where finer than a pixel
float lit(float c, float every, float w, float halo, float px){
	float d = abs(fract(c / every + 0.5) - 0.5) * every;
	float core = 1.0 - smoothstep(w, w + px * 1.5, d);
	core *= clamp(w * 2.0 / max(px, 0.0001), 0.12, 1.0);
	return core + halo * exp(-d * 5.0) * clamp(1.0 - px * 1.2, 0.0, 1.0);
}
vec3 floor_light(vec2 p, vec2 px, float t){
	vec3 c = vec3(0.004, 0.016, 0.022) * (0.6 + 0.8 * vn(p * 0.35));
	float lanes = lit(p.x, 6.5, 0.055, 0.30, px.x);
	float cross_ = lit(p.y, 13.0, 0.045, 0.22, px.y);
	c += TEAL * (lanes * 1.0 + cross_ * 0.75);
	// circuit runs: short stubs hanging off the lanes, a different one in each cell
	vec2 cell = floor(vec2(p.x / 6.5 + 0.5, p.y / 13.0));
	float r = h21(cell);
	c += TEAL * 0.22 * lit(p.x + r * 4.0, 6.5, 0.025, 0.08, px.x) * step(r, 0.55) * step(0.3, fract(p.y / 13.0)) ;
	// packets running along the lanes
	float lane = floor(p.x / 6.5 + 0.5);
	float run = fract(p.y / 90.0 + t * (0.5 + 0.5 * h21(vec2(lane, 3.0))) + h21(vec2(lane, 9.0)));
	float dx = abs(fract(p.x / 6.5 + 0.5) - 0.5) * 6.5;
	c += vec3(0.75, 1.0, 1.0) * smoothstep(0.94, 1.0, run) * exp(-dx * 7.0) * 1.6;
	return c;
}
// The storm sky, baked once by bake_sky.gdshader (mini_games.gd): u = heading, v = height above the horizon.
uniform sampler2D sky_map : repeat_enable, filter_linear;      // stored as sRGB, read back by hand: the same in every renderer
vec3 sky_light(vec3 d, float t){
	return pow(textureLod(sky_map, vec2(atan(d.x, -d.z) / 6.2831853 + 0.5 + t * 0.0005, clamp(1.0 - asin(clamp(d.y, 0.0, 1.0)) / 1.5707963, 0.004, 0.996)), 0.0).rgb, vec3(2.2));
}
