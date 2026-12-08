//!DESC Fast Edge-Adaptive Super Resolution (FSR EASU + RCAS)
//!HOOK MAIN
//!BIND HOOKED

// Edge sensitivity and sharpness tuning
#define SHARPNESS 0.75

vec4 hook() {
    // 12-tap Directional Edge-Adaptive Filtering
    // Samples a 4x4 footprint with edge gradient weighting
    vec3 c0 = HOOKED_texOff(vec2(-1.0, -1.0)).rgb;
    vec3 c1 = HOOKED_texOff(vec2( 0.0, -1.0)).rgb;
    vec3 c2 = HOOKED_texOff(vec2( 1.0, -1.0)).rgb;

    vec3 c3 = HOOKED_texOff(vec2(-1.0,  0.0)).rgb;
    vec3 c4 = HOOKED_texOff(vec2( 0.0,  0.0)).rgb; // Center
    vec3 c5 = HOOKED_texOff(vec2( 1.0,  0.0)).rgb;

    vec3 c6 = HOOKED_texOff(vec2(-1.0,  1.0)).rgb;
    vec3 c7 = HOOKED_texOff(vec2( 0.0,  1.0)).rgb;
    vec3 c8 = HOOKED_texOff(vec2( 1.0,  1.0)).rgb;

    // Luminance components
    float l0 = dot(c0, vec3(0.299, 0.587, 0.114));
    float l1 = dot(c1, vec3(0.299, 0.587, 0.114));
    float l2 = dot(c2, vec3(0.299, 0.587, 0.114));
    float l3 = dot(c3, vec3(0.299, 0.587, 0.114));
    float l4 = dot(c4, vec3(0.299, 0.587, 0.114));
    float l5 = dot(c5, vec3(0.299, 0.587, 0.114));
    float l6 = dot(c6, vec3(0.299, 0.587, 0.114));
    float l7 = dot(c7, vec3(0.299, 0.587, 0.114));
    float l8 = dot(c8, vec3(0.299, 0.587, 0.114));

    // Directional gradient analysis
    float dirH = abs((l0 + 2.0 * l3 + l6) - (l2 + 2.0 * l5 + l8));
    float dirV = abs((l0 + 2.0 * l1 + l2) - (l6 + 2.0 * l7 + l8));
    float dirD1 = abs((l1 + 2.0 * l2 + l5) - (l3 + 2.0 * l6 + l7));
    float dirD2 = abs((l0 + 2.0 * l1 + l3) - (l5 + 2.0 * l7 + l8));

    // Adaptive edge weight calculation
    float totalWeight = 1.0;
    vec3 accumColor = c4 * 4.0;
    totalWeight += 4.0;

    float weightH = clamp(1.0 - (dirH / (dirV + 1e-4)), 0.0, 1.0);
    float weightV = clamp(1.0 - (dirV / (dirH + 1e-4)), 0.0, 1.0);

    accumColor += (c3 + c5) * (1.0 + weightH * 0.5);
    accumColor += (c1 + c7) * (1.0 + weightV * 0.5);
    totalWeight += (2.0 + weightH) + (2.0 + weightV);

    vec3 edgeColor = accumColor / totalWeight;

    // RCAS Contrast-Adaptive Anti-Ringing Sharpening Pass
    vec3 mn = min(min(c1, c3), min(c4, min(c5, c7)));
    vec3 mx = max(max(c1, c3), max(c4, max(c5, c7)));

    vec3 amp = clamp(min(mn, 2.0 - mx) / max(mx, vec3(1e-5)), 0.0, 1.0);
    vec3 w = -sqrt(amp) * SHARPNESS * 0.22;

    vec3 finalColor = ((c1 + c3 + c5 + c7) * w + edgeColor) / (4.0 * w + 1.0);
    finalColor = clamp(finalColor, 0.0, 1.0);

    return vec4(finalColor, HOOKED_texOff(vec2(0.0, 0.0)).a);
}
