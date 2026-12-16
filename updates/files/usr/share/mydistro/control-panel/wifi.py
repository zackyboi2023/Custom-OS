"""The Wi-Fi page. Talks to NetworkManager, the same service the taskbar icon
uses, so both always agree."""
import getpass

import gi
gi.require_version("NM", "1.0")
from gi.repository import GLib, Gtk, NM  # noqa: E402

from nameservers import DnsCard  # noqa: E402
from widgets import card, label, row  # noqa: E402

STATE = NM.ActiveConnectionState
SECURITY = getattr(NM, "80211ApSecurityFlags")
PRIVACY = getattr(NM, "80211ApFlags").PRIVACY


class Network:
    """One network name. A house may have several access points sharing it."""
    def __init__(self, point):
        self.point = point              # the strongest one
        self.name = NM.utils_ssid_to_utf8(point.get_ssid().get_data())
        flags = point.get_wpa_flags() | point.get_rsn_flags()
        self.work = bool(flags & SECURITY.KEY_MGMT_802_1X)
        self.password = bool(flags & (SECURITY.KEY_MGMT_PSK | SECURITY.KEY_MGMT_SAE))
        self.old = not flags and bool(point.get_flags() & PRIVACY)      # WEP
        self.locked = self.work or self.password or self.old


class WifiPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.client = self.device = None
        self.asking = ""        # network whose password box is open
        self.trying = ""        # network being connected to
        self.added = None       # the saved connection made for it, if new
        self.messages = {}      # network -> what went wrong
        self.shown = None       # what the list looked like when last drawn

        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.switch.connect("state-set", self.turn)
        self.title = label("", "cp-heading")
        self.detail = label("", "dim-label", wrap=True)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        words.pack_start(self.title, False, False, 0)
        words.pack_start(self.detail, False, False, 0)
        self.icon = Gtk.Image(pixel_size=48)
        self.pack_start(card(row(self.icon, words, self.switch)), False, False, 0)
        self.dns = DnsCard()
        self.pack_start(self.dns, False, False, 0)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.pack_start(self.list, False, False, 0)

        try:
            self.client = NM.Client.new(None)
        except GLib.Error:
            pass
        self.connect("map", lambda _: self.scan())
        GLib.timeout_add_seconds(2, self.follow)
        GLib.timeout_add_seconds(12, self.scan)
        self.show_all_parts()

    # --- Finding networks ---

    def scan(self):
        if self.device and self.get_mapped() and self.client.wireless_get_enabled():
            # Fails harmlessly if it only just looked
            self.device.request_scan_async(None, lambda device, result: None)
        self.show_all_parts()
        return True

    def follow(self):
        if self.get_mapped() and not self.asking:
            self.show_all_parts()
        return True

    def networks(self):
        found = {}
        for point in self.device.get_access_points():
            if not point.get_ssid():
                continue        # hidden
            network = Network(point)
            if network.name and (network.name not in found
                                 or point.get_strength() > found[network.name].point.get_strength()):
                found[network.name] = network
        current = self.current()
        return sorted(found.values(), key=lambda n: (n.name != current, -n.point.get_strength()))

    def current(self):
        """The network in use or being joined."""
        active = self.device.get_active_connection() if self.device else None
        if not active or not active.get_connection():
            return ""
        wireless = active.get_connection().get_setting_wireless()
        ssid = wireless.get_ssid() if wireless else None
        return NM.utils_ssid_to_utf8(ssid.get_data()) if ssid else ""

    def saved(self, network):
        # NetworkManager has filter_connections() for this, but it crashes from Python
        for connection in self.client.get_connections():
            wireless = connection.get_setting_wireless()
            ssid = wireless.get_ssid() if wireless else None
            if (ssid and NM.utils_ssid_to_utf8(ssid.get_data()) == network.name
                    and bool(connection.get_setting_wireless_security()) == network.locked):
                return connection
        return None

    # --- Showing them ---

    def show_all_parts(self):
        running = self.client is not None and self.client.get_nm_running()
        self.device = next((d for d in self.client.get_devices() if isinstance(d, NM.DeviceWifi)), None) \
            if running else None
        on = running and self.client.wireless_get_enabled()
        self.switch.handler_block_by_func(self.turn)
        self.switch.set_state(on)
        self.switch.handler_unblock_by_func(self.turn)
        self.switch.set_visible(bool(self.device))
        current = self.current()
        active = self.device.get_active_connection() if self.device else None
        joined = bool(active) and active.get_state() == STATE.ACTIVATED
        if not self.device:
            look = ("network-wireless-offline", "No Wi-Fi found on this computer",
                    "Either it has none, or its Wi-Fi chip needs a driver. To get online now, plug in a network cable, "
                    "or connect a phone by USB and turn on USB tethering. Then check the Updates page.")
        elif not on:
            look = ("network-wireless-offline", "Wi-Fi is off",
                    "Turn it on here. If it stays off, check for a Wi-Fi key or switch on the computer.")
        elif joined:
            online = self.client.get_connectivity()
            look = ("network-wireless", f"Connected to {current}",
                    "This network wants you to sign in. Open a web page to continue."
                    if online == NM.ConnectivityState.PORTAL else
                    "But the network has no internet right now."
                    if online in (NM.ConnectivityState.LIMITED, NM.ConnectivityState.NONE) else "")
        elif self.trying or current:
            look = ("network-wireless", f"Connecting to {self.trying or current}…", "")
        else:
            look = ("network-wireless", "Not connected", "Pick a network below.")
        self.icon.set_from_icon_name(look[0], Gtk.IconSize.DIALOG)
        self.title.set_text(look[1])
        self.detail.set_text(look[2])
        self.detail.set_visible(bool(look[2]))

        self.dns.show_for(self.client, self.device if joined else None)
        networks = self.networks() if on and self.device else []
        self.draw_list(networks, current, joined, on)

    def draw_list(self, networks, current, joined, on):
        # Only redraw when something changed, and never while a password is being typed
        looks = (on, current, joined, self.trying, self.asking, tuple(self.messages.items()),
                 None if self.asking else [(n.name, n.point.get_strength() // 25, bool(self.saved(n)))
                                           for n in networks])
        if looks == self.shown:
            return
        self.shown = looks
        for child in self.list.get_children():
            child.destroy()
        if on and self.device:
            for network in networks:
                self.list.pack_start(self.line(network, network.name == current and joined), False, False, 0)
            if not networks:
                self.list.pack_start(label("Looking for networks…", "dim-label"), False, False, 0)
            self.list.show_all()

    def line(self, network, joined):
        strength = network.point.get_strength()
        level = ("excellent" if strength > 75 else "good" if strength > 50 else "ok" if strength > 25 else "weak")
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        words.pack_start(label(network.name), False, False, 0)
        note = self.messages.get(network.name) or (
            "Connected" if joined else "Saved" if self.saved(network) else
            "Password needed" if network.locked else "Open, anyone nearby could see what you send")
        words.pack_start(label(note, "dim-label", wrap=True), False, False, 0)
        parts = [Gtk.Image(icon_name=f"network-wireless-signal-{level}-symbolic", pixel_size=22), words]
        if self.trying == network.name:
            spinner = Gtk.Spinner(active=True, valign=Gtk.Align.CENTER)
            parts.append(spinner)
        elif not self.trying and self.asking != network.name:
            if joined or self.saved(network):
                forget = Gtk.Button(label="Forget", valign=Gtk.Align.CENTER)
                forget.connect("clicked", lambda _: self.forget(network))
                parts.append(forget)
            button = Gtk.Button(label="Disconnect" if joined else "Connect", valign=Gtk.Align.CENTER)
            button.connect("clicked", lambda _: self.leave() if joined else self.join(network))
            parts.append(button)
        top = row(*parts)
        if self.asking != network.name:
            return card(top)

        entry = Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD,
                          placeholder_text="Wi-Fi password", hexpand=True)
        show = Gtk.CheckButton(label="Show")
        show.connect("toggled", lambda box: entry.set_visibility(box.get_active()))
        go = Gtk.Button(label="Connect")
        go.get_style_context().add_class("suggested-action")
        cancel = Gtk.Button(label="Cancel")
        cancel.connect("clicked", lambda _: self.ask(""))
        for widget, signal in ((entry, "activate"), (go, "clicked")):
            widget.connect(signal, lambda _: self.connect_new(network, entry.get_text()))
        form = Gtk.Box(spacing=8)
        for widget in (entry, show, cancel, go):
            form.pack_start(widget, widget is entry, True, 0)
        both = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        both.pack_start(top, False, False, 0)
        both.pack_start(form, False, False, 0)
        GLib.idle_add(entry.grab_focus)
        return card(both)

    # --- Connecting ---

    def ask(self, name):
        self.asking = name
        self.show_all_parts()

    def join(self, network):
        self.messages.clear()
        saved = self.saved(network)
        if saved:
            self.start(network.name)
            self.client.activate_connection_async(saved, self.device, network.point.get_path(), None,
                                                  self.started, "activate_connection_finish")
        elif network.work or network.old:
            self.messages[network.name] = ("This one needs more than a password, as many work and university networks "
                                           "do. Click the network icon in the taskbar to set it up.")
            self.show_all_parts()
        elif network.password:
            self.ask(network.name)
        else:
            self.connect_new(network, None)

    def connect_new(self, network, password):
        if password is not None and not 8 <= len(password) <= 64:
            self.messages[network.name] = "Wi-Fi passwords have at least 8 characters."
            self.ask(network.name)
            return
        profile = NM.SimpleConnection.new()
        general = NM.SettingConnection(id=network.name)
        if self.client.get_permission_result(NM.ClientPermission.SETTINGS_MODIFY_SYSTEM) != NM.ClientPermissionResult.YES:
            # People who aren't administrators can save it for themselves
            general.add_permission("user", getpass.getuser(), None)
        profile.add_setting(general)
        if password is not None:
            profile.add_setting(NM.SettingWirelessSecurity(psk=password))
        # NetworkManager works out the rest from the access point
        self.start(network.name)
        self.client.add_and_activate_connection_async(profile, self.device, network.point.get_path(), None,
                                                      self.started, "add_and_activate_connection_finish")

    def start(self, name):
        self.asking = ""
        self.trying = name
        self.added = None
        self.messages.clear()
        self.show_all_parts()

    def started(self, client, result, finish):
        try:
            active = getattr(client, finish)(result)
        except GLib.Error as error:
            self.finish(f"Couldn't connect: {error.message}")
            return
        if finish.startswith("add"):
            self.added = active.get_connection()
        name, waited, refused = self.trying, [0], [0]

        def watch():
            waited[0] += 1
            state = active.get_state()
            if self.trying != name:
                return False
            # A new password was sent, and the router is still asking: it was wrong
            asked = self.added and self.device.get_state() == NM.DeviceState.NEED_AUTH
            refused[0] = refused[0] + 1 if asked else 0
            if state == STATE.ACTIVATED:
                self.finish("")
            elif refused[0] > 2:
                self.added.delete_async(None, lambda connection, result: None)
                self.finish("That password didn't work. Check it and try again.")
                self.ask(name)
            elif state in (STATE.DEACTIVATING, STATE.DEACTIVATED) or waited[0] > 90:
                if self.added:          # don't keep a password that didn't work
                    self.added.delete_async(None, lambda connection, result: None)
                self.finish("Couldn't connect. Check the password, or move closer and try again.")
            else:
                return True
            return False
        GLib.timeout_add(500, watch)

    def finish(self, message):
        if message:
            self.messages[self.trying] = message
        self.trying = ""
        self.show_all_parts()

    def leave(self):
        self.device.disconnect_async(None, lambda device, result: self.show_all_parts())

    def forget(self, network):
        self.messages.clear()
        self.saved(network).delete_async(None, lambda connection, result: self.show_all_parts())

    def turn(self, _switch, on):
        self.client.dbus_set_property(NM.DBUS_PATH, NM.DBUS_INTERFACE, "WirelessEnabled",
                                      GLib.Variant("b", on), -1, None, lambda client, result: self.show_all_parts())
        return True
