def analyze_content(probe_data):
    """
    Analyzes video characteristics to determine optimal restoration profile.
    Distinguishes graphic/wedding typography from natural video and anime.
    """
    fname = probe_data.get("filename", "").lower()
    w = probe_data.get("width", 1280)
    h = probe_data.get("height", 720)
    aspect = probe_data.get("aspect_ratio", 1.0)
    is_vertical = probe_data.get("is_vertical", False)
    duration = probe_data.get("duration_sec", 30.0)

    # Keywords indicative of graphic cards / typography / invitations
    graphic_keywords = [
        "wedding", "invitation", "card", "design", "presentation",
        "typography", "poster", "intro", "announcement", "banner", "flyer"
    ]
    is_graphic_by_name = any(kw in fname for kw in graphic_keywords)

    # Determine Content Category
    if is_graphic_by_name or (is_vertical and duration <= 60.0):
        category = "Wedding / Card / Graphic Typography"
        confidence = "High" if is_graphic_by_name else "Medium"
        priorities = [
            "Clean vector edges & thin ornamental borders",
            "Zero text distortion & anti-ringing",
            "Gradient smoothing & macroblock removal",
            "No hallucinated textures"
        ]
        recommended_strategy = "native_restoration" if max(w, h) >= 1080 else "conservative_upscale"
    elif "anime" in fname or "cartoon" in fname or "animation" in fname:
        category = "Animation / Illustrated Artwork"
        confidence = "High"
        priorities = [
            "Line art reconstruction",
            "Flat color denoise",
            "Edge enhancement"
        ]
        recommended_strategy = "ai_2x_upscale"
    else:
        category = "Live-Action Video / Natural Footage"
        confidence = "Medium"
        priorities = [
            "Photographic texture preservation",
            "Temporal consistency & motion stability",
            "Mild de-noise"
        ]
        recommended_strategy = "balanced_clean"

    # Resolution recommendation logic (SOURCE-AWARE)
    max_dim = max(w, h)
    if max_dim >= 1400:
        recommended_scale = 1.0
        scale_rationale = f"Source is already high definition ({w}x{h}). Restoring at native resolution delivers maximum text clarity without 20+ hour compute penalties."
    elif max_dim >= 900:
        recommended_scale = 1.0
        scale_rationale = f"Source is HD ({w}x{h}). Native resolution cleanup and edge reconstruction recommended."
    elif max_dim <= 600:
        recommended_scale = 2.0
        scale_rationale = f"Source is low-resolution ({w}x{h}). 2x Super-Resolution recommended to reveal crisp details."
    else:
        recommended_scale = 1.5
        scale_rationale = f"Source resolution ({w}x{h}) can be moderately enhanced to 1080p-tier."

    return {
        "content_category": category,
        "confidence": confidence,
        "priorities": priorities,
        "recommended_strategy": recommended_strategy,
        "recommended_scale": recommended_scale,
        "scale_rationale": scale_rationale,
        "is_wedding_card": "wedding" in category.lower() or "card" in category.lower()
    }
