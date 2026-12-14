import XCTest

@testable import Postie

@MainActor
private final class Sink: EventSink {
    var events: [DeviceEvent] = []
    var response: ((DeviceEvent) -> Output)?
    func send(_ event: DeviceEvent) async throws -> Output {
        events.append(event)
        if let response { return response(event) }
        var output = Output(session: event.session, visit: event.visit, seq: event.seq)
        if event.kind == .observation || event.kind == .question {
            try await Task.sleep(for: .milliseconds(100))
            output.reply = Reply(speech: "Delivered line", mood: .love, delivery: "read-1")
        }
        return output
    }
}

@MainActor
private final class TestPort: DevicePort {
    var commands: [DeviceCommand] = []
    func snapshot(refresh: Bool) -> [Appointment]? { nil }
    func execute(_ command: DeviceCommand) async -> (DeviceOutcome, String?) {
        commands.append(command)
        return (.ok, "readback")
    }
}

final class InteractionTests: XCTestCase {
    @MainActor
    func testTapUsesOneHomeCommandAndDisplaysOnlyHomeVerdict() async throws {
        let port = TestPort()
        let bot = Companion(port: port)
        let sink = Sink()
        sink.response = { event in
            var output = Output(session: event.session, visit: event.visit, seq: event.seq)
            switch event.kind {
            case .question:
                output.reply = Reply(speech: "Review", mood: .curious, delivery: "first",
                                     card: ActionCard(id: "proposal", button: "Continue", detail: "Review the time"))
            case .approve:
                XCTAssertEqual(event.token, "proposal")
                output.command = DeviceCommand(id: "command", operation: .reminder,
                                               title: "Collect books", due: "2099-12-14T10:00:00Z")
            case .result:
                XCTAssertEqual(event.token, "command")
                XCTAssertEqual(event.record, "readback")
                XCTAssertEqual(event.outcome, .ok)
                output.reply = Reply(speech: "Home received the result", mood: .happy, delivery: "second")
            default: break
            }
            return output
        }
        bot.configure(sink, model: "test")
        bot.voice = false
        bot.ask("Remind me about the library")
        for _ in 0..<100 where bot.phase == .thinking { await Task.yield() }
        let card = try XCTUnwrap(bot.action)
        XCTAssertTrue(port.commands.isEmpty)
        bot.approve(card)
        bot.approve(card)
        for _ in 0..<100 where bot.phase == .thinking { await Task.yield() }
        XCTAssertEqual(port.commands.map(\.title), ["Collect books"])
        XCTAssertEqual(sink.events.filter { $0.kind == .approve }.count, 1)
        XCTAssertEqual(sink.events.filter { $0.kind == .result }.count, 1)
        XCTAssertNil(bot.action)
        XCTAssertEqual(bot.caption, "Home received the result")
    }

    func testStableEntryAndObservedAbsence() {
        var visit = Visit()
        XCTAssertNil(visit.observe(true, at: 0))
        XCTAssertNil(visit.observe(true, at: 0.5))
        XCTAssertEqual(visit.observe(true, at: 1), .arrived)
        XCTAssertNil(visit.observe(true, at: 2))
        XCTAssertEqual(visit.observe(false, at: 3), .lost)
        for i in 4...5 { XCTAssertNil(visit.observe(true, at: Double(i))) }
        XCTAssertEqual(visit.observe(true, at: 6), .arrived)
        XCTAssertEqual(visit.absence, 1)
        XCTAssertTrue(visit.present)
        XCTAssertEqual(visit.observe(false, at: 7), .lost)
        for i in 8...17 { XCTAssertNil(visit.observe(false, at: Double(i))) }
        XCTAssertNil(visit.observe(true, at: 18))
        XCTAssertNil(visit.observe(true, at: 18.5))
        XCTAssertEqual(visit.observe(true, at: 19), .arrived)
        XCTAssertEqual(visit.absence, 11)
    }

    func testCameraStallCannotCreateVisit() {
        var visit = Visit()
        for i in 0...2 { _ = visit.observe(true, at: Double(i)) }
        XCTAssertEqual(visit.expire(at: 4), .lost)
        XCTAssertNil(visit.observe(false, at: 5))
        XCTAssertNil(visit.observe(false, at: 60))
        for i in 61...64 { _ = visit.observe(true, at: Double(i)) }
        XCTAssertEqual(visit.absence, 0)
        XCTAssertTrue(visit.present)
    }

    @MainActor
    func testDepartureDuringArrivalCancelsReply() async throws {
        let bot = Companion()
        let sink = Sink()
        bot.configure(sink, model: "test")
        let t = ProcessInfo.processInfo.systemUptime
        for offset in [-1.1, -0.5, -0.1] {
            bot.observe(Observation(gaze: .zero, photo: Data([1]), time: t + offset))
        }
        XCTAssertEqual(bot.phase, .thinking)
        bot.observe(Observation(gaze: nil, photo: nil, time: t))
        try await Task.sleep(for: .milliseconds(550))
        XCTAssertEqual(bot.phase, .idle)
        XCTAssertFalse(sink.events.contains { $0.kind == .delivered })
        XCTAssertEqual(sink.events.last?.kind, .interrupt)
        XCTAssertNotEqual(bot.caption, "Delivered line")
        bot.observe(Observation(gaze: nil, photo: nil, time: t + 0.85))
        try await Task.sleep(for: .milliseconds(50))
        XCTAssertEqual(sink.events.last?.kind, .lost)
        XCTAssertEqual(sink.events.last?.visit, 2)
    }

    @MainActor
    func testAttentiveSampleWithoutCalendarOrPhoto() async {
        let bot = Companion(port: TestPort())
        let sink = Sink()
        sink.response = { event in
            Output(session: event.session, visit: event.visit, seq: event.seq)
        }
        bot.configure(sink, model: "test")
        let start = ProcessInfo.processInfo.systemUptime
        for tick in 0...40 {
            // The third visible frame is the initial arrival. Only the later
            // periodic sample should omit its image.
            bot.observe(Observation(gaze: .zero, photo: tick <= 2 ? Data([1]) : nil,
                                    time: start + Double(tick) / 2, facing: true))
            try? await Task.sleep(for: .milliseconds(3))
            if tick < 32 { XCTAssertFalse(sink.events.contains { $0.signal == .sample }) }
        }
        XCTAssertEqual(sink.events.first?.signal, .appeared)
        let samples = sink.events.filter { $0.signal == .sample }
        XCTAssertEqual(samples.count, 1)
        XCTAssertNil(samples.first?.agenda)
        XCTAssertNil(samples.first?.image)
        XCTAssertEqual(samples.first?.facing, true)
        XCTAssertEqual(bot.phase, .idle)
    }

    @MainActor
    func testMutedVisitDoesNotInitiate() async {
        let bot = Companion()
        let sink = Sink()
        bot.configure(sink, model: "test")
        bot.voice = false
        let t = ProcessInfo.processInfo.systemUptime
        for offset in [-1.1, -0.5, -0.1] {
            bot.observe(Observation(gaze: .zero, photo: Data([1]), time: t + offset))
        }
        XCTAssertEqual(bot.phase, .idle)
        await Task.yield()
        XCTAssertTrue(sink.events.isEmpty)
    }

    @MainActor
    func testOnlyDisplayedTextIsAcknowledged() async throws {
        let bot = Companion()
        let sink = Sink()
        bot.configure(sink, model: "test")
        bot.voice = false
        bot.ask("Smile")
        bot.interrupt()
        bot.ask("Show me hearts")
        try await Task.sleep(for: .milliseconds(650))
        XCTAssertEqual(bot.mood, .love)
        XCTAssertEqual(sink.events.filter { $0.kind == .delivered }.map(\.receipt), ["read-1"])
        bot.ask("Next")
        try await Task.sleep(for: .milliseconds(30))
        XCTAssertEqual(sink.events.last?.receipt, "read-1")
        bot.cameraOff()
        try await Task.sleep(for: .milliseconds(50))
        XCTAssertNil(sink.events.last?.receipt)
        XCTAssertEqual(sink.events.last?.visit, 2)
    }

    func testAttentionNeedsAChangeAndDoesNotRepeatWhileLooking() {
        var cue = AttentionEdges()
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
        XCTAssertEqual(cue.observe(facing: true, open: true, at: 31.75), .parted)
        XCTAssertNil(cue.observe(facing: true, open: true, at: 50))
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
        let sink = Sink()
        bot.configure(sink, model: "test")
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
        XCTAssertFalse(sink.events.contains { $0.kind == .delivered })
        bot.voice = false
        bot.receive("Show me hearts", done: true)
        try await Task.sleep(for: .milliseconds(550))
        XCTAssertEqual(sink.events.first { $0.kind == .question }?.text, "Show me hearts")
    }

    @MainActor
    func testCardContainsOnlyPresentationAndAnOpaqueToken() async throws {
        let data = Data(#"{"id":"a","button":"Continue","detail":"Ask the device"}"#.utf8)
        let card = try JSONDecoder().decode(ActionCard.self, from: data)
        XCTAssertEqual(card.button, "Continue")
        let bot = Companion()
        let sink = Sink()
        bot.configure(sink, model: "test")
        bot.approve(card)
        await Task.yield()
        XCTAssertTrue(sink.events.isEmpty)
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
        var stream = EventStream()
        var observation = stream.next(.observation)
        observation.signal = .appeared
        observation.image = Data([1,2])
        let data = try JSONEncoder().encode(observation)
        let json = try XCTUnwrap(JSONSerialization.jsonObject(with: data) as? [String: Any])
        XCTAssertEqual(json["image"] as? String, "AQI=")
        XCTAssertNil(json["history"])
        let output = Output(session: observation.session, visit: 1, seq: 1)
        XCTAssertTrue(output.matches(observation))
        XCTAssertFalse(output.matches(stream.next(.lost)))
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
                XCTAssertFalse(bot.caption.isEmpty)
            } else {
                XCTAssertEqual(bot.caption, "", "Only a model decision to stay quiet qualifies as silence.")
                print("Arrival silent after \(clock.systemUptime - start)s")
            }
        }
    }
#endif
