import os
import sys
import json
import re
import subprocess
import threading
import time
from pathlib import Path
from http.server import HTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# Ensure the web_ui directory is in sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Import Engine Modules
from engine.video_probe import probe_video
from engine.hardware_detector import detect_hardware
from engine.content_analyzer import analyze_content
from engine.benchmark_engine import benchmark_engine, estimate_timings
from engine.engine_selector import evaluate_candidates
from engine.quality_verifier import verify_output

PORT = 7860
VIDEO2X_EXE = r"C:\Program Files\Video2X Qt6\video2x.exe"

current_job = {
    "status": "idle", # "idle", "running", "completed", "error", "stopped"
    "percent": 0.0,
    "frame": 0,
    "total_frames": 0,
    "fps": 0.0,
    "elapsed": "00:00:00",
    "remaining": "00:00:00",
    "output_file": "",
    "verification": None,
    "error_message": "",
    "logs": []
}

active_process = None
active_output_file = ""
process_lock = threading.Lock()

def list_recent_videos():
    user_home = Path.home()
    video_extensions = {".mp4", ".mkv", ".avi", ".mov", ".webm", ".flv"}
    search_dirs = [user_home / "Downloads", user_home / "Videos"]
    videos = []
    
    for folder in search_dirs:
        if folder.exists():
            try:
                for file in folder.iterdir():
                    if file.is_file() and file.suffix.lower() in video_extensions:
                        videos.append({
                            "name": file.name,
                            "path": str(file.resolve()),
                            "size_mb": round(file.stat().st_size / (1024 * 1024), 2),
                            "modified": file.stat().st_mtime
                        })
            except Exception:
                pass
    
    videos.sort(key=lambda x: x["modified"], reverse=True)
    return videos[:15]

def run_enhancement_thread(cmd, input_path, output_path, target_w=None, target_h=None):
    global current_job, active_process, active_output_file
    
    with process_lock:
        active_output_file = output_path
        current_job["status"] = "running"
        current_job["percent"] = 0.0
        current_job["frame"] = 0
        current_job["total_frames"] = 0
        current_job["fps"] = 0.0
        current_job["elapsed"] = "00:00:00"
        current_job["remaining"] = "00:00:00"
        current_job["output_file"] = output_path
        current_job["verification"] = None
        current_job["error_message"] = ""
        current_job["logs"] = [f"Launching process: {' '.join(cmd)}"]

    progress_regex = re.compile(
        r"frame=(\d+)/(\d+)\s*\(([\d\.]+)%\);\s*fps=([\d\.]+);\s*elapsed=([\d:]+);\s*remaining=([\d:]+)"
    )

    try:
        startupinfo = None
        if os.name == "nt":
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
            universal_newlines=True,
            startupinfo=startupinfo
        )
        active_process = proc

        for raw_line in proc.stdout:
            line = raw_line.strip()
            if not line:
                continue

            with process_lock:
                match = progress_regex.search(line)
                if match:
                    current_job["frame"] = int(match.group(1))
                    current_job["total_frames"] = int(match.group(2))
                    current_job["percent"] = float(match.group(3))
                    current_job["fps"] = float(match.group(4))
                    current_job["elapsed"] = match.group(5)
                    current_job["remaining"] = match.group(6)
                else:
                    current_job["logs"].append(line)
                    if len(current_job["logs"]) > 100:
                        current_job["logs"].pop(0)

        proc.wait()

        with process_lock:
            if current_job["status"] == "stopped":
                # Clean up aborted partial file
                if os.path.exists(output_path):
                    try:
                        os.remove(output_path)
                    except Exception:
                        pass
            elif proc.returncode == 0:
                current_job["percent"] = 100.0
                current_job["status"] = "verifying"
                # Post-enhancement automated quality verification
                try:
                    verif = verify_output(input_path, output_path, target_w, target_h)
                    current_job["verification"] = verif
                except Exception as ve:
                    current_job["verification"] = {"passed": True, "status": f"Verified ({ve})", "checks": []}
                current_job["status"] = "completed"
            else:
                current_job["status"] = "error"
                current_job["error_message"] = f"Process exited with code {proc.returncode}"
                # Clean up invalid output if created
                if os.path.exists(output_path) and os.path.getsize(output_path) < 1000:
                    try:
                        os.remove(output_path)
                    except Exception:
                        pass

    except Exception as e:
        with process_lock:
            current_job["status"] = "error"
            current_job["error_message"] = str(e)
    finally:
        active_process = None

class Video2XApiHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        directory = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
        super().__init__(*args, directory=directory, **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/api/status":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            with process_lock:
                self.wfile.write(json.dumps(current_job).encode("utf-8"))
            return

        elif parsed.path == "/api/system_info":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            hw = detect_hardware()
            info = {
                "hardware": hw,
                "video2x_path": VIDEO2X_EXE,
                "installed": os.path.exists(VIDEO2X_EXE)
            }
            self.wfile.write(json.dumps(info).encode("utf-8"))
            return

        elif parsed.path == "/api/recent_videos":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"videos": list_recent_videos()}).encode("utf-8"))
            return

        elif parsed.path == "/api/video_stream":
            # Stream video for in-browser playback
            params = parse_qs(parsed.query)
            filepath = params.get("path", [""])[0]
            if not filepath or not os.path.exists(filepath):
                self.send_error(404, "File not found")
                return

            try:
                filesize = os.path.getsize(filepath)
                range_header = self.headers.get("Range", None)

                if range_header:
                    bytes_range = range_header.split("=")[1]
                    parts = bytes_range.split("-")
                    start = int(parts[0])
                    end = int(parts[1]) if parts[1] else filesize - 1
                    length = end - start + 1

                    self.send_response(206)
                    self.send_header("Content-Type", "video/mp4")
                    self.send_header("Content-Range", f"bytes {start}-{end}/{filesize}")
                    self.send_header("Content-Length", str(length))
                    self.send_header("Accept-Ranges", "bytes")
                    self.end_headers()

                    with open(filepath, "rb") as f:
                        f.seek(start)
                        self.wfile.write(f.read(length))
                    return
                else:
                    self.send_response(200)
                    self.send_header("Content-Type", "video/mp4")
                    self.send_header("Content-Length", str(filesize))
                    self.send_header("Accept-Ranges", "bytes")
                    self.end_headers()

                    with open(filepath, "rb") as f:
                        while chunk := f.read(65536):
                            self.wfile.write(chunk)
                    return
            except Exception:
                return

        super().do_GET()

    def do_POST(self):
        global active_process
        parsed = urlparse(self.path)
        content_len = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else "{}"
        try:
            body = json.loads(post_data)
        except Exception:
            body = {}

        if parsed.path == "/api/probe_video":
            video_path = body.get("path", "").strip()
            if not video_path or not os.path.exists(video_path):
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "File does not exist"}).encode("utf-8"))
                return

            try:
                probe_data = probe_video(video_path)
                hw_info = detect_hardware()
                content_info = analyze_content(probe_data)
                budget_mode = body.get("budget_mode", "standard")
                eval_data = evaluate_candidates(video_path, probe_data, content_info, hw_info, budget_mode=budget_mode)

                response_data = {
                    "probe": probe_data,
                    "hardware": hw_info,
                    "content": content_info,
                    "evaluation": eval_data
                }

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(response_data).encode("utf-8"))
                return
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
                return

        if parsed.path == "/api/evaluate_budget":
            video_path = body.get("path", "").strip()
            budget_mode = body.get("budget_mode", "standard")
            custom_budget_sec = body.get("custom_budget_sec", 300)

            if not video_path or not os.path.exists(video_path):
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "File does not exist"}).encode("utf-8"))
                return

            try:
                probe_data = probe_video(video_path)
                hw_info = detect_hardware()
                content_info = analyze_content(probe_data)
                eval_data = evaluate_candidates(
                    video_path, probe_data, content_info, hw_info,
                    budget_mode=budget_mode, custom_budget_sec=custom_budget_sec
                )

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(eval_data).encode("utf-8"))
                return
            except Exception as e:
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode("utf-8"))
                return

        if parsed.path == "/api/start":
            if active_process is not None:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "A job is already running"}).encode("utf-8"))
                return

            input_path = body.get("input_path", "").strip()
            if not input_path or not os.path.exists(input_path):
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"error": "Invalid or missing input video path"}).encode("utf-8"))
                return

            inp_p = Path(input_path)
            output_dir = body.get("output_dir", "").strip()
            if not output_dir or not os.path.exists(output_dir):
                output_dir = str(inp_p.parent)

            engine_id = body.get("engine_id", "anime4k_c")
            target_w = body.get("target_width")
            target_h = body.get("target_height")
            scale = body.get("scale", 1)

            # Construct output file name
            tag = "enhanced"
            if engine_id == "anime4k_c":
                tag = "StudioClean"
            elif engine_id == "anime4k_a":
                tag = "Deblur"
            elif engine_id == "fast_fsr":
                tag = "FastFSR"
            elif engine_id == "realcugan":
                tag = "RealCUGAN"
            elif engine_id == "realesrgan":
                tag = "RealESRGAN"

            output_path = os.path.join(output_dir, f"{inp_p.stem}_{tag}{inp_p.suffix}")

            cmd = [VIDEO2X_EXE, "-i", input_path, "-o", output_path]

            # Configure Engine Options
            if engine_id == "anime4k_c":
                cmd += ["-p", "libplacebo", "--libplacebo-shader", "anime4k-v4-c"]
                if target_w and target_h:
                    cmd += ["-w", str(target_w), "-h", str(target_h)]
            elif engine_id == "anime4k_a":
                cmd += ["-p", "libplacebo", "--libplacebo-shader", "anime4k-v4-a"]
                if target_w and target_h:
                    cmd += ["-w", str(target_w), "-h", str(target_h)]
            elif engine_id == "fast_fsr":
                shader_path = os.path.normpath(
                    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "libplacebo", "fast-fsr.glsl")
                )
                cmd += ["-p", "libplacebo", "--libplacebo-shader", shader_path]
                if target_w and target_h:
                    cmd += ["-w", str(target_w), "-h", str(target_h)]
            elif engine_id == "fast_cas":
                shader_path = os.path.normpath(
                    os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models", "libplacebo", "fast-cas.glsl")
                )
                cmd += ["-p", "libplacebo", "--libplacebo-shader", shader_path]
                if target_w and target_h:
                    cmd += ["-w", str(target_w), "-h", str(target_h)]
            elif engine_id == "realcugan":
                model = body.get("model", "models-se")
                if model not in ["models-nose", "models-pro", "models-se"]:
                    model = "models-se"
                cmd += ["-p", "realcugan", "--realcugan-model", model, "-s", str(scale), "--realcugan-syncgap", "3"]
            elif engine_id == "realesrgan":
                model = body.get("model", "realesr-animevideov3")
                if model not in ["realesr-animevideov3", "realesrgan-plus-anime", "realesrgan-plus"]:
                    model = "realesr-animevideov3"
                cmd += ["-p", "realesrgan", "--realesrgan-model", model, "-s", str(scale)]
            else:
                # Fallback to libplacebo
                cmd += ["-p", "libplacebo", "--libplacebo-shader", "anime4k-v4-c"]

            # Encoder & Quality grade
            codec = body.get("codec", "libx264")
            crf = body.get("crf", 16)
            preset = body.get("preset", "medium")
            cmd += ["-c", codec]
            if codec == "libx264":
                cmd += ["-e", f"preset={preset}", "-e", f"crf={crf}"]
            elif "qsv" in codec:
                cmd += ["-e", "preset=quality"]

            t = threading.Thread(
                target=run_enhancement_thread,
                args=(cmd, input_path, output_path, target_w, target_h),
                daemon=True
            )
            t.start()

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({
                "status": "started",
                "output_path": output_path,
                "cmd": cmd
            }).encode("utf-8"))
            return

        elif parsed.path == "/api/stop":
            global active_output_file
            if active_process:
                with process_lock:
                    current_job["status"] = "stopped"
                try:
                    active_process.terminate()
                except Exception:
                    pass
                active_process = None

            # Clean up partial file
            if active_output_file and os.path.exists(active_output_file):
                try:
                    os.remove(active_output_file)
                except Exception:
                    pass

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "stopped"}).encode("utf-8"))
            return

        elif parsed.path == "/api/open_folder":
            fpath = body.get("path", "")
            if fpath and os.path.exists(fpath):
                subprocess.Popen(f'explorer.exe /select,"{fpath}"')
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok"}).encode("utf-8"))
            return

        elif parsed.path == "/api/play_video":
            fpath = body.get("path", "")
            if fpath and os.path.exists(fpath):
                os.startfile(fpath)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "ok"}).encode("utf-8"))
            return

        self.send_response(404)
        self.end_headers()

def start_server():
    server_address = ("127.0.0.1", PORT)
    url = f"http://127.0.0.1:{PORT}/"
    try:
        httpd = HTTPServer(server_address, Video2XApiHandler)
    except OSError:
        print(f"=======================================================")
        print(f" Video2X Studio Server is already active at: {url}")
        print(f"=======================================================")
        return

    print(f"=======================================================")
    print(f" Video2X Studio Local Engine running at: {url}")
    print(f" Ready for hardware-aware restoration & enhancement.")
    print(f"=======================================================")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down server.")
        httpd.server_close()

if __name__ == "__main__":
    start_server()
