"""Virtual / host-only adapters are identified by their MAC address (interface metadata), not only by name.
Regression: a VirtualBox Host-Only adapter that Windows names "Ethernet 7" was listed, enabled and probed ("No Internet")."""
import collections, os, socket, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import psutil
from core.network_monitor import NetworkInfo, NetworkMonitor, _LinuxLink, has_vm_mac

St = collections.namedtuple("St", "isup speed")
Ad = collections.namedtuple("Ad", "family address")


def snapshot(adapters):
    """adapters: {name: (ip, mac or None, mbps)} -> {ifname: NetworkInfo} from NetworkMonitor.snapshot()."""
    stats = {n: St(True, mbps) for n, (_, _, mbps) in adapters.items()}
    addrs = {n: [Ad(socket.AF_INET, ip)] + ([Ad(psutil.AF_LINK, mac)] if mac else []) for n, (ip, mac, _) in adapters.items()}
    with mock.patch("core.network_monitor.psutil.net_if_stats", return_value=stats), \
         mock.patch("core.network_monitor.psutil.net_if_addrs", return_value=addrs):
        mon = NetworkMonitor()
        return {i.ifname: i for i in mon.snapshot()}, mon


PHYSICAL = {
    "Ethernet 2": ("192.168.1.20", "3C-52-82-AA-BB-01", 1000),
    "Wi-Fi": ("192.168.1.21", "A4:C3:F0:11:22:33", 300),
    "Ethernet 3": ("192.168.42.129", "A2-9E-3B-11-22-33", 480),       # Android USB tethering (RNDIS, random locally-administered MAC)
}


class VirtualAdapterExclusion(unittest.TestCase):
    def test_virtualbox_host_only_named_ethernet_7_is_hidden(self):
        rows, mon = snapshot({**PHYSICAL, "Ethernet 7": ("192.168.56.1", "0A-00-27-00-00-07", 1000)})
        self.assertNotIn("Ethernet 7", rows)
        self.assertNotIn("Ethernet 7", mon.enabled, "a hidden adapter is never registered or probed")

    def test_other_hypervisor_macs_are_hidden_in_either_separator_style(self):
        for mac in ("00:50:56:C0:00:08", "00-0C-29-12-34-56", "00-15-5D-AB-CD-EF", "08:00:27:5e:aa:01", "00:1C:42:00:00:08", "52:54:00:12:34:56"):
            rows, _ = snapshot({"Ethernet 9": ("10.1.1.1", mac, 1000)})
            self.assertEqual(rows, {}, mac)

    def test_physical_ethernet_wifi_and_usb_tethering_are_preserved_and_enabled(self):
        rows, _ = snapshot({**PHYSICAL, "Ethernet 7": ("192.168.56.1", "0A-00-27-00-00-07", 1000)})
        self.assertEqual(sorted(rows), ["Ethernet 2", "Ethernet 3", "Wi-Fi"])
        self.assertTrue(all(r.enabled and not r.virtual for r in rows.values()))
        self.assertEqual(rows["Ethernet 3"].ip, "192.168.42.129")

    def test_unclassifiable_adapters_are_not_blindly_hidden(self):
        rows, _ = snapshot({"Ethernet 5": ("10.9.9.9", None, 1000),                    # no MAC metadata at all
                            "Tailscale": ("100.64.0.2", None, 100),                    # VPN tunnel: name hint only
                            "VirtualBox Host-Only Network": ("192.168.56.1", "3C-52-82-00-00-09", 1000)})   # name says virtual, MAC does not
        self.assertEqual(sorted(rows), ["Ethernet 5", "Tailscale", "VirtualBox Host-Only Network"])
        self.assertEqual((rows["Ethernet 5"].enabled, rows["Ethernet 5"].virtual), (True, False))
        self.assertEqual((rows["Tailscale"].enabled, rows["Tailscale"].virtual), (False, True))   # unchanged: listed, off by default

    def test_has_vm_mac_handles_missing_and_bad_data(self):
        self.assertFalse(has_vm_mac(None)); self.assertFalse(has_vm_mac([])); self.assertFalse(has_vm_mac([Ad(socket.AF_INET, "0A-00-27-00-00-07")]))
        self.assertFalse(has_vm_mac([Ad(psutil.AF_LINK, "")])); self.assertFalse(has_vm_mac([Ad(psutil.AF_LINK, None)]))


class ConnectedAdapterDiscovery(unittest.TestCase):
    def test_native_interface_type_identifies_wifi_and_virtual_adapters(self):
        monitor = NetworkMonitor(interface_types=lambda: {"wlan0": "Wifi", "Ethernet 12": "Virtual"})
        adapters = {"wlan0": (St(True, 300), "192.168.1.12"), "Ethernet 12": (St(True, 1000), "10.1.1.10")}
        with mock.patch("core.network_monitor.psutil.net_if_stats", return_value={n: v[0] for n, v in adapters.items()}), \
             mock.patch("core.network_monitor.psutil.net_if_addrs",
                        return_value={n: [Ad(socket.AF_INET, v[1])] for n, v in adapters.items()}), \
             mock.patch("core.network_monitor._linux_link", return_value=_LinuxLink()):
            rows = {i.ifname: i for i in monitor.snapshot(include_all=True)}
        self.assertEqual(rows["wlan0"].name, "Wi-Fi")
        self.assertTrue(rows["wlan0"].visible_by_default)
        self.assertTrue(rows["Ethernet 12"].diagnostic_only)
        self.assertFalse(rows["Ethernet 12"].enabled)

    def test_link_metadata_filters_disconnected_and_virtual_without_using_names_alone(self):
        Stats = collections.namedtuple("Stats", "isup speed flags")
        stats = {
            "docker-labeled-wifi": Stats(True, 300, "up,running,broadcast"),
            "rndis0": Stats(True, 0, "up,running,broadcast"),
            "ethernet0": Stats(True, 1000, "up,running,broadcast"),
            "unplugged": Stats(True, 1000, "up,broadcast"),
            "bridge7": Stats(True, 1000, "up,running,broadcast"),
            "local": Stats(True, 0, "up,loopback,running"),
            "inactive-tunnel": Stats(False, 0, "pointopoint"),
            "no-address": Stats(True, 1000, "up,running"),
        }
        links = {
            "docker-labeled-wifi": _LinuxLink("1", "up", physical=True, wireless=True),
            "rndis0": _LinuxLink("1", "up", physical=True),
            "ethernet0": _LinuxLink("1", "up", physical=True),
            "unplugged": _LinuxLink("0", "down", physical=True),
            "bridge7": _LinuxLink("1", "up", virtual=True, bridge=True),
        }
        addrs = {name: [Ad(socket.AF_INET, f"192.168.1.{n}")] for n, name in enumerate(stats, 10) if name != "no-address"}
        addrs["local"] = [Ad(socket.AF_INET, "127.0.0.1")]
        addrs["rndis0"] = [Ad(socket.AF_INET, "169.254.1.3"), Ad(socket.AF_INET, "192.168.42.129"),
                           Ad(psutil.AF_LINK, "a2:9e:3b:11:22:33")]
        monitor = NetworkMonitor()
        with mock.patch("core.network_monitor.psutil.net_if_stats", return_value=stats), \
             mock.patch("core.network_monitor.psutil.net_if_addrs", return_value=addrs), \
             mock.patch("core.network_monitor._linux_link", side_effect=lambda n: links.get(n, _LinuxLink())):
            rows = {info.ifname: info for info in monitor.snapshot(include_all=True)}
            self.assertEqual(set(rows), set(stats))
            self.assertEqual({n for n, info in rows.items() if info.visible_by_default},
                             {"docker-labeled-wifi", "rndis0", "ethernet0"})
            self.assertEqual(rows["docker-labeled-wifi"].name, "Wi-Fi")
            self.assertEqual(rows["rndis0"].ip, "192.168.42.129")
            monitor.set_enabled("rndis0", False)
            links["rndis0"] = _LinuxLink("0", "down", physical=True)
            self.assertFalse(next(info for info in monitor.snapshot(include_all=True) if info.ifname == "rndis0").visible_by_default)
            links["rndis0"] = _LinuxLink("1", "up", physical=True)
            restored = next(info for info in monitor.snapshot(include_all=True) if info.ifname == "rndis0")
            self.assertTrue(restored.visible_by_default)
            self.assertFalse(restored.enabled)

    def test_alternate_probe_recovers_and_temporary_failures_keep_link_and_counters(self):
        monitor = NetworkMonitor()
        def adapter():
            return NetworkInfo("Wi-Fi", "wlan0", "192.168.1.5", speed_bps=1000)

        with mock.patch("core.network_monitor.socket.create_connection", side_effect=[TimeoutError(), mock.MagicMock()]) as probe:
            self.assertEqual(monitor.test_one(adapter()).internet, "ONLINE")
            self.assertEqual(probe.call_count, 2)
            self.assertTrue(all(call.kwargs["source_address"] == ("192.168.1.5", 0) for call in probe.call_args_list))
        with mock.patch("core.network_monitor.socket.create_connection", side_effect=TimeoutError):
            row = monitor.test_one(adapter())
        self.assertEqual((row.internet, row.state, row.speed_bps), ("UNVERIFIED", "ACTIVE", 1000))
        self.assertTrue(row.visible_by_default and row.recently_online)
        with mock.patch("core.network_monitor.time.perf_counter", return_value=row.probe_valid_until + 1):
            self.assertFalse(row.recently_online, "eligibility expires even before the next scan")
        with mock.patch("core.network_monitor.socket.create_connection", side_effect=TimeoutError), \
             mock.patch("core.network_monitor.time.perf_counter", return_value=max(monitor._probe_success.values()) + 21):
            self.assertFalse(monitor.test_one(adapter()).recently_online)


if __name__ == "__main__":
    unittest.main()
