"""What appears on each page of the Control Panel.

To add a tile, copy a line. Each one is:
    (title, description, icon name, command, extra search words)
A tile is hidden when its program isn't installed. The Updates, Wi-Fi, Accounts, Date and
time, and About pages are in their own files.
"""

PAGES = [
    ("network", "Bluetooth and network", "preferences-system-network", [
        ("Bluetooth", "Connect headphones, phones and other devices",
         "bluetooth", "blueman-manager", "headphones pair wireless"),
        ("Saved connections and VPN", "Edit saved networks, wired settings and VPNs",
         "preferences-system-network", "nm-connection-editor", "ethernet cable vpn proxy ip address dns"),
    ]),
    ("devices", "Devices", "preferences-desktop-peripherals", [
        ("Display", "Resolution, brightness and extra screens",
         "preferences-desktop-display", "xfce4-display-settings", "monitor screen resolution projector scale"),
        ("Sound", "Volume, speakers and microphones",
         "multimedia-volume-control", "pavucontrol", "audio volume speaker microphone headphones"),
        ("Mouse and touchpad", "Speed, buttons and scrolling",
         "preferences-desktop-mouse", "xfce4-mouse-settings", "cursor pointer trackpad"),
        ("Keyboard", "Layout, typing and shortcuts",
         "preferences-desktop-keyboard", "xfce4-keyboard-settings", "language layout shortcuts keys"),
        ("Printers", "Add and manage printers",
         "printer", "system-config-printer", "print scanner"),
        ("Power", "Sleep, battery and lid",
         "preferences-system-power", "xfce4-power-manager-settings", "battery sleep suspend lid"),
        ("USB drives", "What happens when you plug something in",
         "drive-removable-media", "thunar-volman-settings", "removable media camera autoplay"),
        ("Disks", "Check and format drives",
         "gnome-disks", "gnome-disks", "storage format partition usb"),
        ("Accessibility", "Help with typing and using the mouse",
         "preferences-desktop-accessibility", "xfce4-accessibility-settings", "sticky keys magnifier zoom disability"),
    ]),
    ("personalise", "Personalisation", "preferences-desktop-theme", [
        ("Wallpaper and desktop", "Background picture and desktop icons",
         "preferences-desktop-wallpaper", "xfdesktop-settings", "background picture"),
        ("Theme and fonts", "Light or dark, icons and text size",
         "preferences-desktop-theme", "xfce4-appearance-settings", "dark light mode colours colors appearance"),
        ("Taskbar", "Size, position and what's on it",
         "org.xfce.panel", "xfce4-panel --preferences", "panel clock"),
        ("Window style", "Title bars and how windows behave",
         "preferences-system-windows", "xfwm4-settings", "title bar buttons snap"),
        ("Notifications", "Pop-up messages and do not disturb",
         "preferences-desktop-notification", "xfce4-notifyd-config", "alerts popups quiet"),
    ]),
    ("apps", "Apps", "preferences-desktop-apps", [
        ("Get and remove apps", "Browse the app store and uninstall",
         "org.gnome.Software", "gnome-software", "install uninstall store software programs"),
        ("Default apps", "Which app opens which file",
         "preferences-desktop-default-applications", "xfce4-mime-settings", "browser email file types"),
        ("Startup apps", "Apps that open when you sign in",
         "preferences-system-session", "xfce4-session-settings", "autostart login boot"),
        ("Task manager", "See what's running and close stuck apps. Opens with Ctrl+Shift+Esc",
         "org.xfce.taskmanager", "xfce4-taskmanager", "processes cpu memory frozen"),
    ]),
]

# The link at the bottom of the sidebar
ADVANCED = ("All desktop settings", "xfce4-settings-manager")
