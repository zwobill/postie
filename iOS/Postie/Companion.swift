import AVFoundation
import SwiftUI

@MainActor
final class Companion: NSObject, ObservableObject, AVSpeechSynthesizerDelegate, AVAudioPlayerDelegate {
    enum Phase { case idle, listening, thinking, speaking }
    @Published var phase = Phase.idle
    @Published var mood = Mood.happy
    @Published var caption = "Hi, I’m Postie!"
    @Published var gaze: CGPoint?
    @Published var watching = false
    @Published var voice = true
    @Published private(set) var voiceName: String?
    @Published var followUp = false
    @Published var model: String?
    @Published var notice: String?
    @Published var editing = false
    var invited = false
    private var home: Home?
    private let camera = Camera()
    private let microphone = Microphone()
    private let speaker = AVSpeechSynthesizer()
    private var current: AVSpeechUtterance?
    private var player: AVAudioPlayer?
    #if os(iOS)
        private var playbackActive = false

        private func releasePlayback() {
            if playbackActive { microphone.deactivatePlayback() }
            playbackActive = false
        }
    #endif
    private var pending: [String] = []
    private(set) var history: [String] = []
    private var heard = ""
    private var visit = Visit()
    private var latest: Observation?
    // Each new session invalidates camera callbacks. Ending a visit also invalidates its turn.
    private var session = UUID()
    private var lastFrame: Double = 0
    private var turn = UUID()
    private var work: Task<Void, Never>?
    private var watchdog: Task<Void, Never>?
    private var timer: Task<Void, Never>?
    private var now: Double { ProcessInfo.processInfo.systemUptime }
    var live: Bool { home != nil }
    var hint: String {
        switch phase {
        case .thinking: return "Thinking…"
        case .listening: return "Tap to finish"
        case .speaking: return "Tap to stop"
        case .idle:
            if watching { return gaze == nil ? "Looking for you" : "I see you" }
            return live ? "Tap the mic to talk" : "Tap my face to play"
        }
    }

    override init() {
        super.init()
        speaker.delegate = self
        #if os(iOS)
            speaker.usesApplicationAudioSession = false
        #endif
    }

    func configure(_ destination: Home?, model: String?) {
        stop()
        voiceName = nil
        home = destination
        self.model = model
        history = []
        caption = live ? "What’s on your mind?" : "Hi, I’m Postie!"
        mood = .happy
    }

    func stop() {
        turn = UUID()
        work?.cancel()
        timer?.cancel()
        current = nil
        player?.stop()
        player = nil
        #if os(iOS)
            releasePlayback()
        #endif
        pending = []
        if phase == .listening { microphone.stop() }
        if phase == .speaking { speaker.stopSpeaking(at: .immediate) }
        phase = .idle
    }

    func interrupt() {
        stop()
        caption = "I’m here."
        mood = .gentle
    }

    func nextFace() {
        if phase != .idle { return interrupt() }
        let choices: [(Mood, String)] = [
            (.happy, "Hi, I’m Postie!"), (.love, "Oh, hello you!"),
            (.surprised, "Peekaboo!"), (.curious, "What’s that?"), (.sleepy, "Five more minutes…"),
            (.gentle, "That’s nice."),
        ]
        let next = ((choices.firstIndex { $0.0 == mood } ?? 0) + 1) % choices.count
        (mood, caption) = choices[next]
    }

    func toggleCamera() {
        if watching { return cameraOff() }
        let id = UUID()
        session = id
        Task { [self] in
            let ok = await AVCaptureDevice.requestAccess(for: .video)
            guard id == session else { return }
            guard ok else {
                notice = "Allow camera access in Settings to let Postie look for you."
                return
            }
            interrupt()
            history = []
            watching = true
            lastFrame = now
            #if os(iOS)
                UIApplication.shared.isIdleTimerDisabled = true
            #endif
            camera.start { [weak self] sample in
                Task { @MainActor in
                    guard let self, self.session == id else { return }
                    guard let sample else {
                        self.cameraOff()
                        self.notice = "The front camera is unavailable. You can still type a question."
                        return
                    }
                    self.observe(sample)
                }
            }
            watchdog = Task {
                while !Task.isCancelled {
                    try? await Task.sleep(for: .milliseconds(250))
                    guard id == session else { return }
                    if visit.expire(at: now) == .lost { depart() }
                    if now - lastFrame > 6 {
                        cameraOff()
                        notice = "No camera frames. Turn the camera back on to try again."
                        return
                    }
                }
            }
        }
    }

    func cameraOff() {
        session = UUID()
        watchdog?.cancel()
        watchdog = nil
        if watching { camera.stop() }
        watching = false
        #if os(iOS)
            UIApplication.shared.isIdleTimerDisabled = false
        #endif
        visit = Visit()
        depart()
    }

    func observe(_ sample: Observation) {
        guard now - sample.time < 1.5 else { return }
        #if os(macOS)
            if latest == nil { NSLog("Postie receiving camera frames") }
        #endif
        lastFrame = sample.time
        latest = sample
        gaze = sample.gaze
        switch visit.observe(gaze != nil, at: sample.time) {
        case .lost:
            #if os(macOS)
                NSLog("Postie lost sight of face")
            #endif
            depart()
        case .arrived:
            #if os(macOS)
                NSLog("Postie detected arrival")
            #endif
            history = []
            if phase == .idle && !editing { ask("", arrival: true) }
        case nil: break
        }
    }

    private func depart() {
        stop()
        history = []
        latest = nil
        gaze = nil
        caption = watching ? "I’m here." : "Hi, I’m Postie!"
        mood = watching ? .gentle : .happy
    }

    func micTapped() {
        switch phase {
        case .listening: finishListening()
        case .speaking, .thinking: interrupt()
        case .idle: listen()
        }
    }

    private func listen() {
        stop()
        let id = turn
        phase = .listening
        mood = .curious
        caption = "Listening…"
        heard = ""
        work = Task { [self] in
            let ok = await Microphone.authorize()
            guard turn == id else { return }
            guard ok else {
                interrupt()
                notice = "Allow Microphone and Speech Recognition in Settings, or use the keyboard."
                return
            }
            microphone.start { [weak self] text, done in
                Task { @MainActor in
                    guard let self, self.turn == id else { return }
                    if let text, !text.isEmpty {
                        self.heard = text
                        self.caption = text
                        self.finishAfter(.milliseconds(1350))
                    }
                    if done { self.finishListening() }
                }
            } failed: { [weak self] in
                Task { @MainActor in
                    guard let self, self.turn == id else { return }
                    self.interrupt()
                    self.notice = "Voice input is unavailable right now. Try the keyboard."
                }
            }
            finishAfter(.seconds(10))
        }
    }

    private func finishAfter(_ delay: Duration) {
        timer?.cancel()
        timer = Task {
            do { try await Task.sleep(for: delay) } catch { return }
            finishListening()
        }
    }

    private func finishListening() {
        if heard.isEmpty { return interrupt() }
        ask(heard)
    }

    func ask(_ raw: String, arrival: Bool = false) {
        let question = String(raw.trimmingCharacters(in: .whitespacesAndNewlines).prefix(1500))
        guard arrival || !question.isEmpty else { return }
        let image = latest.flatMap { now - $0.time < 1.5 ? $0.photo : nil }
        if arrival && (!visit.present || image == nil || !voice) { return }
        stop()
        let id = turn
        let input = Turn(
            kind: arrival ? "arrival" : "question", text: question, history: history, image: image,
            invited: arrival && invited ? true : nil, speak: voice)
        phase = .thinking
        mood = .curious
        caption = arrival ? "…" : question
        work = Task { [self] in
            do {
                let reply: Reply
                if let home {
                    reply = try await home.ask(input)
                } else {
                    try await Task.sleep(for: .milliseconds(450))
                    reply = .preview(question)
                }
                guard id == turn else { return }
                var audio: AVAudioPlayer?
                if voice, let data = reply.audio, !reply.speech.isEmpty {
                    #if os(iOS)
                        playbackActive = true
                        audio = await microphone.preparePlayback(data)
                        guard id == turn else { return }
                    #else
                        audio = try? AVAudioPlayer(data: data)
                    #endif
                }
                if arrival && (!visit.present || now - (latest?.time ?? 0) > 1.5) { return depart() }
                phase = .idle
                mood = reply.mood
                caption = reply.speech
                guard !reply.speech.isEmpty else { return }
                pending = (arrival ? [] : ["You: " + question]) + ["Postie: " + reply.speech]
                if voice { say(reply, audio: audio) } else { delivered() }
            } catch {
                guard id == turn else { return }
                interrupt()
                caption = "I couldn’t reach Postie Home."
                if !arrival { notice = error.localizedDescription }
            }
        }
    }

    private func say(_ reply: Reply, audio: AVAudioPlayer?) {
        if let audio {
            audio.delegate = self
            player = audio
            if audio.play() {
                voiceName = reply.voiceName ?? "Gemini"
                phase = .speaking
                #if os(macOS)
                    NSLog("Postie Gemini playback %@ · %.2fs", voiceName ?? "", audio.duration)
                #endif
                return
            }
            player = nil
        }
        #if os(iOS)
            releasePlayback()
        #endif
        // Built-in preview or an audible fallback if synthesis is unavailable.
        voiceName = live ? "Apple fallback" : "Apple"
        let line = AVSpeechUtterance(string: reply.speech)
        line.voice = .init(language: "en-US")
        current = line
        phase = .speaking
        speaker.speak(line)
    }

    private func delivered() {
        history = Array((history + pending).suffix(8))
        pending = []
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didCancel utterance: AVSpeechUtterance)
    {
        Task { @MainActor in
            if current === utterance { interrupt() }
        }
    }

    nonisolated func speechSynthesizer(_ synthesizer: AVSpeechSynthesizer, didFinish utterance: AVSpeechUtterance)
    {
        Task { @MainActor in
            guard current === utterance else { return }
            current = nil
            finishedSpeaking()
        }
    }

    nonisolated func audioPlayerDidFinishPlaying(_ audio: AVAudioPlayer, successfully flag: Bool) {
        Task { @MainActor in
            guard player === audio else { return }
            player = nil
            if flag { finishedSpeaking() } else { interrupt() }
        }
    }

    nonisolated func audioPlayerDecodeErrorDidOccur(_ audio: AVAudioPlayer, error: Error?) {
        Task { @MainActor in
            if player === audio { interrupt() }
        }
    }

    private func finishedSpeaking() {
        #if os(iOS)
            releasePlayback()
        #endif
        phase = .idle
        delivered()
        if followUp && !editing && (caption.hasSuffix("?") || invited) { listen() }
    }
}
