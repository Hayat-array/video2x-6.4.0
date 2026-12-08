import os
import struct
from pathlib import Path

def probe_video(filepath):
    """
    Robust local video inspection layer.
    Extracts container metadata without requiring external network APIs.
    """
    p = Path(filepath)
    if not p.exists():
        raise FileNotFoundError(f"Video file not found: {filepath}")

    filesize = p.stat().st_size
    filesize_mb = round(filesize / (1024 * 1024), 2)

    width = 0
    height = 0
    duration_sec = 0.0
    frame_count = 0
    fps = 30.0
    codec = "Unknown"
    has_audio = False

    try:
        with open(filepath, 'rb') as f:
            # Read first 2MB and last 2MB to find container atoms
            chunks = []
            f.seek(0)
            chunks.append(f.read(min(filesize, 2000000)))
            if filesize > 2000000:
                f.seek(max(0, filesize - 2000000))
                chunks.append(f.read())
            
            combined_data = b"".join(chunks)

            # Detect Codec
            if b'avc1' in combined_data:
                codec = "H.264 / AVC"
            elif b'hev1' in combined_data or b'hvc1' in combined_data:
                codec = "H.265 / HEVC"
            elif b'vp09' in combined_data:
                codec = "VP9"
            elif b'av01' in combined_data:
                codec = "AV1"
            elif b'mp4v' in combined_data:
                codec = "MPEG-4"

            # Detect Audio Stream
            if b'soun' in combined_data or b'mp4a' in combined_data:
                has_audio = True

            # Duration from mvhd
            mvhd_idx = combined_data.find(b'mvhd')
            if mvhd_idx != -1:
                ver = combined_data[mvhd_idx + 4]
                if ver == 0 and len(combined_data) >= mvhd_idx + 24:
                    timescale, dur = struct.unpack('>II', combined_data[mvhd_idx+16:mvhd_idx+24])
                    if timescale > 0:
                        duration_sec = dur / timescale
                elif ver == 1 and len(combined_data) >= mvhd_idx + 36:
                    timescale = struct.unpack('>I', combined_data[mvhd_idx+24:mvhd_idx+28])[0]
                    dur = struct.unpack('>Q', combined_data[mvhd_idx+28:mvhd_idx+36])[0]
                    if timescale > 0:
                        duration_sec = dur / timescale

            # Dimensions from tkhd
            idx = 0
            while True:
                pos = combined_data.find(b'tkhd', idx)
                if pos == -1:
                    break
                if pos >= 4:
                    box_size = int.from_bytes(combined_data[pos-4:pos], 'big')
                    if 80 <= box_size <= 256 and pos - 4 + box_size <= len(combined_data):
                        tbox = combined_data[pos-4 : pos-4+box_size]
                        tw = int.from_bytes(tbox[-8:-4], 'big') >> 16
                        th = int.from_bytes(tbox[-4:], 'big') >> 16
                        if tw > 0 and th > 0:
                            width, height = tw, th
                            break
                idx = pos + 4

            # Sample Count (Frame Count) from stsz
            idx = 0
            while True:
                pos = combined_data.find(b'stsz', idx)
                if pos == -1:
                    break
                if pos + 16 <= len(combined_data):
                    cnt = int.from_bytes(combined_data[pos+12:pos+16], 'big')
                    if cnt > 10 and cnt > frame_count:
                        frame_count = cnt
                idx = pos + 4

    except Exception:
        pass

    # Fallbacks for defaults
    if width == 0 or height == 0:
        width, height = 1280, 720
    if duration_sec <= 0.0:
        duration_sec = 30.0
    if frame_count <= 0:
        frame_count = int(round(duration_sec * 30.0))

    if duration_sec > 0:
        fps = round(frame_count / duration_sec, 2)
    else:
        fps = 30.0

    aspect = round(width / height, 3) if height > 0 else 1.0
    is_vertical = height > width
    bitrate_kbps = round((filesize * 8) / (duration_sec * 1000), 1) if duration_sec > 0 else 0.0

    # Total Raw Pixel Workload in Megapixels
    pixel_workload_mp = round((width * height * frame_count) / 1_000_000, 2)

    return {
        "filepath": str(p.resolve()),
        "filename": p.name,
        "width": width,
        "height": height,
        "aspect_ratio": aspect,
        "is_vertical": is_vertical,
        "duration_sec": round(duration_sec, 2),
        "formatted_duration": f"{int(duration_sec // 60):02d}:{int(duration_sec % 60):02d}",
        "frame_count": frame_count,
        "fps": fps,
        "codec": codec,
        "has_audio": has_audio,
        "filesize_mb": filesize_mb,
        "bitrate_kbps": bitrate_kbps,
        "raw_workload_mp": pixel_workload_mp
    }
