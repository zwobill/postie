import Foundation

/// A complete initial name, including when the recognizer inserts punctuation.
func startsWithWakePhrase(_ text: String) -> Bool {
    let words = text.lowercased().split { !$0.isLetter && !$0.isNumber && $0 != "_" }
    return words.first == "postie" || words.starts(with: ["hey", "postie"])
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
            let commands = ["yes", "no", "wait", "cancel", "pause", "never mind"]
            return startsWithWakePhrase(line) || commands.contains(heard.joined(separator: " ")) ? line : ""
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
        if startsWithWakePhrase(text) {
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
