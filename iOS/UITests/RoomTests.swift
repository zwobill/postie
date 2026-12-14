import XCTest

final class RoomTests: XCTestCase {
    @MainActor
    private func launch() -> XCUIApplication {
        let app = XCUIApplication()
        XCUIDevice.shared.orientation = .portrait
        app.launch()
        XCTAssertTrue(app.buttons["face"].waitForExistence(timeout: 12))
        return app
    }

    @MainActor
    private func snapshot(_ name: String) {
        let attachment = XCTAttachment(screenshot: XCUIScreen.main.screenshot())
        attachment.lifetime = .keepAlways
        attachment.name = name
        add(attachment)
    }

    @MainActor
    func testExpressionsAndDeskMode() {
        let app = launch()
        snapshot("Hello")
        app.buttons["face"].tap()
        XCTAssertEqual(app.buttons["face"].value as? String, "love")
        snapshot("Hearts")
        app.buttons["Mute"].tap()
        app.buttons["Type a question"].tap()
        app.buttons["Surprise me"].tap()
        let reply = app.staticTexts["Oh! You got me!"]
        XCTAssertTrue(reply.waitForExistence(timeout: 5))
        XCTAssertEqual(app.buttons["face"].value as? String, "surprised")
        app.buttons["face"].tap()
        app.buttons["face"].tap()
        app.buttons["face"].tap()
        app.buttons["face"].tap()
        XCTAssertEqual(app.buttons["face"].value as? String, "happy")
        XCUIDevice.shared.orientation = .landscapeLeft
        defer { XCUIDevice.shared.orientation = .portrait }
        XCTAssertTrue(app.buttons["Settings"].waitForNonExistence(timeout: 9))
        snapshot("DeskSmile")
        app.buttons["face"].tap()
        XCTAssertTrue(app.buttons["Settings"].waitForExistence(timeout: 3))
        snapshot("DeskControls")
    }

    @MainActor
    func testInterruptSpeech() {
        let app = launch()
        app.buttons["Type a question"].tap()
        app.buttons["Show me hearts"].tap()
        let stop = app.buttons["Stop"]
        XCTAssertTrue(stop.waitForExistence(timeout: 3))
        XCTAssertTrue(app.staticTexts["Tap to stop"].waitForExistence(timeout: 4))
        stop.tap()
        XCTAssertTrue(app.buttons["Talk"].waitForExistence(timeout: 3))
        XCTAssertTrue(app.staticTexts["I’m here."].exists)
    }

    #if targetEnvironment(simulator)
        @MainActor
        func testLiveHomeWhenRunning() async throws {
            var req = URLRequest(url: URL(string: "http://127.0.0.1:8765/hello")!, timeoutInterval: 2)
            req.httpMethod = "POST"
            guard let (data, _) = try? await URLSession.shared.data(for: req),
                String(decoding: data, as: UTF8.self).contains("Postie")
            else {
                throw XCTSkip("Start the loopback Postie Home bridge for live inference.")
            }
            let app = launch()
            app.buttons["Mute"].tap()
            app.buttons["Settings"].tap()
            app.buttons["Connect to Home"].tap()
            guard app.buttons["Postie Home"].waitForExistence(timeout: 10) else {
                snapshot("Pairing error")
                return XCTFail("Failed to pair")
            }
            app.buttons["Type a question"].tap()
            let field = app.textFields["message"]
            field.tap()
            field.typeText("What color is a ripe lemon? One word please.")
            app.buttons["sendMessage"].tap()
            let answer = app.staticTexts.matching(NSPredicate(format: "label CONTAINS[c] 'yellow'")).firstMatch
            XCTAssertTrue(answer.waitForExistence(timeout: 35))
            snapshot("Home")
            app.buttons["Type a question"].tap()
            field.tap()
            field.typeText("Can you check my email?")
            app.buttons["sendMessage"].tap()
            let clarify = app.staticTexts.matching(
                NSPredicate(
                    format:
                        "identifier == 'caption' AND label CONTAINS '?' AND label != 'Can you check my email?' AND (label CONTAINS[c] 'mail' OR label CONTAINS[c] 'service' OR label CONTAINS[c] 'account')"
                )
            ).firstMatch
            XCTAssertTrue(clarify.waitForExistence(timeout: 35))
            XCTAssertFalse(app.buttons["Read Apple Mail"].exists)
            snapshot("ClarifyAccount")
            app.buttons["Type a question"].tap()
            field.tap()
            field.typeText("Use Gmail. Any unread messages?")
            app.buttons["sendMessage"].tap()
            let setup = app.staticTexts.matching(
                NSPredicate(
                    format:
                        "identifier == 'caption' AND label CONTAINS[c] 'Gmail' AND label != 'Use Gmail. Any unread messages?'"
                )
            ).firstMatch
            XCTAssertTrue(setup.waitForExistence(timeout: 35))
            XCTAssertFalse(app.buttons["Read Apple Mail"].exists)
            snapshot("GmailSetup")
            app.buttons["Type a question"].tap()
            field.tap()
            field.typeText("Instead, check the combined inbox in Apple Mail.")
            app.buttons["sendMessage"].tap()
            XCTAssertTrue(app.buttons["Read Apple Mail"].waitForExistence(timeout: 35))
            app.buttons["Cancel"].tap()
            XCTAssertFalse(app.buttons["Read Apple Mail"].exists)
        }
    #endif
}
