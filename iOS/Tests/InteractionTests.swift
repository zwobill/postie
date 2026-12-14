import XCTest

@testable import Postie

final class InteractionTests: XCTestCase {
    func testStableEntryAndObservedAbsence() {
        var visit = Visit()
        XCTAssertNil(visit.observe(true, at: 0))
        XCTAssertNil(visit.observe(true, at: 0.5))
        XCTAssertEqual(visit.observe(true, at: 1), .arrived)
        XCTAssertNil(visit.observe(true, at: 2))
        XCTAssertEqual(visit.observe(false, at: 3), .lost)
        for i in 4...6 { XCTAssertNil(visit.observe(true, at: Double(i))) }
        XCTAssertTrue(visit.present)
        XCTAssertEqual(visit.observe(false, at: 7), .lost)
        for i in 8...17 { XCTAssertNil(visit.observe(false, at: Double(i))) }
        XCTAssertNil(visit.observe(true, at: 18))
        XCTAssertNil(visit.observe(true, at: 18.5))
        XCTAssertEqual(visit.observe(true, at: 19), .arrived)
    }

    func testCameraStallCannotCreateVisit() {
        var visit = Visit()
        for i in 0...2 { _ = visit.observe(true, at: Double(i)) }
        XCTAssertEqual(visit.expire(at: 4), .lost)
        XCTAssertNil(visit.observe(false, at: 5))
        XCTAssertNil(visit.observe(false, at: 60))
        for i in 61...64 { XCTAssertNil(visit.observe(true, at: Double(i))) }
        XCTAssertTrue(visit.present)
    }

    @MainActor
    func testDepartureDuringArrivalCancelsReply() async throws {
        let bot = Companion()
        let t = ProcessInfo.processInfo.systemUptime
        for offset in [-1.1, -0.5, -0.1] {
            bot.observe(Observation(gaze: .zero, photo: Data([1]), time: t + offset))
        }
        XCTAssertEqual(bot.phase, .thinking)
        bot.observe(Observation(gaze: nil, photo: nil, time: t))
        try await Task.sleep(for: .milliseconds(550))
        XCTAssertEqual(bot.phase, .idle)
        XCTAssertTrue(bot.history.isEmpty)
        XCTAssertFalse(bot.caption.contains("day"))
    }

    @MainActor
    func testMutedVisitDoesNotInitiate() {
        let bot = Companion()
        bot.voice = false
        let t = ProcessInfo.processInfo.systemUptime
        for offset in [-1.1, -0.5, -0.1] {
            bot.observe(Observation(gaze: .zero, photo: Data([1]), time: t + offset))
        }
        XCTAssertEqual(bot.phase, .idle)
        XCTAssertTrue(bot.history.isEmpty)
    }

    @MainActor
    func testOnlyCompletedTurnEntersDialogue() async throws {
        let bot = Companion()
        bot.voice = false
        bot.ask("Smile")
        bot.interrupt()
        bot.ask("Show me hearts")
        try await Task.sleep(for: .milliseconds(650))
        XCTAssertEqual(bot.mood, .love)
        XCTAssertEqual(bot.history, ["You: Show me hearts", "Postie: Aww, I love you too!"])
        bot.cameraOff()
        XCTAssertTrue(bot.history.isEmpty)
    }

    func testVoiceWireFormat() throws {
        let raw = Data(#"{"speech":"Hello","mood":"happy","audio":"YWJj","voiceName":"Sulafat"}"#.utf8)
        let reply = try JSONDecoder().decode(Reply.self, from: raw)
        XCTAssertEqual(reply.voiceName, "Sulafat")
        XCTAssertEqual(reply.audio, Data("abc".utf8))
        let fallback = Data(#"{"speech":"Hello","mood":"happy"}"#.utf8)
        XCTAssertNil(try JSONDecoder().decode(Reply.self, from: fallback).audio)
    }

    func testWireFormat() throws {
        let data = try JSONEncoder().encode(Turn(kind: "arrival", text: "", history: [], image: Data([1, 2])))
        let json = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
        XCTAssertEqual(json["image"] as? String, "AQI=")
    }
}

#if targetEnvironment(simulator)
    import CoreImage

    extension InteractionTests {
        @MainActor
        func testInterruptGeminiAudio() async throws {
            let home = Home(host: "127.0.0.1", code: "")
            guard (try? await home.connect()) == "gemini-4-hydrogen" else {
                throw XCTSkip("Start the Gemini bridge to test voice playback.")
            }
            let bot = Companion()
            bot.configure(home, model: "gemini-4-hydrogen")
            bot.ask("Say hello and ask how my day is going.")
            for _ in 0..<300 where bot.phase == .thinking {
                try await Task.sleep(for: .milliseconds(100))
            }
            XCTAssertEqual(bot.phase, .speaking)
            XCTAssertEqual(bot.voiceName, "Sulafat")
            bot.interrupt()
            try await Task.sleep(for: .milliseconds(300))
            XCTAssertTrue(bot.history.isEmpty)
            XCTAssertEqual(bot.phase, .idle)
        }

        /// Explicitly supplied test photo only. No access to Photos or the user's camera roll.
        @MainActor
        func testLiveArrivalWithFixture() async throws {
            let url = URL.documentsDirectory.appending(path: "postie-test-arrival.png")
            guard let image = CIImage(contentsOf: url) else {
                throw XCTSkip("Supply a test portrait and start the loopback bridge for the live arrival case.")
            }
            let home = Home(host: "127.0.0.1", code: "")
            let bot = Companion()
            bot.configure(home, model: try await home.connect())
            let clock = ProcessInfo.processInfo
            let frame = try Observation.analyze(image, context: CIContext(), at: clock.systemUptime)
            XCTAssertNotNil(frame.gaze)
            XCTAssertNotNil(frame.photo)
            let start = clock.systemUptime
            var asked = false
            var spoke = false
            while clock.systemUptime - start < 50 {
                bot.observe(Observation(gaze: frame.gaze, photo: frame.photo, time: clock.systemUptime))
                if bot.phase == .thinking { asked = true }
                if bot.phase == .speaking && !spoke {
                    print("Arrival speaking after \(clock.systemUptime - start)s · \(bot.caption)")
                    spoke = true
                }
                if asked && bot.phase == .idle { break }
                try await Task.sleep(for: .milliseconds(250))
            }
            XCTAssertTrue(asked)
            XCTAssertEqual(bot.phase, .idle)
            XCTAssertNil(bot.notice)
            if spoke {
                XCTAssertEqual(bot.voiceName, "Sulafat")
                XCTAssertEqual(bot.history, ["Postie: " + bot.caption])
            } else {
                XCTAssertEqual(bot.caption, "", "Only a model decision to stay quiet qualifies as silence.")
                print("Arrival silent after \(clock.systemUptime - start)s")
            }
        }
    }
#endif
