/*
    Zack OS window animations for KWin, like macOS Tahoe:
      - apps open with a spring: they grow from a little smaller to just past full
        size and settle back, while fading in
      - they close with a quick shrink and fade
      - Control Center drops in from the top bar; Spotlight grows from the middle
    Minimising is KWin's Magic Lamp (the genie), aimed at each window's dock icon by
    /usr/libexec/mydistro/window-helper.
    The "Animations" switch in Control Panel turns these off (through
    /usr/libexec/mydistro/effects, which sets KWin's animation speed to "instant").
*/
"use strict";

const OPEN = 340, FADE_IN = 160, CLOSE = 170;           // milliseconds

function kind(window) {
    const cls = window.windowClass.toLowerCase();      // "name class", spelt either way
    if (cls.indexOf("mydistro-control-center") != -1) return "control-center";
    if (cls.indexOf("zackos-spotlight") != -1) return "spotlight";
    if (cls.indexOf("zackos-widgets") != -1 || cls.indexOf("plank") != -1 ||
        cls.indexOf("xfce4-panel") != -1) return null;
    if (window.popupWindow || window.lockScreen || window.outline || !window.managed) return null;
    if (window.desktopWindow || window.dock || window.splash) return null;
    if (window.normalWindow || window.dialog || window.hasDecoration) return "app";
    return null;
}

function glass(window, on) {     // keep the frosted glass while it's moving
    window.setData(Effect.WindowForceBlurRole, on ? true : null);
    window.setData(Effect.WindowForceBackgroundContrastRole, on ? true : null);
}

class ZackOSWindows {
    constructor() {
        effects.windowAdded.connect(this.opened.bind(this));
        effects.windowClosed.connect(this.closed.bind(this));
        effect.animationEnded.connect((window) => glass(window, false));
    }

    opened(window) {
        const what = kind(window);
        if (!what || effects.hasActiveFullScreenEffect || !window.visible) return;
        if (effect.isGrabbed(window, Effect.WindowAddedGrabRole)) return;
        glass(window, true);
        let moves;
        if (what == "control-center") {
            moves = [{ type: Effect.Translation, from: { value1: 0, value2: -14 }, curve: QEasingCurve.OutCubic },
                     { type: Effect.Opacity, from: 0, duration: animationTime(FADE_IN) }];
        } else if (what == "spotlight") {
            moves = [{ type: Effect.Scale, from: 0.94, curve: QEasingCurve.OutCubic },
                     { type: Effect.Opacity, from: 0, duration: animationTime(FADE_IN) }];
        } else {
            moves = [{ type: Effect.Scale, from: 0.9, curve: QEasingCurve.OutBack },
                     { type: Effect.Opacity, from: 0, curve: QEasingCurve.OutCubic, duration: animationTime(FADE_IN) }];
        }
        window.zackosOpening = animate({
            window: window,
            duration: animationTime(what == "app" ? OPEN : 220),
            curve: QEasingCurve.OutCubic,
            animations: moves
        });
    }

    closed(window) {
        const what = kind(window);
        if (!what || effects.hasActiveFullScreenEffect || !window.visible || window.skipsCloseAnimation) return;
        if (effect.isGrabbed(window, Effect.WindowClosedGrabRole)) return;
        if (window.zackosOpening) {
            cancel(window.zackosOpening);
            delete window.zackosOpening;
        }
        glass(window, true);
        const moves = what == "control-center"
            ? [{ type: Effect.Translation, to: { value1: 0, value2: -10 } }, { type: Effect.Opacity, to: 0 }]
            : [{ type: Effect.Scale, to: what == "spotlight" ? 0.96 : 0.9 }, { type: Effect.Opacity, to: 0 }];
        animate({
            window: window,
            duration: animationTime(CLOSE),
            curve: QEasingCurve.InCubic,
            animations: moves
        });
    }
}

new ZackOSWindows();
