from .benchmark_engine import benchmark_engine, estimate_timings

def evaluate_candidates(video_path, probe_data, content_info, hardware_info, budget_mode="standard", custom_budget_sec=300):
    """
    Evaluates candidate restoration engines against user time budget,
    content type, and local hardware constraints.
    """
    w = probe_data["width"]
    h = probe_data["height"]
    total_frames = probe_data["frame_count"]

    # Resolve budget in seconds
    budget_map = {
        "fast": 120,          # 2 minutes
        "standard": 300,      # 5 minutes
        "high_quality": 600,  # 10 minutes
        "max_quality": 86400, # 24 hours / no limit
        "custom": custom_budget_sec
    }
    budget_sec = budget_map.get(budget_mode, 300)

    # Determine recommended target resolution (SOURCE-AWARE)
    target_scale = content_info.get("recommended_scale", 1.0)
    target_w = int(round(w * target_scale))
    target_h = int(round(h * target_scale))
    target_w = target_w if target_w % 2 == 0 else target_w + 1
    target_h = target_h if target_h % 2 == 0 else target_h + 1

    # Candidate Engines to Benchmark
    candidates = [
        {
            "id": "anime4k_c",
            "name": "Anime4K v4-C Studio Denoise & Restore",
            "type": "Vulkan Compute Shader",
            "description": "Multi-pass edge reconstruction & noise removal. Pristine for wedding cards, typography and flat gradients.",
            "scale": target_scale,
            "width": target_w,
            "height": target_h,
            "base_quality_score": 88,
            "artifact_risk": 5
        },
        {
            "id": "anime4k_a",
            "name": "Anime4K v4-A De-blur & Line Sharpen",
            "type": "Vulkan Compute Shader",
            "description": "De-blurring and aggressive edge sharpening for softer source footage.",
            "scale": target_scale,
            "width": target_w,
            "height": target_h,
            "base_quality_score": 84,
            "artifact_risk": 15
        },
        {
            "id": "fast_fsr",
            "name": "AMD Fast-FSR Edge-Adaptive",
            "type": "Vulkan Spatial Filter",
            "description": "Ultra-fast edge reconstruction. Best for quick previews and maximum frame rates.",
            "scale": target_scale,
            "width": target_w,
            "height": target_h,
            "base_quality_score": 68,
            "artifact_risk": 20
        },
        {
            "id": "realcugan",
            "name": "Real-CUGAN Deep Neural Net",
            "type": "Deep Convolutional Neural Network (ncnn Vulkan)",
            "description": "Generative neural detail restoration. Superb quality on low-resolution source files; computationally intensive on Intel UHD.",
            "scale": 2.0,
            "width": w * 2,
            "height": h * 2,
            "base_quality_score": 96,
            "artifact_risk": 8
        },
        {
            "id": "realesrgan",
            "name": "Real-ESRGAN Video Net",
            "type": "Deep Convolutional Neural Network (ncnn Vulkan)",
            "description": "Deep neural super-resolution for general live-action textures and realistic footage.",
            "scale": 2.0,
            "width": w * 2,
            "height": h * 2,
            "base_quality_score": 92,
            "artifact_risk": 12
        }
    ]

    evaluated_candidates = []

    for c in candidates:
        # Benchmark Candidate
        bench = benchmark_engine(video_path, c["id"], c["width"], c["height"], scale=int(c["scale"]))
        measured_fps = bench["measured_fps"]
        timings = estimate_timings(total_frames, measured_fps)

        fits_budget = timings["total_sec"] <= budget_sec
        time_over_sec = max(0, timings["total_sec"] - budget_sec)

        # Content Compatibility Score
        content_bonus = 0
        if content_info.get("is_wedding_card", False):
            if c["id"] == "anime4k_c":
                content_bonus = 15  # Optimal for cards: denoise without text distortion
            elif c["id"] == "realcugan":
                content_bonus = 12  # Great vector lines if time allows
            elif c["id"] == "fast_fsr":
                content_bonus = -10 # Too soft for fine decorative cards

        # Hardware Penalty for Heavy Neural Nets on low-power Intel GPU
        hw_penalty = 0
        if hardware_info.get("is_low_power_gpu", False) and c["id"] in ["realcugan", "realesrgan"]:
            if max(w, h) >= 1000:
                hw_penalty = 40  # Extreme penalty for 8MP neural computing on Intel 12-EU GPU

        # Time Budget Penalty
        time_penalty = 0
        if not fits_budget:
            # Massive progressive penalty if it exceeds budget
            ratio_over = timings["total_sec"] / max(1, budget_sec)
            time_penalty = min(200, int(ratio_over * 35))

        # Calculate Final Composite Score
        speed_score = min(30, int(measured_fps * 4))
        final_score = (
            c["base_quality_score"]
            + content_bonus
            + speed_score
            - c["artifact_risk"]
            - hw_penalty
            - time_penalty
        )

        evaluated_candidates.append({
            "id": c["id"],
            "name": c["name"],
            "type": c["type"],
            "description": c["description"],
            "target_resolution": f"{c['width']} × {c['height']}",
            "scale": c["scale"],
            "measured_fps": measured_fps,
            "timings": timings,
            "fits_budget": fits_budget,
            "budget_status": "Within Budget" if fits_budget else f"Exceeds Budget (+{timings['formatted_eta']})",
            "score": final_score,
            "confidence": bench["confidence"]
        })

    # Sort candidates by final score descending
    evaluated_candidates.sort(key=lambda x: x["score"], reverse=True)
    recommended = evaluated_candidates[0]

    return {
        "budget_mode": budget_mode,
        "budget_sec": budget_sec,
        "recommended_engine": recommended,
        "all_candidates": evaluated_candidates,
        "source_aware_resolution": f"{target_w} × {target_h} ({target_scale}x)",
        "scale_rationale": content_info.get("scale_rationale", "")
    }
