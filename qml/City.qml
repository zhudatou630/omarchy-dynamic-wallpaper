import QtQuick

// City Window: Daylight supplies the clock and the two plates; one sun position drives the rest.
Item {
    id: root
    required property url folder
    required property size pixels
    property alias minute: day.minute
    property alias automatic: day.automatic
    readonly property bool failed: day.failed || windowImage.status === Image.Error || floorImage.status === Image.Error || effect.status === ShaderEffect.Error
    readonly property bool ready: !failed && day.ready && windowImage.status === Image.Ready && floorImage.status === Image.Ready

    readonly property real sunrise: 384
    readonly property real sunset: 1065
    // Per plate, from Midnight to Nightfall: glow, sunlight on the floor and its strength,
    // and how clouds change where the sun is not. Baked from the palettes in tools/city.py.
    readonly property var glows: ["2d3e70", "ffd2a6", "fffaf0", "fff6e0", "fff0b8", "ffd36e", "ff9c74", "7fa0c4"]
    readonly property var beams: ["f79a78", "f79a78", "ffeec2", "ffdc9c", "ffb04f", "ff5f52", "ff5f52", "ff5f52"]
    readonly property var powers: [0, .52, .82, 1, .92, .72, 0, 0]
    readonly property var banks: [[0,0,0], [-98.7,-41.3,-0.7], [-44.8,-23.2,-7.6], [-8.3,-3.5,-0.5], [-29.7,-12.3,9.2], [-37.2,-25.6,16.8], [0,0,0], [0,0,0]]

    readonly property int next: (day.index + 1) % 8
    function lerp(a, b) { return a + (b - a) * day.fraction }
    function ease(a, b, v) {
        const t = Math.max(0, Math.min(1, (v - a) / (b - a)))
        return t * t * (3 - 2 * t)
    }
    function blend(list) {
        const [a, b] = [list[day.index], list[next]].map(c => typeof c === "string"
            ? [0, 2, 4].map(i => parseInt(c.substr(i, 2), 16)) : c)
        return Qt.vector3d(lerp(a[0], b[0]) / 255, lerp(a[1], b[1]) / 255, lerp(a[2], b[2]) / 255)
    }
    // The window faces south: the sun rises on the left, passes above the frame and sets on the right.
    readonly property real course: (minute - sunrise) / (sunset - sunrise)
    readonly property real altitude: Math.sin(Math.PI * Math.max(0, Math.min(1, course)))
    readonly property vector3d sun: Qt.vector3d(330 + 1170 * Math.max(0, Math.min(1, course)), 590 - 650 * Math.pow(altitude, 1.2), altitude)
    readonly property real power: lerp(powers[day.index], powers[next]) * ease(-.01, .06, course) * (1 - ease(.95, 1.03, course))
    readonly property real low: course < .5 ? ease(-.05, .04, course) * (1 - ease(.45, .92, altitude))
        : (1 - ease(.35, .95, altitude)) * (1 - ease(sunset + 36, sunset + 180, minute))

    readonly property vector3d glow: blend(glows)
    readonly property vector3d beam: blend(beams)
    readonly property vector3d bank: blend(banks)

    Daylight {
        id: day
        folder: root.folder
        pixels: root.pixels
        visible: false
        width: root.width
        height: root.height
        times: [300, 420, 570, 720, 870, 1020, 1170, 1320, 1440] // First light at 05:00
        files: ["Midnight", "Dawn", "Morning", "Noon", "Golden-Hour", "Sunset", "Twilight", "Nightfall"].map(n => n + ".webp")
    }
    component Mask: Image {
        visible: false
        asynchronous: true
        cache: false
        sourceSize: root.pixels
        fillMode: Image.PreserveAspectCrop
        onStatusChanged: if (status === Image.Error) console.error("Missing wallpaper", source)
    }
    Mask { id: windowImage; source: root.folder.toString() ? root.folder + "Mask-Window.webp" : "" }
    Mask { id: floorImage; source: root.folder.toString() ? root.folder + "Mask-Floor.webp" : "" }
    ShaderEffect {
        id: effect
        anchors.fill: parent
        visible: root.ready
        readonly property variant first: day.first
        readonly property variant second: day.second
        readonly property variant windowMask: windowImage
        readonly property variant floorMask: floorImage
        readonly property real progress: day.progress
        readonly property vector2d crop: day.crop
        readonly property vector3d sun: root.sun
        readonly property real low: root.low
        readonly property real power: root.power
        readonly property vector3d glow: root.glow
        readonly property vector3d beam: root.beam
        readonly property vector3d bank: root.bank
        fragmentShader: Qt.resolvedUrl("city.frag.qsb")
        onStatusChanged: if (status === ShaderEffect.Error) console.error(log)
    }
}
