import Foundation

enum Mood: String, Codable, CaseIterable {
    case happy, curious, love, sleepy, surprised, gentle
}

struct Reply: Codable {
    let speech: String
    let mood: Mood
    var audio: Data? = nil
    var voiceName: String? = nil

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
            return lose()
        }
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
