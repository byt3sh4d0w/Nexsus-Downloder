
import socket
import time
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from ipaddress import IPv4Address
from pathlib import Path
import sys
from typing import Callable, Optional
import psutil

PROBE_HOSTS = ("www.gstatic.com", "www.cloudflare.com")
PROBE_TIMEOUT = 2.0
PROBE_GRACE_SECONDS = 20

def is_combinable(name: str) -> bool:
    """True for adapters eligible for multi-network download aggregation.
    Bluetooth tethering is excluded: too slow/high-latency to usefully add
    to a combined download, and stalls the whole batch when it lags."""
    return "bluetooth" not in (name or "").lower()


def attribute_rates(reports, http_total):
    """Sum per-adapter rates over every running multi-adapter job.

    -> ({ip: bytes/s}, unattributed bytes/s). Unattributed is HTTP traffic no adapter report
    accounts for (single-connection jobs); it is never spread across adapters."""
    per_ip = {}
    for rep in reports:
        for ip, r in (rep or {}).items():
            per_ip[ip] = per_ip.get(ip, 0.0) + float((r or {}).get("rate") or 0.0)
    return per_ip, max(0.0, float(http_total or 0.0) - sum(per_ip.values()))


VIRTUAL_HINTS = ("vethernet", "vmware", "virtualbox", "vbox", "hyper-v", "docker", "wsl", "tap-", "tap ", "tun", "wireguard",
                 "tailscale", "zerotier", "vpn", "openvpn", "nordlynx", "loopback", "virtual", "veth", "br-")


def is_virtual(name: str) -> bool:
    """Name-based guess: VM/container/VPN adapters are online but usually share the physical uplink, so they are not
    auto-selected as extra bandwidth. The user can still enable them by hand."""
    n = (name or "").lower()
    return any(h in n for h in VIRTUAL_HINTS)


# MAC prefixes assigned to hypervisors (VirtualBox incl. its Host-Only adapter 0A:00:27, VMware, Hyper-V/WSL, Parallels, QEMU).
# An adapter carrying one is virtual whatever Windows named it ("Ethernet 7"). Adapters without MAC metadata are not matched.
VM_MAC_PREFIXES = ("08:00:27", "0a:00:27", "00:50:56", "00:0c:29", "00:05:69", "00:1c:14", "00:15:5d", "00:1c:42", "52:54:00")


def has_vm_mac(addrs):
    """True when one of the interface's psutil addresses is a hypervisor-assigned MAC."""
    for a in addrs or []:
        if getattr(a, "family", None) == psutil.AF_LINK and isinstance(a.address, str):
            if a.address.lower().replace("-", ":").startswith(VM_MAC_PREFIXES):
                return True
    return False


@dataclass
class NetworkInfo:
    name: str
    ifname: str
    ip: str = ""
    link_mbps: float = 0.0
    internet: str = "UNKNOWN"
    latency_ms: Optional[float] = None
    speed_bps: float = 0.0
    enabled: bool = True
    state: str = "ACTIVE"
    virtual: bool = False
    connected: bool = True
    diagnostic_only: bool = False
    probe_valid_until: float = 0.0

    @property
    def recently_online(self):
        return time.perf_counter() < self.probe_valid_until

    @property
    def visible_by_default(self):
        return (self.connected and self.state != "DISCONNECTED" and not self.diagnostic_only
                and (not self.virtual or self.enabled))


def _usable_ipv4(addresses):
    for address in addresses:
        if address.family != socket.AF_INET:
            continue
        try:
            ip = IPv4Address(address.address)
        except ValueError:
            continue
        if not (ip.is_loopback or ip.is_link_local or ip.is_unspecified or ip.is_multicast):
            return str(ip)
    return ""


@dataclass(frozen=True)
class _LinuxLink:
    carrier: str = ""
    operstate: str = ""
    physical: bool = False
    virtual: bool = False
    bridge: bool = False
    wireless: bool = False


def _linux_link(ifname):
    if sys.platform != "linux" or Path(ifname).name != ifname:
        return _LinuxLink()
    path = Path("/sys/class/net") / ifname

    def read(entry):
        try:
            return (path / entry).read_text().strip()
        except OSError:
            return ""

    return _LinuxLink(read("carrier"), read("operstate"), (path / "device").exists(),
                      path.exists() and "virtual" in path.resolve().parts, (path / "bridge").is_dir(),
                      (path / "wireless").is_dir() or (path / "phy80211").exists())

class NetworkMonitor:
    def __init__(self, callback: Optional[Callable] = None,
                 interface_types: Optional[Callable[[], dict[str, str]]] = None):
        self.callback = callback
        self._interface_types = interface_types
        self.running = False
        self.thread = None
        self.enabled = {}
        self._enabled_lock = threading.Lock()
        self.interval = 5
        self._wake = threading.Event()
        self._traffic_prev = {}
        self._traffic_time = None
        self._probe_success = {}

    def _classify(self, name):
        n = name.lower()
        if "bluetooth" in n or "pan" in n:
            return "Bluetooth PAN"
        if "wi-fi" in n or "wifi" in n or "wlan" in n:
            return "Wi-Fi"
        if "ethernet" in n or "usb" in n or "rndis" in n:
            return name
        return name

    def snapshot(self, include_all=False):
        stats = psutil.net_if_stats()
        addrs = psutil.net_if_addrs()
        types = self._interface_types() if self._interface_types else {}
        out = []
        names = dict.fromkeys([*stats, *addrs]) if include_all else stats
        for ifname in names:
            st = stats.get(ifname)
            addresses = addrs.get(ifname, ())
            flags = set((getattr(st, "flags", "") or "").lower().split(","))
            link = _linux_link(ifname)
            hardware_type = types.get(ifname, "Unknown")
            ipv4 = _usable_ipv4(addresses)
            loopback = hardware_type == "Loopback" or "loopback" in flags or any(
                a.family == socket.AF_INET and a.address.startswith("127.") for a in addresses
            )
            tunnel = hardware_type in {"Ppp", "Slip"} or bool(flags & {"pointopoint", "point-to-point"})
            host_virtual = link.virtual or hardware_type == "Virtual"
            diagnostic_only = loopback or has_vm_mac(addresses) or link.bridge or (host_virtual and not tunnel)
            known_physical = link.physical or hardware_type in {"Wifi", "Ethernet"}
            virtual = diagnostic_only or tunnel or (not known_physical and is_virtual(ifname))
            connected = bool(st and st.isup and ipv4 and link.carrier != "0"
                             and link.operstate not in {"down", "lowerlayerdown", "dormant", "notpresent"})
            if not include_all and (not connected or diagnostic_only):
                continue
            is_enabled = False
            if connected and not diagnostic_only:
                with self._enabled_lock:
                    is_enabled = self.enabled.setdefault(ifname, not virtual)
            display_ip = ipv4 or next((a.address for a in addresses if a.family == socket.AF_INET),
                                     next((a.address for a in addresses if a.family == socket.AF_INET6), ""))
            out.append(NetworkInfo(
                name="Wi-Fi" if link.wireless or hardware_type == "Wifi" else self._classify(ifname),
                ifname=ifname, ip=display_ip,
                link_mbps=max(0.0, float(getattr(st, "speed", 0) or 0)),
                enabled=is_enabled, virtual=virtual, connected=connected and not loopback,
                diagnostic_only=diagnostic_only,
                state="DIAGNOSTIC" if diagnostic_only else "ACTIVE" if connected else "DISCONNECTED",
            ))
        return out

    def test_one(self, info: NetworkInfo):
        if not info.connected or info.diagnostic_only:
            info.internet = "UNKNOWN"
            return info
        if not info.enabled:
            info.internet = "DISABLED"
            info.state = "DISABLED"
            return info
        key = (info.ifname, info.ip)
        for host in PROBE_HOSTS:
            start = time.perf_counter()
            try:
                with socket.create_connection((host, 443), timeout=PROBE_TIMEOUT, source_address=(info.ip, 0)):
                    now = time.perf_counter()
            except OSError:
                continue
            self._probe_success[key] = now
            info.latency_ms = (now - start) * 1000
            info.internet = "ONLINE"
            return info
        info.internet = "UNVERIFIED"
        last = self._probe_success.get(key)
        info.probe_valid_until = last + PROBE_GRACE_SECONDS if last is not None else 0.0
        return info

    def test_all(self):
        now = time.perf_counter()
        counters = psutil.net_io_counters(pernic=True) or {}
        previous = self._traffic_prev
        previous_time = self._traffic_time
        dt = (now - previous_time) if previous_time is not None else 0.0

        infos = self.snapshot(include_all=True)
        active = [info for info in infos if info.connected and info.enabled and not info.diagnostic_only]
        eligible_keys = {(info.ifname, info.ip) for info in active}
        self._probe_success = {key: stamp for key, stamp in self._probe_success.items() if key in eligible_keys}
        for i in infos:
            # bytes_recv is the receive/download traffic seen by this interface.
            # This is interface traffic, so it also reflects downloads performed
            # by Nexus when that interface carries the connection.
            current = counters.get(i.ifname)
            if current is not None and previous_time is not None and dt > 0:
                old = previous.get(i.ifname)
                if old is not None:
                    delta = max(0, int(current.bytes_recv) - int(old.bytes_recv))
                    i.speed_bps = delta / dt
        for info in infos:
            if not info.enabled:
                self.test_one(info)
        if active:
            with ThreadPoolExecutor(max_workers=min(8, len(active))) as pool:
                list(pool.map(self.test_one, active))

        self._traffic_prev = {k: v for k, v in counters.items()}
        self._traffic_time = now
        if self.callback:
            self.callback(infos)
        return infos

    def start(self, interval=5):
        if self.running:
            return
        self.interval = interval
        self.running = True
        def loop():
            while self.running:
                try:
                    self.test_all()
                except Exception:
                    pass
                self._wake.wait(self.interval)
                self._wake.clear()
        self.thread = threading.Thread(target=loop, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        self._wake.set()

    def refresh_now(self):
        self._wake.set()

    def set_enabled(self, ifname, value):
        with self._enabled_lock:
            self.enabled[ifname] = bool(value)

    def is_enabled(self, ifname, default=True):
        with self._enabled_lock:
            return self.enabled.get(ifname, default)
