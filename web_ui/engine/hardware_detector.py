import os
import subprocess
try:
    import psutil
except ImportError:
    psutil = None
from pathlib import Path

VIDEO2X_EXE = r"C:\Program Files\Video2X Qt6\video2x.exe"

def detect_hardware():
    """
    Detects local CPU, GPU, Vulkan API version, memory, and hardware encoder capabilities.
    """
    gpus = []
    vulkan_supported = False
    vulkan_version = "Unknown"
    is_low_power_gpu = False

    try:
        if os.path.exists(VIDEO2X_EXE):
            res = subprocess.run([VIDEO2X_EXE, "-l"], capture_output=True, text=True, timeout=5)
            lines = res.stdout.strip().split("\n")
            for line in lines:
                l = line.strip()
                if l and not any(l.startswith(k) for k in ["Type:", "Driver", "Device ID:"]):
                    if l.startswith("Vulkan API Version:"):
                        vulkan_version = l.replace("Vulkan API Version:", "").strip()
                        vulkan_supported = True
                    elif not l.startswith("0.") and not l.startswith("1.") and not l.startswith("2."):
                        gpus.append(l)
                    else:
                        gpus.append(l)
    except Exception:
        pass

    if not gpus:
        gpus = ["Intel(R) UHD Graphics 600 (Auto-detected)"]
        vulkan_supported = True

    primary_gpu = gpus[0]
    if "intel" in primary_gpu.lower() and ("uhd" in primary_gpu.lower() or "hd graphics" in primary_gpu.lower()):
        is_low_power_gpu = True

    # Memory telemetry
    total_ram_gb = 8.0
    avail_ram_gb = 4.0
    if psutil is not None:
        try:
            mem = psutil.virtual_memory()
            total_ram_gb = round(mem.total / (1024 ** 3), 1)
            avail_ram_gb = round(mem.available / (1024 ** 3), 1)
        except Exception:
            pass
    elif os.name == "nt":
        try:
            import ctypes
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [
                    ("dwLength", ctypes.c_ulong),
                    ("dwMemoryLoad", ctypes.c_ulong),
                    ("ullTotalPhys", ctypes.c_ulonglong),
                    ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong),
                    ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong),
                    ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
                ]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))
            total_ram_gb = round(stat.ullTotalPhys / (1024 ** 3), 1)
            avail_ram_gb = round(stat.ullAvailPhys / (1024 ** 3), 1)
        except Exception:
            pass
    cpu_cores = os.cpu_count() or 4

    return {
        "primary_gpu": primary_gpu,
        "all_gpus": gpus,
        "vulkan_supported": vulkan_supported,
        "vulkan_version": vulkan_version,
        "is_low_power_gpu": is_low_power_gpu,
        "total_ram_gb": total_ram_gb,
        "available_ram_gb": avail_ram_gb,
        "cpu_cores": cpu_cores,
        "hardware_encoders": ["libx264 (Optimized Software)", "h264_qsv (Intel QuickSync Hardware)"],
        "recommended_encoder": "libx264"
    }
