import QtQuick 2.0
import calamares.slideshow 1.0

Presentation {
    Slide {
        Column {
            anchors.centerIn: parent
            spacing: 24
            Image {
                source: "logo.png"
                width: 128; height: 128
                anchors.horizontalCenter: parent.horizontalCenter
            }
            Text {
                text: "Installing @NAME@.\n\nThis takes a few minutes. When it finishes, restart and remove the USB stick."
                width: 520
                wrapMode: Text.WordWrap
                horizontalAlignment: Text.AlignHCenter
                font.pixelSize: 16
            }
        }
    }
}
