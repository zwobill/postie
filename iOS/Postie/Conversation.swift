import Foundation

enum Mood: String, Codable, CaseIterable {
    case happy, curious, love, sleepy, surprised, gentle
}

struct Reply: Codable {
    let speech: String
    let mood: Mood
    var audio: Data? = nil
    var voiceName: String? = nil
    var skill: DeviceAction?
    var title: String?
    var due: String?
    var resume: String?
    var button: String?
    var detail: String?

    static func preview(_ question: String) -> Self {
        let text = question.lowercased()
        if text.isEmpty { return Reply(speech: "Oh, hi there! How’s your day going?", mood: .happy) }
        if text.contains("love") || text.contains("heart") {
            return Reply(speech: "Aww, I love you too!", mood: .love)
        }
        if text.contains("sleep") || text.contains("tired") {
            return Reply(speech: "Just five more minutes…", mood: .sleepy)
        }
        if text.contains("surprise") || text.contains("wow") {
            return Reply(speech: "Oh! You got me!", mood: .surprised)
        }
        if text.contains("sad") { return Reply(speech: "I’m here with you.", mood: .gentle) }
        if text.contains("joke") {
            return Reply(speech: "Why did the robot nap? It needed to recharge!", mood: .happy)
        }
        if text.split(whereSeparator: { !$0.isLetter }).contains("hi") || text.contains("hello")
            || text.contains("smile")
        {
            return Reply(speech: "You make me smile!", mood: .happy)
        }
        return Reply(speech: "Try saying “surprise me” or “show me hearts.”", mood: .curious)
    }
}

struct Turn: Encodable {
    let kind: String
    let text: String
    let history: [String]
    let image: Data?
    var invited: Bool? = nil
    var speak = false
    var cue: String?
    var agenda: [String]?
    var resume: String?
}

struct Home {
    let host: String
    let code: String

    enum Failure: LocalizedError {
        case address, pairing, busy, failed
        var errorDescription: String? {
            switch self {
            case .address: return "Use the Mac name ending in .local or its local IP address."
            case .pairing: return "Check the pairing code in the Mac window."
            case .busy: return "Postie Home is busy. Try again in a moment."
            case .failed: return "Check the Postie Home window on the Mac."
            }
        }
    }

    private func post(_ path: String, _ turn: Turn? = nil) async throws -> Data {
        guard !host.isEmpty, host.allSatisfy({ $0.isLetter || $0.isNumber || ".-".contains($0) }),
            let url = URL(string: "http://\(host):8765/\(path)")
        else { throw Failure.address }
        var request = URLRequest(url: url, timeoutInterval: turn == nil ? 6 : 30)
        request.httpMethod = "POST"
        request.setValue(code, forHTTPHeaderField: "X-Postie-Code")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if let turn { request.httpBody = try JSONEncoder().encode(turn) }
        let (data, response) = try await URLSession.shared.data(for: request)
        switch (response as? HTTPURLResponse)?.statusCode {
        case 200: return data
        case 403: throw Failure.pairing
        case 503: throw Failure.busy
        default: throw Failure.failed
        }
    }

    func connect() async throws -> String {
        struct Greeting: Decodable { let name, model: String }
        let hello = try JSONDecoder().decode(Greeting.self, from: await post("hello"))
        guard hello.name == "Postie" else { throw Failure.failed }
        return hello.model
    }

    func ask(_ turn: Turn) async throws -> Reply {
        try JSONDecoder().decode(Reply.self, from: await post("turn", turn))
    }
}

/// Only observations count toward entry and rearming. A stalled camera cannot create a new visit.
struct Visit {
    enum Event { case arrived, lost }
    private(set) var present = false
    private var armed = true
    private var seenSince: Double?
    private var absentSince: Double?
    private var lastSample: Double?
    private var samples = 0
    private var lastVisible: Double?

    mutating func observe(_ visible: Bool, at now: Double) -> Event? {
        let gap = now - (lastSample ?? now)
        lastSample = now
        if gap > 1.5 {
            absentSince = nil
            return lose()
        }
        guard visible else {
            if absentSince == nil { absentSince = now }
            if let absentSince, now - absentSince >= 10 { armed = true }
            if present, let lastVisible, now - lastVisible < 0.8 { return nil }
            return lose()
        }
        lastVisible = now
        absentSince = nil
        samples += 1
        if seenSince == nil { seenSince = now }
        guard !present, samples >= 3, now - (seenSince ?? now) >= 1 else { return nil }
        present = true
        guard armed else { return nil }
        armed = false
        return .arrived
    }

    mutating func expire(at now: Double) -> Event? {
        guard let lastSample, now - lastSample > 1.5 else { return nil }
        absentSince = nil
        return lose()
    }

    private mutating func lose() -> Event? {
        samples = 0
        seenSince = nil
        guard present else { return nil }
        present = false
        return .lost
    }
}

/// A sustained return of attention can happen several times in one visit.
/// Require a reset between edges so a long look never becomes a periodic greeting.
struct Attention {
    enum Cue: String { case arrival, lookBack, aboutToSpeak, upcomingEvent }
    private var away: Double?
    private var facingSince: Double?
    private var readyForLook = false
    private var closed: Double?
    private var parted: Double?
    private var readyForSpeech = false
    private var quietUntil = 0.0

    mutating func engaged(at time: Double) {
        self = Attention()
        quietUntil = time + 3
    }

    mutating func lostSight(at time: Double) {
        engaged(at: time)
        readyForLook = true
    }

    mutating func observe(facing: Bool, open: Bool, at time: Double) -> Cue? {
        guard facing else {
            facingSince = nil
            closed = nil
            parted = nil
            readyForSpeech = false
            if away == nil { away = time }
            if time - (away ?? time) >= 0.75 { readyForLook = true }
            return nil
        }
        away = nil
        if facingSince == nil { facingSince = time }
        if !open {
            if closed == nil { closed = time }
            if time - (closed ?? time) >= 1 { readyForSpeech = true }
            parted = nil
        } else {
            closed = nil
            if parted == nil { parted = time }
        }
        guard time >= quietUntil else { return nil }
        if readyForLook, time - (facingSince ?? time) >= 0.45 {
            engaged(at: time)
            return .lookBack
        }
        if readyForSpeech, let parted, time - parted >= 0.2 {
            engaged(at: time)
            return .aboutToSpeak
        }
        return nil
    }
}

/// A spoken reply can also reach the recognizer through the room. Strip a
/// matching prefix, including the tail of a line, but allow a new interruption.
struct EchoFilter {
    private var words: [String] = []
    private var until = 0.0
    private func tokens(_ line: String) -> [String] {
        line.lowercased().split(whereSeparator: { !$0.isLetter && !$0.isNumber }).map(String.init)
    }

    mutating func begin(_ line: String) {
        words = tokens(line)
        until = .infinity
    }

    mutating func end(at now: Double) { until = now + 1.6 }

    func input(_ line: String, at now: Double) -> String {
        guard now <= until, !words.isEmpty else { return line }
        let heard = tokens(line)
        guard !heard.isEmpty else { return "" }
        if heard == ["stop"] || heard == ["postie", "stop"] { return line }
        if heard.last == "stop" && !words.contains("stop") { return "stop" }
        // Speech recognition revises early words and may split contractions or
        // mishear a name. Align the partial transcript to any part of the reply.
        // Row zero is free so a late echo can start in the middle of a sentence.
        var previous = Array(repeating: 0, count: words.count + 1)
        var matched = 0
        for (i, token) in heard.prefix(words.count + 6).enumerated() {
            var row = [i + 1]
            for (j, word) in words.enumerated() {
                let substitute = previous[j] + (token == word ? 0 : 1)
                row.append(min(substitute, previous[j + 1] + 1, row[j] + 1))
            }
            // Only extend a match on a real word, preserving the user's new suffix.
            if words.indices.contains(where: { words[$0] == token && row[$0 + 1] * 5 <= 2 * (i + 1) }) {
                matched = i + 1
            }
            previous = row
        }
        if matched == heard.count { return "" }
        let remainder = heard.dropFirst(matched)
        if remainder.count == 1 && matched > 0 && !["yes", "no", "cancel"].contains(remainder.first ?? "") {
            return ""
        }
        if matched >= 2 { return remainder.joined(separator: " ") }
        if until == .infinity && heard.count < 3 {
            // Wait for a clear interruption instead of acting on a single noisy partial.
            let commands = ["yes", "no", "wait", "cancel", "postie", "pause", "never mind"]
            return commands.contains(heard.joined(separator: " ")) ? line : ""
        }
        return line
    }
}

/// An overlap may interrupt once, but a second reply cannot recursively
/// trigger a third one. Explicit address still works, as does normal speech
/// once playback has ended. Stop is handled before this decision.
struct PlaybackGuard {
    private var recentUntil = 0.0
    private var overlapping = false
    private var rejectingPartial = false

    mutating func began() {
        recentUntil = .infinity
        rejectingPartial = false
    }

    mutating func ended(at time: Double) {
        recentUntil = time + 0.6
        rejectingPartial = false
    }

    mutating func accept(_ text: String, at time: Double) -> Bool {
        let address = text.lowercased().split(whereSeparator: { !$0.isLetter }).first
        if address == "postie" {
            rejectingPartial = false
            overlapping = true
            return true
        }
        if rejectingPartial { return false }
        if time < recentUntil && overlapping {
            rejectingPartial = true
            return false
        }
        overlapping = time < recentUntil
        return true
    }

    mutating func clearPartial() { rejectingPartial = false }
}
