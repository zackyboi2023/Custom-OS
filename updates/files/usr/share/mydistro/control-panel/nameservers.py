"""The DNS setting on the Wi-Fi page. It belongs to the network in use, and is
the same setting that "Saved connections and VPN" shows under IPv4 and IPv6."""
import ipaddress
import re

from gi.repository import GLib, Gtk, NM

from widgets import card, label, row

STATE = NM.ActiveConnectionState

# To offer another one, add a line here: (key, what people see, its addresses)
CHOICES = [
    ("automatic", "Automatic (from the router)", []),
    ("google", "Google (8.8.8.8)", ["8.8.8.8", "8.8.4.4"]),
    ("cloudflare", "Cloudflare (1.1.1.1)", ["1.1.1.1", "1.0.0.1"]),
    ("custom", "Custom…", None),
]


def addresses(text):
    """Splits what someone typed. Raises ValueError if part of it isn't an address."""
    return [str(ipaddress.ip_address(part)) for part in re.split(r"[\s,;]+", text.strip()) if part]


class DnsCard(Gtk.Box):
    def __init__(self):
        super().__init__(no_show_all=True)
        self.client = self.device = self.connection = None
        self.shown = None       # what the menu was last set from
        self.saving = False
        self.problem = ""

        self.detail = label("", "dim-label", wrap=True)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        words.pack_start(label("DNS"), False, False, 0)
        words.pack_start(self.detail, False, False, 0)
        self.menu = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
        for key, title, _servers in CHOICES:
            self.menu.append(key, title)
        self.menu.connect("changed", self.picked)

        self.entry = Gtk.Entry(placeholder_text="For example 9.9.9.9, 149.112.112.112")
        self.entry.connect("activate", lambda _: self.save_custom())
        save = Gtk.Button(label="Save")
        save.get_style_context().add_class("suggested-action")
        save.connect("clicked", lambda _: self.save_custom())
        self.form = Gtk.Box(spacing=8)
        self.form.pack_start(self.entry, True, True, 0)
        self.form.pack_start(save, False, False, 0)

        both = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        both.pack_start(row(words, self.menu), False, False, 0)
        both.pack_start(self.form, False, False, 0)
        inside = card(both)
        inside.show_all()
        self.pack_start(inside, True, True, 0)

    # --- Showing it ---

    def show_for(self, client, device):
        """Called often by the Wi-Fi page. device is None when not connected."""
        if self.saving:
            return      # it reconnects along the way; keep showing "Changing…"
        self.client, self.device = client, device
        active = device.get_active_connection() if device else None
        self.connection = active.get_connection() if active else None
        four = self.connection.get_setting_ip4_config() if self.connection else None
        # Networks with hand-typed addresses are left to "Saved connections and VPN"
        self.set_visible(bool(four) and four.get_method() == "auto")
        if not self.get_visible():
            self.shown = None
            return

        key, servers = self.setting()
        if self.shown != (self.connection.get_uuid(), key, servers):    # it really changed
            self.shown = (self.connection.get_uuid(), key, servers)
            self.problem = ""
            self.menu.handler_block_by_func(self.picked)
            self.menu.set_active_id(key)
            self.menu.handler_unblock_by_func(self.picked)
            self.entry.set_text(", ".join(servers) if key == "custom" else "")
            self.form.set_visible(key == "custom")
        self.show_detail(active)

    def show_detail(self, active):
        if self.problem:
            self.detail.set_text(self.problem)
            return
        using = []
        for config in (active.get_ip4_config(), active.get_ip6_config()):
            using += config.get_nameservers() if config else []
        self.detail.set_text(f"How this network looks up websites. Using {', '.join(using)}." if using
                             else "How this network looks up websites.")

    def setting(self):
        """What is saved for this network: which choice, and its addresses."""
        parts = [part for part in (self.connection.get_setting_ip4_config(),
                                   self.connection.get_setting_ip6_config()) if part]
        servers = tuple(part.get_dns(n) for part in parts for n in range(part.get_num_dns()))
        # An IPv6 that is switched off can't bring in the router's DNS
        ignoring = [part.get_ignore_auto_dns() for part in parts if part.get_method() in ("auto", "dhcp")]
        if not servers and not any(ignoring):
            return "automatic", ()
        for key, _title, known in CHOICES:
            if known and list(servers) == known and all(ignoring):
                return key, servers
        return "custom", servers

    # --- Changing it ---

    def picked(self, _menu):
        key = self.menu.get_active_id()
        self.problem = ""
        self.form.set_visible(key == "custom")
        if key == "custom":
            self.entry.grab_focus()
        else:
            self.save(next(servers for name, _title, servers in CHOICES if name == key))

    def save_custom(self):
        try:
            servers = addresses(self.entry.get_text())
        except ValueError:
            servers = []
        if servers:
            self.save(servers)
        else:
            self.problem = "Type one or more addresses with numbers, like 9.9.9.9, separated by commas."
            self.detail.set_text(self.problem)

    def save(self, servers):
        """An empty list means automatic."""
        client, device, connection = self.client, self.device, self.connection
        changed = NM.SimpleConnection.new_clone(connection)
        for part, version in ((changed.get_setting_ip4_config(), 4), (changed.get_setting_ip6_config(), 6)):
            if part:
                part.clear_dns()
                # Otherwise the router's own DNS is still used alongside, often over IPv6
                part.set_property("ignore-auto-dns", bool(servers))
                for server in servers:
                    if ipaddress.ip_address(server).version == version:
                        part.add_dns(server)
        self.saving = True
        self.set_sensitive(False)
        self.problem = ""
        self.detail.set_text("Changing…")

        def saved(remote, result):
            try:
                remote.update2_finish(result)
            except GLib.Error as error:
                finish(f"That couldn't be saved. {error.message}")
                return
            # Reconnect, which takes a few seconds. Device.reapply() would avoid
            # that, but it leaves the router's IPv6 DNS in use.
            client.activate_connection_async(connection, device, None, None, started)

        def started(_client, result):
            try:
                active = client.activate_connection_finish(result)
            except GLib.Error:
                finish("Saved. Disconnect and connect again to start using it.")
                return
            waited = [0]

            def watch():
                waited[0] += 1
                state = active.get_state()
                if state in (STATE.UNKNOWN, STATE.ACTIVATING) and waited[0] < 90:
                    return True
                finish("")      # if it failed, the rest of the page says so
                return False
            GLib.timeout_add(500, watch)

        def finish(problem):
            self.saving = False
            self.set_sensitive(True)
            self.shown = None
            active = device.get_active_connection()
            joined = active and active.get_state() == STATE.ACTIVATED
            self.show_for(client, device if joined else None)
            self.problem = problem
            if problem:
                self.detail.set_text(problem)

        connection.update2(changed.to_dbus(NM.ConnectionSerializationFlags.ALL),
                           NM.SettingsUpdate2Flags.TO_DISK, None, None, saved)
