import QtQuick
import QtTest

TestCase {
    name: "Road"
    Road {
        id: scene
        folder: "" // Clock tests need no image assets.
        automatic: false
        pixels: Qt.size(320, 200)
    }
    function test_clock() {
        for (const [minute, file, fraction] of [[0, "Midnight", 0], [299, "Midnight", 0], [360, "Midnight", .5],
            [420, "Dawn", 0], [720, "Noon", 0], [1020, "Sunset", 0], [1320, "Nightfall", 0], [1380, "Nightfall", .5]]) {
            scene.minute = minute
            compare(scene.files[scene.index], file + ".webp")
            compare(scene.fraction, fraction)
        }
    }
}
