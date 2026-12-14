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
    @Published private(set) var micEnabled = false
    @Published private(set) var micLevel: Int?
    @Published private(set) var action: ActionCard?
    private var micSession = UUID()
    private var segment = UUID()
    private var echo = EchoFilter()
    private var playbackGuard = PlaybackGuard()
    private var rejectTimer: Task<Void, Never>?
    private var attention = AttentionEdges()
    private var lastSnapshot = 0.0
    private let port: any DevicePort
    @Published var model: String?
    @Published var notice: String?
    @Published var editing = false
    var invited = false
    private var home: (any EventSink)?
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
    private var stream = EventStream()
    private var pendingDelivery: String?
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
            if micEnabled {
                if micLevel == nil { return "Connecting microphone…" }
                return gaze == nil ? "Listening" : "I see you · Listening"
            }
            if watching { return gaze == nil ? "Looking for you · Mic off" : "I see you · Mic off" }
            return live ? "Tap the mic to talk" : "Tap my face to play"
        }
    }

    override convenience init() {
        self.init(port: EventKitPort())
    }

    init(port: any DevicePort) {
        self.port = port
        super.init()
        speaker.delegate = self
        #if os(iOS)
            speaker.usesApplicationAudioSession = false
        #endif
    }

    func configure(_ destination: (any EventSink)?, model: String?) {
        setMic(false)
        stop()
        control(.lost)
        stream = EventStream()
        visit = Visit()
        attention = AttentionEdges()
        latest = nil
        voiceName = nil
        home = destination
        self.model = model
        caption = live ? "What can I help with?" : "Hi, I’m Postie!"
        mood = .happy
    }

    func stop() {
        turn = UUID()
        work?.cancel()
        work = nil
        timer?.cancel()
        current = nil
        if let player {
            player.stop()
            microphone.cancelReference()
        }
        player = nil
        #if os(iOS)
            releasePlayback()
        #endif
        pendingDelivery = nil
        action = nil
        if phase == .speaking {
            echo.end(at: now)
            playbackGuard.ended(at: now)
            speaker.stopSpeaking(at: .immediate)
        }
        phase = .idle
    }

    func interrupt() {
        stop()
        resetInput()
        control(.interrupt)
        attention = AttentionEdges()
        caption = "I’m here."
        mood = .gentle
    }

    func previewFace(_ mood: Mood, caption: String) {
        guard !live else { return }
        stop()
        self.mood = mood
        self.caption = caption
        if voice { say(Reply(speech: caption, mood: mood), audio: nil) }
    }

    func nextFace() {
        if phase != .idle { return interrupt() }
        if live { return micTapped() }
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
        let event = visit.observe(gaze != nil, at: sample.time)
        if event == .lost {
            #if os(macOS)
                NSLog("Postie lost sight of face")
            #endif
            depart()
            return
        }
        guard live, visit.present, voice, sample.gaze != nil else { return }
        guard phase == .idle, action == nil, !editing else {
            attention = AttentionEdges()
            return
        }
        let signal: Signal
        if event == .arrived {
            signal = .appeared
        } else if let edge = attention.observe(facing: sample.facing, open: sample.lipsParted, at: sample.time) {
            signal = edge
        } else if work == nil && sample.facing && sample.time - lastSnapshot >= 15 {
            signal = .sample
        } else { return }
        // A presence sample lets Home consider an update without a new photo.
        guard signal == .sample || sample.photo != nil else { return }
        lastSnapshot = sample.time
        var observation = stream.next(.observation)
        observation.signal = signal
        observation.facing = sample.facing
        observation.image = signal == .sample ? nil : sample.photo
        observation.invited = invited
        observation.absence = visit.absence
        submit(observation)
    }

    private func depart() {
        let speakingToUs = phase == .listening
        control(.lost)
        action = nil
        attention = AttentionEdges()
        latest = nil
        gaze = nil
        // A camera miss must not cut off a sentence the person is saying.
        if speakingToUs && watching { return }
        stop()
        caption = watching ? "I’m here." : "Hi, I’m Postie!"
        mood = watching ? .gentle : .happy
    }

    func micTapped() {
        switch phase {
        case .listening: finishListening()
        case .speaking, .thinking: interrupt()
        case .idle:
            guard live else { return nextFace() }
            if !micEnabled { setMic(true) }
            caption = "Listening…"
            mood = .curious
        }
    }

    func setMic(_ enabled: Bool) {
        guard enabled != micEnabled else { return }
        micLevel = nil
        micEnabled = enabled
        micSession = UUID()
        let id = micSession
        if !enabled {
            microphone.stop()
            if phase == .listening { interrupt() }
            return
        }
        Task { [self] in
            let granted = await Microphone.authorize()
            guard id == micSession else { return }
            guard granted else {
                setMic(false)
                notice = "Allow Microphone and Speech Recognition in Settings, or use the keyboard."
                return
            }
            microphone.start(receiver()) { [weak self] level in
                Task { @MainActor in
                    guard let self, id == self.micSession, self.micLevel != level else { return }
                    self.micLevel = level
                }
            }
        }
    }

    private func receiver() -> (String?, Bool) -> Void {
        segment = UUID()
        let id = segment
        let session = micSession
        return { [weak self] text, done in
            Task { @MainActor in
                guard let self, session == self.micSession, id == self.segment else { return }
                self.receive(text, done: done)
            }
        }
    }

    private func resetInput() {
        heard = ""
        rejectTimer?.cancel()
        playbackGuard.clearPartial()
        timer?.cancel()
        if micEnabled { microphone.newUtterance(receiver()) }
    }

    func receive(_ text: String?, done: Bool) {
        guard !editing else { return }
        if let text, !text.isEmpty {
            let line = echo.input(text, at: now).trimmingCharacters(in: .whitespacesAndNewlines)
            guard !line.isEmpty else { return }
            let command = line.lowercased().split(whereSeparator: { !$0.isLetter }).joined(separator: " ")
            if ["stop", "postie stop", "cancel", "never mind", "pause"].contains(command) {
                interrupt()
                return
            }
            if phase != .listening {
                guard playbackGuard.accept(line, at: now) else {
                    #if os(macOS)
                        NSLog("Postie suppressed a repeated playback overlap")
                    #endif
                    rejectTimer?.cancel()
                    rejectTimer = Task {
                        do { try await Task.sleep(for: .milliseconds(850)) } catch { return }
                        resetInput()
                    }
                    return
                }
                rejectTimer?.cancel()
                // Yield to a real utterance even during inference or playback.
                stop()
                control(.interrupt)
                phase = .listening
                mood = .curious
            }
            if heard != line {
                heard = line
                caption = line
                timer?.cancel()
                timer = Task {
                    do { try await Task.sleep(for: .milliseconds(1050)) } catch { return }
                    finishListening()
                }
            }
        }
        if done && phase == .listening { finishListening() }
    }

    private func finishListening() {
        guard !heard.isEmpty else { return }
        let question = heard
        resetInput()
        ask(question)
    }

    private func control(_ kind: DeviceEvent.Kind) {
        guard let home else { return }
        let event = stream.next(kind)
        Task { _ = try? await home.send(event) }
    }

    func dismissAction() { interrupt() }

    func approve(_ value: ActionCard) {
        guard action?.id == value.id, live else { return }
        var event = stream.next(.approve)
        event.token = value.id
        submit(event)
    }

    func ask(_ raw: String) {
        let question = String(raw.trimmingCharacters(in: .whitespacesAndNewlines).prefix(1500))
        guard !question.isEmpty, live else { return }
        var event = stream.next(.question)
        event.text = question
        event.image = latest.flatMap { now - $0.time < 1.5 ? $0.photo : nil }
        submit(event)
    }

    private func submit(_ input: DeviceEvent) {
        guard let home else { return }
        stop()
        let id = turn
        let observation = input.kind == .observation
        let oldCaption = caption
        let oldMood = mood
        var event = input
        event.actions = DeviceOperation.allCases
        event.agenda = port.snapshot(refresh: false)
        event.speak = voice
        if observation && input.signal != .sample { playbackGuard = PlaybackGuard() }
        if input.signal != .sample {
            phase = .thinking
            mood = .curious
            caption = input.text ?? "…"
        }
        work = Task { [self] in
            defer { if id == turn { work = nil } }
            var issued = false
            do {
                var output = try await home.send(event)
                guard id == turn else { return }
                if let command = output.command {
                    guard event.kind == .approve else { throw Home.Failure.failed }
                    issued = true
                    let (outcome, record) = await port.execute(command)
                    guard id == turn else { return }
                    var result = stream.next(.result)
                    result.token = command.id
                    result.outcome = outcome
                    result.record = record
                    result.agenda = port.snapshot(refresh: false)
                    result.actions = DeviceOperation.allCases
                    result.speak = voice
                    output = try await home.send(result)
                    guard id == turn else { return }
                }
                guard let reply = output.reply else {
                    phase = .idle
                    caption = oldCaption
                    mood = oldMood
                    return
                }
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
                if observation {
                    guard visit.present, let latest, latest.gaze != nil, now - latest.time < 1.5,
                        voice, !editing, reply.requiresFacing != true || latest.facing
                    else { return interrupt() }
                    if let key = reply.appointment, port.snapshot(refresh: true)?.contains(where: { $0.id == key }) != true {
                        return interrupt()
                    }
                }
                action = reply.card
                phase = .idle
                mood = reply.mood
                caption = reply.speech
                guard !reply.speech.isEmpty else { return }
                pendingDelivery = reply.delivery
                if voice { say(reply, audio: audio) } else { delivered() }
            } catch {
                guard id == turn else { return }
                interrupt()
                caption = issued ? "Connection lost. Check the app before retrying." : "I couldn’t reach Postie Home."
                if !observation { notice = error.localizedDescription }
            }
        }
    }

    private func say(_ reply: Reply, audio: AVAudioPlayer?) {
        echo.begin(reply.speech)
        playbackGuard.began()
        if let audio {
            audio.delegate = self
            player = audio
            if microphone.play(audio) {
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
        guard let pendingDelivery else { return }
        stream.receipt = pendingDelivery
        self.pendingDelivery = nil
        control(.delivered)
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
        echo.end(at: now)
        playbackGuard.ended(at: now)
        // Drop any speaker transcript accumulated by the recognizer. The
        // microphone, its tap and the audio session continue across the swap.
        resetInput()
        phase = .idle
        delivered()
    }
}
