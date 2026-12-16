import Foundation

enum Mood: String, Codable, CaseIterable {
    case happy, curious, love, sleepy, surprised, gentle
}

/// A display pose from Home. Coordinates are viewer-relative.
struct Expression: Decodable, Equatable {
    enum Eye: String, Decodable { case open, wide, half, wink, joy, heart, star, spiral }
    enum Brows: String, Decodable { case soft, raised, oneUp, worried, focused }
    enum Mouth: String, Decodable { case smile, grin, smirk, oh, pout, flat, cat, tongue }
    enum Accent: String, Decodable { case none, sparkles, blush, sweat, tears, hearts, confetti, zzz }

    let left, right: Eye
    let brows: Brows
    let mouth: Mouth
    let accent: Accent
    let tilt: Int

    var description: String {
        let eyes = left == right ? "\(left) eyes" : "left eye \(left), right eye \(right)"
        let detail = accent == .none ? "" : ", \(accent)"
        return "\(eyes), \(mouth)\(detail)"
    }
}

struct ActionCard: Decodable {
    let id, button, detail: String
}

struct Reply: Decodable {
    let speech: String
    let mood: Mood
    var audio: Data?
    var voiceName: String?
    var delivery: String?
    var card: ActionCard?
    var requiresFacing: Bool?
    var appointment: String?
    var face: Expression?
    var listenSeconds: Int?
}

struct DeviceEvent: Encodable {
    enum Kind: String, Encodable { case question, observation, ready, delivered, interrupt, lost, approve, result }
    let session: UUID
    let visit, seq: Int
    let kind: Kind
    var receipt: String?
    var text: String?
    var image: Data?
    var microphone: Bool?
    var tapped: Bool?
    var expressions: Bool?
    var speaker: Bool?
    var speak = false
    var signal: Signal?
    var facing: Bool?
    var absence: Double?
    var agenda: [Appointment]?
    var actions: [DeviceOperation]?
    var token: String?
    var outcome: DeviceOutcome?
    var record: String?
}

struct Output: Decodable {
    let session: UUID
    let visit, seq: Int
    var reply: Reply?
    var command: DeviceCommand?

    func matches(_ event: DeviceEvent) -> Bool {
        session == event.session && visit == event.visit && seq == event.seq
    }
}

/// Opaque receipt travels with later events in case the network reorders the acknowledgement.
struct EventStream {
    private let session = UUID()
    private var visit = 1
    private var sequence = 0
    var receipt: String?

    mutating func next(_ kind: DeviceEvent.Kind) -> DeviceEvent {
        if kind == .lost {
            visit += 1
            receipt = nil
        }
        sequence += 1
        return DeviceEvent(session: session, visit: visit, seq: sequence, kind: kind, receipt: receipt)
    }
}

@MainActor
protocol EventSink {
    func send(_ event: DeviceEvent) async throws -> Output
}

struct Home: EventSink {
    let host: String
    let code: String

    enum Failure: LocalizedError {
        case address, pairing, busy, expired, timeout, failed

        static func check(_ status: Int?) throws {
            switch status {
            case 200: return
            case 403: throw Failure.pairing
            case 409: throw Failure.expired
            case 503: throw Failure.busy
            case 504: throw Failure.timeout
            default: throw Failure.failed
            }
        }

        var errorDescription: String? {
            switch self {
            case .address: return "Use the Mac name ending in .local or its local IP address."
            case .pairing: return "Check the pairing code in the Mac window."
            case .busy: return "Postie Home is busy. Try again in a moment."
            case .expired: return "That request is no longer current."
            case .timeout: return "The model took too long to reply."
            case .failed: return "Postie Home couldn’t finish this request."
            }
        }

        static func unreachable(_ error: Error) -> Bool {
            guard let failure = error as? URLError else { return false }
            return [.cannotConnectToHost, .cannotFindHost, .dnsLookupFailed, .notConnectedToInternet,
                    .networkConnectionLost].contains(failure.code)
        }
    }

    private func post(_ path: String, _ turn: DeviceEvent? = nil) async throws -> Data {
        guard !host.isEmpty, host.allSatisfy({ $0.isLetter || $0.isNumber || ".-".contains($0) }),
            let url = URL(string: "http://\(host):8765/\(path)")
        else { throw Failure.address }
        var request = URLRequest(url: url, timeoutInterval: turn == nil ? 6 : 30)
        request.httpMethod = "POST"
        request.setValue(code, forHTTPHeaderField: "X-Postie-Code")
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        if let turn { request.httpBody = try JSONEncoder().encode(turn) }
        let (data, response) = try await URLSession.shared.data(for: request)
        try Failure.check((response as? HTTPURLResponse)?.statusCode)
        return data
    }

    func connect() async throws -> String {
        struct Greeting: Decodable {
            let name, model: String
            let `protocol`: Int
        }
        let hello = try JSONDecoder().decode(Greeting.self, from: await post("hello"))
        guard hello.name == "Postie", hello.protocol == 2 else { throw Failure.failed }
        return hello.model
    }

    func send(_ event: DeviceEvent) async throws -> Output {
        let output = try JSONDecoder().decode(Output.self, from: await post("events", event))
        guard output.matches(event) else { throw Failure.failed }
        return output
    }
}
