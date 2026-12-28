import QtQuick

Item {
    id: root
    required property url folder
    required property size pixels
    readonly property bool failed: a.status === Image.Error || b.status === Image.Error || effect.status === ShaderEffect.Error || GraphicsInfo.api === GraphicsInfo.Software
    readonly property bool ready: !failed && (a.status === Image.Ready || b.status === Image.Ready)
    property real minute: 0
    property bool automatic: true
    property var times: [360,420,570,720,870,1020,1170,1320,1440]
    property var files: ["Midnight-rebuilt.png", "Dawn-rebuilt.png", "Morning-rebuilt.png",
        "starship--1-starbase.webp", "Golden-Hour-rebuilt.png", "tokyo-night--0-liftoff.webp",
        "Twilight-rebuilt.png", "Nightfall-rebuilt.png"]
    function tick() {
        const d = new Date()
        minute = d.getHours()*60 + d.getMinutes() + d.getSeconds()/60
    }
    Component.onCompleted: if (automatic) tick()
    Timer { running: root.automatic; interval: 30000; repeat: true; onTriggered: root.tick() }
    readonly property int index: {
        for (let i=1; i<times.length; ++i) if (minute < times[i]) return i-1
        return 0
    }
    // Alternate slots so the shared endpoint stays resident across boundaries.
    readonly property bool reverse: index % 2 !== 0
    readonly property real fraction: {
        if (minute < times[0] || minute >= 1440) return 0
        const t = (minute-times[index])/(times[index+1]-times[index])
        return t*t*(3-2*t)
    }
    component Frame: Image {
        required property int slot
        source: root.folder.toString() ? root.folder + root.files[slot] : ""
        visible: false
        asynchronous: true
        cache: false
        sourceSize: root.pixels
        fillMode: Image.PreserveAspectCrop
        onStatusChanged: if (status === Image.Error) console.error("Missing wallpaper", source)
    }
    Frame { id: a; slot: (root.index + (root.reverse ? 1 : 0)) % root.files.length }
    Frame { id: b; slot: root.index + (root.reverse ? 0 : 1) }
    // City.qml draws these two plates with its own shader.
    readonly property alias first: effect.first
    readonly property alias second: effect.second
    readonly property alias progress: effect.progress
    readonly property alias crop: effect.crop
    ShaderEffect {
        id: effect
        anchors.fill: parent
        visible: root.ready
        readonly property variant first: a.status === Image.Ready ? a : b
        readonly property variant second: b.status === Image.Ready ? b : a
        readonly property real progress: root.reverse ? 1-root.fraction : root.fraction
        readonly property real aspect: width / Math.max(height,1) * 9/16
        readonly property vector2d crop: Qt.vector2d(Math.min(1,aspect), Math.min(1,1/aspect))
        fragmentShader: Qt.resolvedUrl("light.frag.qsb")
        onStatusChanged: if (status === ShaderEffect.Error) console.error(log)
    }
}
