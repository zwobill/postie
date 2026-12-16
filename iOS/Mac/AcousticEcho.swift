import AVFoundation
import Accelerate

/// Keep the reference and microphone on the same host clock. The WebRTC
/// processor receives 10 ms of speaker audio for every 10 ms of input.
final class AcousticEcho {
    private let handle: OpaquePointer
    private let mono: AVAudioFormat
    #if DEBUG
        private let measure = ProcessInfo.processInfo.environment["POSTIE_ECHO_TEST_WAV"] != nil
    #endif

    init?(rate: Double) {
        guard let format = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 1),
            let handle = postie_aec_create(Int32(rate))
        else { return nil }
        self.handle = handle
        mono = format
    }

    deinit { postie_aec_destroy(handle) }

    func cancel() { postie_aec_cancel(handle) }

    func play(_ player: AVAudioPlayer) -> Bool {
        // Decode the same WAV handed to the player, including any extra RIFF chunks.
        guard let data = player.data else { return player.play() }
        let file = FileManager.default.temporaryDirectory.appending(path: UUID().uuidString + ".wav")
        defer { try? FileManager.default.removeItem(at: file) }
        do {
            try data.write(to: file)
            let audio = try AVAudioFile(forReading: file)
            guard audio.length > 0, audio.length < 10_000_000,
                let pcm = AVAudioPCMBuffer(
                    pcmFormat: audio.processingFormat, frameCapacity: AVAudioFrameCount(audio.length))
            else { return player.play() }
            try audio.read(into: pcm)
            guard let samples = pcm.floatChannelData?[0], player.prepareToPlay() else { return false }
            let lead = 0.09
            let start = player.deviceCurrentTime + lead
            let host = AVAudioTime.seconds(forHostTime: mach_absolute_time()) + lead
            postie_aec_render(handle, samples, Int32(pcm.frameLength), Int32(pcm.format.sampleRate), host)
            guard player.play(atTime: start) else {
                cancel()
                return false
            }
            RoomRecording.shared?.marker("speaker", reference: data, delay: lead)
            NSLog("Postie WebRTC AEC3 · speaker reference scheduled")
            return true
        } catch {
            NSLog("Postie speaker reference unavailable")
            return player.play()
        }
    }

    func clean(_ raw: AVAudioPCMBuffer, time: AVAudioTime) -> AVAudioPCMBuffer {
        let n = raw.frameLength
        guard n > 0, let source = raw.floatChannelData?[0],
            let output = AVAudioPCMBuffer(pcmFormat: mono, frameCapacity: n),
            let samples = output.floatChannelData?[0]
        else { return raw }
        output.frameLength = n
        samples.update(from: source, count: Int(n))
        let start =
            time.isHostTimeValid
            ? AVAudioTime.seconds(forHostTime: time.hostTime)
            : AVAudioTime.seconds(forHostTime: mach_absolute_time()) - Double(n) / mono.sampleRate
        postie_aec_capture(handle, samples, Int32(n), start)
        #if DEBUG
            if measure {
                var rawPower: Float = 0
                var cleanPower: Float = 0
                vDSP_svesq(source, 1, &rawPower, vDSP_Length(n))
                vDSP_svesq(samples, 1, &cleanPower, vDSP_Length(n))
                NSLog("Postie echo energy %.8f %.8f", rawPower, cleanPower)
            }
        #endif
        return output
    }
}
