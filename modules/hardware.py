import platform
import threading
import time

GIB = 1024 ** 3


def optional(fn):
    # Un singolo sensore guasto non deve invalidare le altre letture.
    try:
        return fn()
    except Exception:
        return None


def cpu_name():
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                        r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
        return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()


def wmi_values(sensors):
    cpu, ram = [], []
    for sensor in sensors:
        path = sensor.Identifier.lower().strip("/").split("/")
        value = optional(lambda: float(sensor.Value))
        if value is None or not -50 <= value <= 150:
            continue
        if path[0] in ("amdcpu", "intelcpu", "cpu"):
            cpu.append(value)
        elif path[0] in ("ram", "memory", "dimm", "dram", "spd") or (
                path[0] not in ("gpu-nvidia", "gpu-amd", "gpu-intel")
                and "dimm" in sensor.Name.lower()):
            ram.append(value)
    return tuple(round(max(values), 1) if values else None for values in (cpu, ram))


def temperature():
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    try:
        service = win32com.client.GetObject(r"winmgmts:\\.\root\LibreHardwareMonitor")
        return wmi_values(service.ExecQuery(
            "SELECT Identifier,Name,Value FROM Sensor WHERE SensorType='Temperature'"))
    finally:
        pythoncom.CoUninitialize()


def afterburner_cpu():
    import ctypes
    import mmap
    import struct
    from ctypes import wintypes

    # Apri solo una mappa esistente. Mantieni il riferimento fino alla fine
    # della lettura per evitare di creare una mappa se Afterburner si chiude.
    kernel = ctypes.WinDLL("kernel32")
    kernel.OpenFileMappingW.restype = wintypes.HANDLE
    kernel.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    name = "MAHMSharedMemory"
    handle = kernel.OpenFileMappingW(4, False, name)
    if not handle:
        return None
    try:
        with mmap.mmap(-1, 32, tagname=name, access=mmap.ACCESS_READ) as header:
            signature, version, offset, count, size, stamp = struct.unpack_from("<4s5I", header)
        if (signature != b"MHAM" or version != 0x20000 or offset != 32
                or size != 1324 or not 1 <= count <= 4096 or abs(time.time()-stamp) > 30):
            return None
        with mmap.mmap(-1, offset + count*size, tagname=name, access=mmap.ACCESS_READ) as data:
            return cpu_from_entries(data, offset, count, size)
    finally:
        kernel.CloseHandle(handle)


def cpu_from_entries(data, offset, count, size):
    import struct
    # SDK MAHM v2: cinque campi di testo da 260 byte precedono i valori.
    cores = []
    for index in range(count):
        value, device, source = struct.unpack_from("<f12xII", data, offset + index*size + 1300)
        if source == 0x80 and -50 <= value <= 150:
            if device == 0xffffffff:
                return round(value, 1)
            cores.append(value)
    return round(max(cores), 1) if cores else None


class GPU:
    def __init__(self):
        self.api = self.handle = None
        optional(self.connect)

    def connect(self):
        import pynvml
        pynvml.nvmlInit()
        self.api = pynvml
        self.handle = pynvml.nvmlDeviceGetHandleByIndex(0)

    def read(self):
        n, h = self.api, self.handle
        if h is None:
            return {}
        mem = optional(lambda: n.nvmlDeviceGetMemoryInfo(h))
        name = optional(lambda: n.nvmlDeviceGetName(h))
        return dict(gpuName=name.decode(errors="replace") if isinstance(name, bytes) else name,
                    gpu=optional(lambda: n.nvmlDeviceGetUtilizationRates(h).gpu),
                    gpuTemp=optional(lambda: n.nvmlDeviceGetTemperature(h, n.NVML_TEMPERATURE_GPU)),
                    watts=optional(lambda: round(n.nvmlDeviceGetPowerUsage(h) / 1000)),
                    vram=optional(lambda: round(mem.used / GIB, 1)),
                    vramTotal=optional(lambda: round(mem.total / GIB, 1)))

    def close(self):
        if self.api:
            optional(self.api.nvmlShutdown)
            self.api = self.handle = None


def rates(previous, current, seconds):
    if not previous or not current or seconds <= 0:
        return None, None
    return tuple(round((b-a) / seconds / 1024, 1) if b >= a else None
                 for a, b in zip(previous, current))


class Hardware:
    def __init__(self, interface, metrics=None, gpu=None):
        if metrics is None:
            import psutil as metrics
        self.metrics = metrics
        self.interface = interface
        self.gpu = gpu or GPU()
        self.name = optional(cpu_name) or platform.processor()
        self.previous = self.last = None
        self.lock = threading.Lock()

    def counters(self):
        n = self.metrics.net_io_counters(pernic=True)[self.interface]
        return n.bytes_recv, n.bytes_sent

    def snapshot(self, interval, wmi=False):
        with self.lock:
            now = time.monotonic()
            elapsed = now - self.last if self.last is not None else 0
            if self.last is not None and elapsed < interval:
                return self.cache
            p = self.metrics
            current = optional(self.counters)
            down, up = rates(self.previous if elapsed < interval * 3 else None, current, elapsed)
            self.previous = current
            # Delta globale indipendente dal thread Waitress che serve la richiesta.
            times = optional(p.cpu_times)
            cpu = None
            if times and getattr(self, "times", None) and elapsed < interval * 3:
                delta = [getattr(times,k) - getattr(self.times,k) for k in ("user","system","idle")]
                if sum(delta) > 0 and min(delta) >= 0:
                    cpu = round(100 * sum(delta[:2]) / sum(delta))
            self.times = times
            ram = optional(p.virtual_memory)
            disk = optional(lambda: p.disk_usage("C:/"))
            cpu_temp, ram_temp = (optional(temperature) if wmi else None) or (None, None)
            if cpu_temp is None:
                cpu_temp = optional(afterburner_cpu)
            self.cache = dict(cpuName=self.name, cpu=cpu,
                ghz=optional(lambda: round(p.cpu_freq().current / 1000, 2) or None),
                cpuTemp=cpu_temp, ramTemp=ram_temp,
                ram=optional(lambda: round(ram.percent)),
                ramUsed=optional(lambda: round((ram.total-ram.available) / GIB, 1)),
                ramTotal=optional(lambda: round(ram.total / GIB, 1)),
                diskUsed=optional(lambda: round(disk.used / GIB, 1)),
                diskFree=optional(lambda: round(disk.free / GIB, 1)),
                disk=optional(lambda: round(disk.percent)),
                down=down, up=up, **self.gpu.read())
            self.last = now
            return self.cache
