import os
from pathlib import Path
from .video_probe import probe_video

def verify_output(input_path, output_path, target_width=None, target_height=None):
    """
    Automatic post-enhancement verification layer.
    Validates output integrity, audio preservation, and duration fidelity.
    """
    p_out = Path(output_path)
    if not p_out.exists():
        return {
            "passed": False,
            "status": "Failed",
            "error": "Output file does not exist."
        }

    size_mb = round(p_out.stat().st_size / (1024 * 1024), 2)
    if size_mb < 0.05:
        return {
            "passed": False,
            "status": "Failed",
            "error": f"Output file is suspiciously small ({size_mb} MB) or empty."
        }

    # Probe Input and Output
    inp_info = probe_video(input_path)
    out_info = probe_video(output_path)

    checks = []

    # 1. Size Check
    checks.append({
        "name": "File Size & Integrity",
        "passed": size_mb > 0.1,
        "detail": f"{size_mb} MB generated"
    })

    # 2. Audio Stream Preservation Check
    if inp_info.get("has_audio", False):
        audio_ok = out_info.get("has_audio", False)
        checks.append({
            "name": "Audio Stream Preservation",
            "passed": audio_ok,
            "detail": "Audio stream preserved" if audio_ok else "Audio missing in output"
        })
    else:
        checks.append({
            "name": "Audio Stream Preservation",
            "passed": True,
            "detail": "Source had no audio stream"
        })

    # 3. Duration Fidelity Check
    inp_dur = inp_info.get("duration_sec", 0.0)
    out_dur = out_info.get("duration_sec", 0.0)
    dur_diff = abs(inp_dur - out_dur)
    dur_ok = dur_diff <= 1.0  # within 1 second
    checks.append({
        "name": "Duration Fidelity",
        "passed": dur_ok,
        "detail": f"{out_info.get('formatted_duration', '00:00')} (Diff: {round(dur_diff, 2)}s)"
    })

    # 4. Dimension Verification
    out_w = out_info.get("width", 0)
    out_h = out_info.get("height", 0)
    checks.append({
        "name": "Output Dimensions",
        "passed": out_w > 0 and out_h > 0,
        "detail": f"{out_w} × {out_h} ({out_info.get('codec', 'H.264')})"
    })

    all_passed = all(c["passed"] for c in checks)

    return {
        "passed": all_passed,
        "status": "Verified Perfect" if all_passed else "Warning / Divergence",
        "checks": checks,
        "output_path": str(p_out.resolve()),
        "filesize_mb": size_mb,
        "output_dimensions": f"{out_w} × {out_h}",
        "codec": out_info.get("codec", "H.264")
    }
