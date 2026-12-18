import QtQuick
import QtTest

TestCase {
    name: "Daylight"
    Daylight {
        id: scene
        folder: "" // Clock tests need no image assets.
        automatic: false
        pixels: Qt.size(320, 200)
        width: 320
        height: 200
    }
    function test_clock() {
        for (const [minute, index, fraction] of [
            [0,0,0], [359,0,0], [360,0,0], [390,0,.5], [420,1,0],
            [495,1,.5], [570,2,0], [720,3,0], [870,4,0], [1020,5,0],
            [1170,6,0], [1320,7,0], [1380,7,.5], [1440,0,0]
        ]) {
            scene.minute = minute
            compare(scene.index,index)
            compare(scene.fraction,fraction)
            compare(scene.reverse,index % 2 !== 0)
        }
    }
}
