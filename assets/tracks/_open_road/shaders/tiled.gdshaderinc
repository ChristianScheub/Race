// Patterns laid out in world space. Long tracks move the world back to the car in whole steps of
// WORLD_STEP metres along x and z (never y). Every such pattern has to repeat exactly within that
// step, or it would jump; adding the travelled distance back here would cost the precision that the
// move wins. So: texture scales and waves are whole fractions of the step, and cells are counted
// modulo the step before they are hashed.
const float WORLD_STEP = 2048.0;

// Texture coordinates of a pattern that repeats about every `size` metres.
vec2 tiled(vec2 p, float size) {
	return p * (round(WORLD_STEP / size) / WORLD_STEP);
}

// The cell of tiled(p, size) as a number to hash. `at` may be wobbled.
vec2 tiled_cell(vec2 at, float size) {
	return mod(floor(at), round(WORLD_STEP / size));
}

// A wave through the world, `turns` whole periods per step along x and z.
float world_wave(vec2 p, vec2 turns) {
	return dot(p, turns) * TAU / WORLD_STEP;
}
