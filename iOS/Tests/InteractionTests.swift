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

    func testAttentionNeedsAChangeAndDoesNotRepeatWhileLooking() {
        var cue = Attention()
        for i in 0...100 {
            XCTAssertNil(cue.observe(facing: true, open: false, at: Double(i) / 4))
        }
        for t in [25.25, 25.5, 25.75, 26] {
            XCTAssertNil(cue.observe(facing: false, open: false, at: t))
        }
        XCTAssertNil(cue.observe(facing: true, open: false, at: 26.25))
        XCTAssertEqual(cue.observe(facing: true, open: false, at: 26.75), .lookBack)
        XCTAssertNil(cue.observe(facing: true, open: false, at: 30))
        XCTAssertNil(cue.observe(facing: true, open: false, at: 31.25))
        XCTAssertNil(cue.observe(facing: true, open: true, at: 31.5))
        XCTAssertEqual(cue.observe(facing: true, open: true, at: 31.75), .aboutToSpeak)
        XCTAssertNil(cue.observe(facing: true, open: true, at: 50))
        cue.lostSight(at: 52)
        XCTAssertNil(cue.observe(facing: true, open: false, at: 53))
        XCTAssertEqual(cue.observe(facing: true, open: false, at: 55.1), .lookBack)
    }

    func testEyeDirectionNeedsAgreement() {
        XCTAssertTrue(Observation.eyesAverted(left: 0.2, right: 0.25))
        XCTAssertFalse(Observation.eyesAverted(left: 0.2, right: 0.6))
        XCTAssertFalse(Observation.eyesAverted(left: 0.8, right: nil))
        XCTAssertFalse(Observation.eyesAverted(left: 0.55, right: 0.6))
    }

    func testMissedFrameDoesNotEndVisit() {
        var visit = Visit()
        for t in [0.0, 0.5, 1] { _ = visit.observe(true, at: t) }
        XCTAssertNil(visit.observe(false, at: 1.25))
        XCTAssertTrue(visit.present)
        XCTAssertNil(visit.observe(true, at: 1.5))
        XCTAssertNil(visit.observe(false, at: 2))
        XCTAssertEqual(visit.observe(false, at: 2.5), .lost)
        XCTAssertFalse(visit.present)
    }

    func testRepeatedPlaybackOverlapCannotStartASelfLoop() {
        var guardrail = PlaybackGuard()
        guardrail.began()
        XCTAssertTrue(guardrail.accept("One interruption", at: 1))
        guardrail.ended(at: 1)
        guardrail.began()
        XCTAssertFalse(guardrail.accept("Suspicious overlap", at: 6))
        XCTAssertFalse(guardrail.accept("Suspicious overlap gets longer", at: 7))
        XCTAssertTrue(guardrail.accept("Postie check my schedule", at: 8))
        guardrail.ended(at: 8)
        XCTAssertFalse(guardrail.accept("Delayed echo", at: 8.2))
        guardrail.clearPartial()
        XCTAssertTrue(guardrail.accept("New question", at: 10))
        guardrail.began()
        XCTAssertTrue(guardrail.accept("Another interruption", at: 15))
    }

    func testIgnoreSpeakerButKeepInterruptions() {
        var echo = EchoFilter()
        echo.begin("Your appointment is in ten minutes. Ready?")
        XCTAssertEqual(echo.input("your appointment", at: 3), "")
        XCTAssertEqual(echo.input("in ten minutes, reschedule it", at: 4), "reschedule it")
        XCTAssertEqual(echo.input("your appointments in ten minutes", at: 4), "")
        XCTAssertEqual(echo.input("your appointment is soon", at: 4), "")
        XCTAssertEqual(echo.input("your appointment stop", at: 4), "stop")
        XCTAssertEqual(echo.input("Can we change that?", at: 4), "Can we change that?")
        XCTAssertEqual(echo.input("Stop!", at: 4), "Stop!")
        echo.end(at: 5)
        XCTAssertEqual(echo.input("ten minutes", at: 6), "")
        XCTAssertEqual(echo.input("ten minutes", at: 8), "ten minutes")
    }

    @MainActor
    func testSpeechPreemptsAnOfferAndStopClearsOnlyTheTurn() async throws {
        let bot = Companion()
        let t = ProcessInfo.processInfo.systemUptime
        for offset in [-1.1, -0.5, -0.1] {
            bot.observe(Observation(gaze: .zero, photo: Data([1]), time: t + offset))
        }
        XCTAssertEqual(bot.phase, .thinking)
        bot.receive("My question", done: false)
        XCTAssertEqual(bot.phase, .listening)
        try await Task.sleep(for: .milliseconds(550))
        XCTAssertEqual(bot.caption, "My question")
        bot.receive("Stop", done: false)
        XCTAssertEqual(bot.phase, .idle)
        XCTAssertTrue(bot.history.isEmpty)
        bot.voice = false
        bot.receive("Show me hearts", done: true)
        try await Task.sleep(for: .milliseconds(550))
        XCTAssertEqual(bot.history.first, "You: Show me hearts")
    }

    @MainActor
    func testAlertWindowAndSetupCard() throws {
        let now = Date()
        let events = [5, 420, 720].map {
            Appointment(id: String($0), start: now.addingTimeInterval(Double($0)), title: "Meeting")
        }
        XCTAssertEqual(DayPlan.imminent(events, at: now)?.id, "420")
        var reply = Reply(speech: "Check", mood: .gentle, skill: .confirm)
        XCTAssertNil(AssistantAction(reply, question: "Is the library open?"))
        reply.resume = "request-1"
        reply.button = "Look up hours"
        reply.detail = "Check the downtown library."

        XCTAssertNil(AssistantAction(reply, question: ""))
        let card = try XCTUnwrap(AssistantAction(reply, question: "Is the library open?"))
        XCTAssertEqual(card.button, "Look up hours")
        XCTAssertEqual(card.resume, "request-1")
        XCTAssertEqual(card.question, "Is the library open?")
        let draft = Reply(
            speech: "Save", mood: .happy, skill: .reminder, title: "Read", due: "2026-12-14T09:00:00-08:00")
        XCTAssertNotNil(AssistantAction(draft, question: "Remind me")?.due)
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
            bot.receive(bot.caption, done: false)
            XCTAssertEqual(bot.phase, .speaking)
            bot.receive("Postie stop", done: true)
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
            print("Portrait orientation facing \(frame.facing), parted lips \(frame.lipsParted)")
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
