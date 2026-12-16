import AVFoundation
import Foundation

/// No mic, app, network, or user recordings required.
@main
struct RecordingCheck {
    static func main() throws {
        let fm = FileManager.default
        let temp = fm.temporaryDirectory.appending(path: UUID().uuidString)
        try fm.createDirectory(at: temp, withIntermediateDirectories: false)
        defer { try? fm.removeItem(at: temp) }
        let root = temp.appending(path: "recordings")
        let sink = RoomRecording(root: root, segmentSeconds: 0.1, reserve: 0)
        let format = AVAudioFormat(standardFormatWithSampleRate: 48000, channels: 1)!
        func buffer(_ value: Float) -> AVAudioPCMBuffer {
            let sample = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 4800)!
            sample.frameLength = 4800
            sample.floatChannelData![0].initialize(repeating: value, count: 4800)
            return sample
        }
        let time = AVAudioTime.seconds(forHostTime: mach_absolute_time())
        func append(_ recorder: RoomRecording, _ offset: Double) {
            let stamp = AVAudioTime(hostTime: AVAudioTime.hostTime(forSeconds: time + offset))
            recorder.append(buffer(0.25), buffer(-0.5), at: stamp)
        }
        sink.start()
        for i in 0..<3 {
            append(sink, Double(i) * 0.1)
            sink.marker("playback")
        }
        sink.stop()
        append(sink, 1)
        sink.stop()
        let dirs = try fm.contentsOfDirectory(at: root, includingPropertiesForKeys: nil)
        precondition(dirs.count == 3)
        for dir in dirs {
            let file = try AVAudioFile(forReading: dir.appending(path: "room.flac"))
            let copy = AVAudioPCMBuffer(pcmFormat: file.processingFormat, frameCapacity: 4800)!
            try file.read(into: copy)
            precondition(copy.frameLength == 4800 && copy.format.channelCount == 2)
            precondition(abs(copy.floatChannelData![0][20] - 0.25) < 0.0001)
            precondition(abs(copy.floatChannelData![1][20] + 0.5) < 0.0001)
            let log = try String(contentsOf: dir.appending(path: "timeline.jsonl"), encoding: .utf8)
            let rows = try log.split(separator: "\n").map {
                try JSONSerialization.jsonObject(with: Data($0.utf8)) as! [String: Any]
            }
            precondition(rows.compactMap { $0["kind"] as? String } == ["start", "playback", "end"])
            precondition(rows.first?["channels"] as? [String] == ["room", "afterAEC"])
            precondition(rows.last?["frames"] as? Int == 4800)
        }
        let empty = temp.appending(path: "full")
        let full = RoomRecording(root: empty, reserve: .max)
        full.start()
        append(full, 0)
        full.stop()
        precondition(!fm.fileExists(atPath: empty.path))
        print("PASS · aligned FLAC channels, rotation, timeline, stop and disk reserve")
    }
}
