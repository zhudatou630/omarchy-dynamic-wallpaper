import QtQuick
import QtTest

TestCase {
    name: "City"
    City {
        id: scene
        folder: "" // Sun tests need no image assets.
        automatic: false
        pixels: Qt.size(320, 200)
        width: 320
        height: 200
    }
    function test_sun() {
        // Left at sunrise, above the frame at midday, right at sunset.
        scene.minute = scene.sunrise
        verify(scene.sun.x < 400 && scene.sun.y > 500)
        scene.minute = (scene.sunrise + scene.sunset) / 2
        fuzzyCompare(scene.sun.x, 915, .01)
        verify(scene.sun.y < 0)
        compare(scene.low, 0)
        verify(scene.power > .95)
        scene.minute = scene.sunset
        verify(scene.sun.x > 1400 && scene.sun.y > 500)
    }
    function test_dark_nights() {
        for (const minute of [0, 180, 300, 1260, 1380, 1439]) {
            scene.minute = minute
            compare(scene.power, 0)
            compare(scene.low, 0)
        }
    }
    function test_no_jumps() {
        // Nothing the shader sees may leap between two 30-second ticks.
        const state = () => [scene.sun.x / 1920, scene.sun.y / 1080, scene.sun.z, scene.low, scene.power]
            .concat(...[scene.glow, scene.beam, scene.bank].map(v => [v.x, v.y, v.z]))
        scene.minute = 0
        let last = state()
        for (let m = .5; m <= 1440; m += .5) {
            scene.minute = m % 1440
            const now = state()
            for (let i = 0; i < now.length; ++i) {
                verify(isFinite(now[i]), "value " + i + " at " + m)
                // The sun returns to the left, and its colour resets, unseen at midnight.
                if (m < 1440) verify(Math.abs(now[i] - last[i]) < .03, "value " + i + " leaps at " + m)
            }
            last = now
        }
    }
}
