shader_type spatial; render_mode unshaded, cull_disabled, depth_draw_never, shadows_disabled;
#include "world.gdshaderinc"
uniform float t; varying vec3 dir;
void vertex(){ dir = VERTEX; }
void fragment(){ ALBEDO = sky_light(normalize(dir), t); }
