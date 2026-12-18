import QtQuick
import Quickshell.Io
import qs.Common
import qs.Services
import qs.Widgets
import qs.Modules.Plugins

// Stock DankBar CPU usage pill, plus a lightning bolt tucked against the chip
// icon while Intel turbo boost is on (intel_pstate/no_turbo == 0). The turbo
// state is switched by k3-fan.service; this widget only reads it.
PluginComponent {
    id: root

    property var popoutService: null
    property var widgetData: null
    property bool minimumWidth: (widgetData && widgetData.minimumWidth !== undefined) ? widgetData.minimumWidth : true

    property bool turboOn: false

    readonly property real iconSize: Theme.barIconSize(root.barThickness, undefined, root.barConfig?.maximizeWidgetIcons, root.barConfig?.iconScale)
    readonly property color chipColor: {
        if (DgopService.cpuUsage > 80) {
            return Theme.tempDanger;
        }
        if (DgopService.cpuUsage > 60) {
            return Theme.tempWarning;
        }
        return Theme.widgetIconColor;
    }

    Component.onCompleted: DgopService.addRef(["cpu"])
    Component.onDestruction: DgopService.removeRef(["cpu"])

    // sysfs files don't send change notifications, so poll once a second.
    FileView {
        id: noTurbo
        path: "/sys/devices/system/cpu/intel_pstate/no_turbo"
        printErrors: false
        onLoaded: root.turboOn = text().trim() === "0"
        onLoadFailed: root.turboOn = false
    }

    Timer {
        interval: 1000
        repeat: true
        running: true
        onTriggered: noTurbo.reload()
    }

    pillClickAction: (x, y, width, section, screen) => {
        DgopService.setSortBy("cpu");
        popoutService?.toggleProcessList(x, y, width, section, screen);
    }

    // Chip icon with the bolt pulled in snug on its right. Invisible items take
    // no space in a Row, so the pill shrinks back when turbo turns off.
    component ChipWithBolt: Row {
        spacing: -Math.round(root.iconSize * 0.15)

        DankIcon {
            name: "memory"
            size: root.iconSize
            color: root.chipColor
            anchors.verticalCenter: parent.verticalCenter
        }

        DankIcon {
            visible: root.turboOn
            name: "bolt"
            filled: true
            size: Math.round(root.iconSize * 0.8)
            color: Theme.primary
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    horizontalBarPill: Component {
        Row {
            spacing: Theme.spacingXS

            ChipWithBolt {
                anchors.verticalCenter: parent.verticalCenter
            }

            NumericText {
                isMonospace: false
                text: {
                    const v = DgopService.cpuUsage;
                    if (v === undefined || v === null || v === 0) {
                        return "--%";
                    }
                    return v.toFixed(0) + "%";
                }
                reserveText: root.minimumWidth ? "100%" : ""
                width: Math.ceil(Math.max(implicitWidth, reservedWidth))
                horizontalAlignment: Text.AlignHCenter
                font.pixelSize: Theme.barTextSize(root.barThickness, root.barConfig?.fontScale, root.barConfig?.maximizeWidgetText)
                color: Theme.widgetTextColor
                anchors.verticalCenter: parent.verticalCenter
            }
        }
    }

    verticalBarPill: Component {
        Column {
            spacing: 1

            ChipWithBolt {
                anchors.horizontalCenter: parent.horizontalCenter
            }

            NumericText {
                isMonospace: false
                text: {
                    const v = DgopService.cpuUsage;
                    if (v === undefined || v === null || v === 0) {
                        return "--";
                    }
                    return v.toFixed(0);
                }
                font.pixelSize: Theme.barTextSize(root.barThickness, root.barConfig?.fontScale, root.barConfig?.maximizeWidgetText)
                color: Theme.widgetTextColor
                anchors.horizontalCenter: parent.horizontalCenter
            }
        }
    }
}
