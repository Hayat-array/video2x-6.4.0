//!DESC AMD Contrast Adaptive Sharpening (CAS)
//!HOOK MAIN
//!BIND HOOKED

// Sharpness strength: 0.0 (subtle) to 1.0 (strong). Default: 0.85
#define SHARPNESS 0.85

vec4 hook() {
    vec2 pos = HOOKED_pos;
    vec2 pt = HOOKED_pt;

    // Sample cross neighborhood:
    //      b
    //   d  e  f
    //      h
    vec3 b = HOOKED_texOff(vec2(0.0, -1.0)).rgb;
    vec3 d = HOOKED_texOff(vec2(-1.0, 0.0)).rgb;
    vec3 e = HOOKED_texOff(vec2(0.0,  0.0)).rgb;
    vec3 f = HOOKED_texOff(vec2(1.0,  0.0)).rgb;
    vec3 h = HOOKED_texOff(vec2(0.0,  1.0)).rgb;

    // Min and max for ringing avoidance
    vec3 mn = min(min(b, d), min(e, min(f, h)));
    vec3 mx = max(max(b, d), max(e, max(f, h)));

    // Smooth min/max to reduce artifacts
    vec3 amp = clamp(min(mn, 2.0 - mx) / max(mx, vec3(1e-5)), 0.0, 1.0);
    vec3 w = -sqrt(amp) * SHARPNESS * 0.25;

    // Filter output
    vec3 color = ((b + d + f + h) * w + e) / (4.0 * w + 1.0);
    color = clamp(color, 0.0, 1.0);

    return vec4(color, HOOKED_texOff(vec2(0.0, 0.0)).a);
}
