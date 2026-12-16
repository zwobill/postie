import AVFoundation
import Foundation

/// Continuous local capture, independent of the recognizer's utterance boundaries.
/// Channel 1 is room audio, channel 2 is the aligned WebRTC output.
final class RoomRecording: @unchecked Sendable {
    // Recording is a preference on this Mac. Other installations start with no archive.
    static let shared: RoomRecording? = UserDefaults.standard.bool(forKey: "recordRoomAudio")
        && ProcessInfo.processInfo.environment["POSTIE_ECHO_TEST_WAV"] == nil ? RoomRecording() : nil
    static let changed = Notification.Name("PostieRecordingStatus")
    let root: URL
    private let writer = DispatchQueue(label: "com.zwobill.Postie.room-audio", qos: .utility)
    private let slots = DispatchSemaphore(value: 32)
    private let segmentSeconds: Double
    private let reserve: Int64
    // Everything below is confined to writer.
    private var file: AVAudioFile?
    private var timeline: FileHandle?
    private var directory: URL?
    private var status = ""
    private var frames: Int64 = 0
    private var nextCheck: TimeInterval = 0
    private var retry: TimeInterval = 0
    private var expectedTime: TimeInterval?
    private var enabled = false

    init(root: URL = URL.applicationSupportDirectory.appending(path: "Postie/Recordings"),
         segmentSeconds: Double = 300, reserve: Int64 = 5 * 1024 * 1024 * 1024) {
        self.root = root
        self.segmentSeconds = segmentSeconds
        self.reserve = reserve
    }

    private func report(_ message: String) {
        guard status != message else { return }
        status = message
        NSLog("Postie recording %@", message)
        DispatchQueue.main.async {
            NotificationCenter.default.post(name: Self.changed, object: message)
        }
    }

    func start() {
        writer.async { [self] in
            enabled = true
            retry = 0
            nextCheck = 0
            report("Starting recording")
        }
    }

    // The tap's buffers are borrowed. Copy both channels before returning. Never
    // wait on the encoder or keep an unbounded audio backlog if storage stalls.
    func append(_ raw: AVAudioPCMBuffer, _ clean: AVAudioPCMBuffer, at time: AVAudioTime) {
        let n = raw.frameLength
        let rate = raw.format.sampleRate
        guard n > 0, n == clean.frameLength, let left = raw.floatChannelData?[0],
              let right = clean.floatChannelData?[0], slots.wait(timeout: .now()) == .success else { return }
        guard let format = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 2),
              let pair = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: n),
              let dst = pair.floatChannelData else { slots.signal(); return }
        pair.frameLength = n
        dst[0].update(from: left, count: Int(n))
        dst[1].update(from: right, count: Int(n))
        let host = AVAudioTime.seconds(forHostTime: mach_absolute_time())
        let stamp = time.isHostTimeValid ? AVAudioTime.seconds(forHostTime: time.hostTime) : host - Double(n) / rate
        let epoch = Date().timeIntervalSince1970 + stamp - host
        writer.async { [self] in
            defer { slots.signal() }
            guard enabled, stamp >= retry else { return }
            do {
                if stamp >= nextCheck {
                    let info = try FileManager.default.attributesOfFileSystem(forPath: root.deletingLastPathComponent().deletingLastPathComponent().path)
                    if let free = info[.systemFreeSize] as? NSNumber, free.int64Value < reserve {
                        throw CocoaError(.fileWriteOutOfSpace)
                    }
                    nextCheck = stamp + 10
                }
                if let expectedTime, abs(stamp - expectedTime) > 0.02 {
                    try mark(["kind":"gap", "frame":frames, "seconds":stamp-expectedTime])
                }
                if file?.processingFormat.sampleRate != rate || Double(frames) >= rate * segmentSeconds {
                    try closeSegment()
                    try open(rate: rate, epoch: epoch)
                }
                try file?.write(from: pair)
                frames += Int64(n)
                expectedTime = stamp + Double(n) / rate
                report("Recording locally")
            } catch {
                try? closeSegment()
                report((error as? CocoaError)?.code == .fileWriteOutOfSpace ? "Paused · disk low" : "Recording error")
                retry = stamp + 15
                nextCheck = 0
            }
        }
    }

    private func open(rate: Double, epoch: TimeInterval) throws {
        let folder = root.appending(path: ISO8601DateFormatter().string(from: Date(timeIntervalSince1970: epoch))
            .replacingOccurrences(of: ":", with: "-") + "-" + UUID().uuidString.prefix(8))
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true,
                                                attributes: [.posixPermissions: 0o700])
        directory = folder
        let log = folder.appending(path: "timeline.jsonl")
        try Data().write(to: log)
        timeline = try FileHandle(forWritingTo: log)
        file = try AVAudioFile(forWriting: folder.appending(path: "room.flac"), settings: [
            AVFormatIDKey: kAudioFormatFLAC, AVSampleRateKey: rate,
            AVNumberOfChannelsKey: 2, AVEncoderBitDepthHintKey: 16
        ])
        try mark(["kind":"start", "epoch":epoch, "rate":rate, "channels":["room","afterAEC"]])
    }

    private func mark(_ data: [String: Any]) throws {
        var line = try JSONSerialization.data(withJSONObject: data, options: [.sortedKeys])
        line.append(10)
        try timeline?.write(contentsOf: line)
    }

    /// The actual output reference is useful when isolating self-echo from interruptions.
    func marker(_ kind: String, reference: Data? = nil, delay: Double = 0) {
        let epoch = Date().timeIntervalSince1970 + delay
        writer.async { [self] in
            guard file != nil, let directory else { return }
            var row: [String:Any] = ["kind":kind, "epoch":epoch, "frame":frames]
            if let reference {
                let name = "speaker-\(frames).wav"
                if (try? reference.write(to: directory.appending(path: name))) != nil { row["reference"] = name }
            }
            try? mark(row)
        }
    }

    private func closeSegment() throws {
        defer {
            if #available(macOS 15, *) { file?.close() }
            file = nil
            try? timeline?.close()
            timeline = nil
            directory = nil
            frames = 0
            expectedTime = nil
        }
        if file != nil { try mark(["kind":"end","frames":frames]) }
    }

    func stop() {
        writer.sync {
            enabled = false
            try? closeSegment()
            report("")
        }
    }
}
