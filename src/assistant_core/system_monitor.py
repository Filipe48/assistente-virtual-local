from __future__ import annotations

import ctypes
import ctypes.wintypes
import json
import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any


class _MemoryStatusEx(ctypes.Structure):
    _fields_ = [
        ("dwLength", ctypes.c_ulong),
        ("dwMemoryLoad", ctypes.c_ulong),
        ("ullTotalPhys", ctypes.c_ulonglong),
        ("ullAvailPhys", ctypes.c_ulonglong),
        ("ullTotalPageFile", ctypes.c_ulonglong),
        ("ullAvailPageFile", ctypes.c_ulonglong),
        ("ullTotalVirtual", ctypes.c_ulonglong),
        ("ullAvailVirtual", ctypes.c_ulonglong),
        ("sullAvailExtendedVirtual", ctypes.c_ulonglong),
    ]


class SystemMonitor:
    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root
        self._last_cpu_times = self._read_windows_cpu_times()
        self._counter_cache: dict[str, Any] = {}
        self._counter_cache_at = 0.0

    def snapshot(self) -> dict[str, Any]:
        notes: list[str] = []
        counters = self._read_windows_counters()
        return {
            "timestamp": time.time(),
            "cpu": self._cpu_snapshot(),
            "memory": self._memory_snapshot(),
            "disk": self._disk_snapshot(counters),
            "gpu": self._gpu_snapshot(counters, notes),
            "temperature": self._temperature_snapshot(counters, notes),
            "network": self._network_snapshot(counters),
            "notes": notes,
        }

    def _cpu_snapshot(self) -> dict[str, Any]:
        if os.name != "nt":
            return {"available": False, "percent": None, "source": "unsupported"}

        current = self._read_windows_cpu_times()
        previous = self._last_cpu_times
        self._last_cpu_times = current
        if current is None or previous is None:
            return {"available": False, "percent": None, "source": "warming_up"}

        idle_delta = current["idle"] - previous["idle"]
        total_delta = current["total"] - previous["total"]
        if total_delta <= 0:
            return {"available": True, "percent": 0.0, "source": "GetSystemTimes"}
        busy_delta = max(0, total_delta - idle_delta)
        return {
            "available": True,
            "percent": round(min(100.0, max(0.0, busy_delta * 100.0 / total_delta)), 1),
            "source": "GetSystemTimes",
        }

    def _read_windows_cpu_times(self) -> dict[str, int] | None:
        if os.name != "nt":
            return None
        idle_time = ctypes.wintypes.FILETIME()
        kernel_time = ctypes.wintypes.FILETIME()
        user_time = ctypes.wintypes.FILETIME()
        ok = ctypes.windll.kernel32.GetSystemTimes(
            ctypes.byref(idle_time),
            ctypes.byref(kernel_time),
            ctypes.byref(user_time),
        )
        if not ok:
            return None
        idle = self._filetime_to_int(idle_time)
        kernel = self._filetime_to_int(kernel_time)
        user = self._filetime_to_int(user_time)
        return {"idle": idle, "total": kernel + user}

    def _filetime_to_int(self, value: Any) -> int:
        return int(value.dwLowDateTime) | (int(value.dwHighDateTime) << 32)

    def _memory_snapshot(self) -> dict[str, Any]:
        if os.name != "nt":
            return {"available": False, "percent": None, "source": "unsupported"}

        status = _MemoryStatusEx()
        status.dwLength = ctypes.sizeof(_MemoryStatusEx)
        ok = ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status))
        if not ok:
            return {"available": False, "percent": None, "source": "GlobalMemoryStatusEx"}
        used = max(0, int(status.ullTotalPhys) - int(status.ullAvailPhys))
        total = int(status.ullTotalPhys)
        percent = round((used * 100.0 / total), 1) if total else 0.0
        return {
            "available": True,
            "percent": percent,
            "used_bytes": used,
            "available_bytes": int(status.ullAvailPhys),
            "total_bytes": total,
            "source": "GlobalMemoryStatusEx",
        }

    def _disk_snapshot(self, counters: dict[str, Any]) -> dict[str, Any]:
        try:
            usage = shutil.disk_usage(self.project_root.anchor or self.project_root)
        except OSError as exc:
            return {"available": False, "percent": None, "error": str(exc)}

        read_rate = self._float_or_none(counters.get("disk_read_bytes_per_sec"))
        write_rate = self._float_or_none(counters.get("disk_write_bytes_per_sec"))
        active_percent = self._float_or_none(counters.get("disk_active_percent"))
        return {
            "available": True,
            "path": self.project_root.anchor or str(self.project_root),
            "percent": round((usage.used * 100.0 / usage.total), 1) if usage.total else 0.0,
            "used_bytes": int(usage.used),
            "free_bytes": int(usage.free),
            "total_bytes": int(usage.total),
            "read_bytes_per_sec": read_rate,
            "write_bytes_per_sec": write_rate,
            "active_percent": active_percent,
        }

    def _network_snapshot(self, counters: dict[str, Any]) -> dict[str, Any]:
        rx = self._float_or_none(counters.get("network_recv_bytes_per_sec"))
        tx = self._float_or_none(counters.get("network_sent_bytes_per_sec"))
        return {
            "available": rx is not None or tx is not None,
            "received_bytes_per_sec": rx,
            "sent_bytes_per_sec": tx,
            "source": "Win32_PerfFormattedData_Tcpip_NetworkInterface" if rx is not None or tx is not None else "unavailable",
        }

    def _gpu_snapshot(self, counters: dict[str, Any], notes: list[str]) -> dict[str, Any]:
        percent = self._float_or_none(counters.get("gpu_percent"))
        name = str(counters.get("gpu_name") or "").strip()
        if percent is None:
            notes.append("Uso da GPU indisponivel: contador do Windows nao retornou dados.")
            return {"available": False, "percent": None, "name": name, "source": "GPU Engine"}
        return {
            "available": True,
            "percent": round(min(100.0, max(0.0, percent)), 1),
            "name": name,
            "source": "GPU Engine",
        }

    def _temperature_snapshot(self, counters: dict[str, Any], notes: list[str]) -> dict[str, Any]:
        celsius = self._float_or_none(counters.get("temperature_celsius"))
        max_celsius = self._float_or_none(counters.get("temperature_max_celsius"))
        if celsius is None:
            notes.append("Temperatura indisponivel: muitos notebooks nao expoem sensor por WMI.")
            return {"available": False, "celsius": None, "max_celsius": None, "source": "MSAcpi_ThermalZoneTemperature"}
        return {
            "available": True,
            "celsius": round(celsius, 1),
            "max_celsius": round(max_celsius if max_celsius is not None else celsius, 1),
            "source": "MSAcpi_ThermalZoneTemperature",
        }

    def _read_windows_counters(self) -> dict[str, Any]:
        if os.name != "nt":
            return {}

        now = time.monotonic()
        if self._counter_cache and now - self._counter_cache_at < 2.0:
            return dict(self._counter_cache)

        script = r"""
$ErrorActionPreference = 'SilentlyContinue'
$net = @(Get-CimInstance Win32_PerfFormattedData_Tcpip_NetworkInterface | Where-Object { $_.Name -notmatch 'Loopback|isatap|Teredo|Pseudo|Bluetooth' })
$disk = Get-CimInstance Win32_PerfFormattedData_PerfDisk_PhysicalDisk | Where-Object { $_.Name -eq '_Total' } | Select-Object -First 1
$gpuPercent = $null
try {
  $gpuSamples = @(Get-Counter '\GPU Engine(*)\Utilization Percentage' -ErrorAction Stop).CounterSamples
  if ($gpuSamples.Count -gt 0) {
    $gpuPercent = [math]::Min(100, [math]::Round([double](($gpuSamples | Measure-Object -Property CookedValue -Sum).Sum), 1))
  }
} catch {}
$videoNames = @(Get-CimInstance Win32_VideoController | Select-Object -First 3 -ExpandProperty Name)
$temps = @()
try {
  $thermal = @(Get-CimInstance -Namespace root/wmi -ClassName MSAcpi_ThermalZoneTemperature)
  $temps = @($thermal | ForEach-Object { [math]::Round(($_.CurrentTemperature / 10) - 273.15, 1) } | Where-Object { $_ -gt 0 -and $_ -lt 120 })
} catch {}
$tempAverage = $null
$tempMax = $null
if ($temps.Count -gt 0) {
  $tempAverage = [math]::Round([double](($temps | Measure-Object -Average).Average), 1)
  $tempMax = [math]::Round([double](($temps | Measure-Object -Maximum).Maximum), 1)
}
$diskRead = $null
$diskWrite = $null
$diskActive = $null
if ($disk) {
  $diskRead = [double]$disk.DiskReadBytesPersec
  $diskWrite = [double]$disk.DiskWriteBytesPersec
  $diskActive = [double]$disk.PercentDiskTime
}
[pscustomobject]@{
  network_recv_bytes_per_sec = [double](($net | Measure-Object -Property BytesReceivedPersec -Sum).Sum)
  network_sent_bytes_per_sec = [double](($net | Measure-Object -Property BytesSentPersec -Sum).Sum)
  disk_read_bytes_per_sec = $diskRead
  disk_write_bytes_per_sec = $diskWrite
  disk_active_percent = $diskActive
  gpu_percent = $gpuPercent
  gpu_name = ($videoNames -join ', ')
  temperature_celsius = $tempAverage
  temperature_max_celsius = $tempMax
} | ConvertTo-Json -Compress
"""
        try:
            completed = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
                capture_output=True,
                text=True,
                timeout=3,
            )
        except Exception:
            self._counter_cache = {}
            self._counter_cache_at = now
            return {}
        if completed.returncode != 0 or not completed.stdout.strip():
            self._counter_cache = {}
            self._counter_cache_at = now
            return {}
        try:
            payload = json.loads(completed.stdout.strip())
        except json.JSONDecodeError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        self._counter_cache = payload
        self._counter_cache_at = now
        return dict(payload)

    def _float_or_none(self, value: object) -> float | None:
        if value is None or value == "":
            return None
        try:
            return float(value)
        except (TypeError, ValueError):
            return None
