import AVFoundation
import Accelerate
import CoreImage
import Speech
import Vision

struct Observation {
    let gaze: CGPoint?
    let photo: Data?
    let time: Double

    // Face location drives the animation. Orientation and lip movement are separate cues.
    var facing = false
    var lipsParted = false

    // Both pupils must agree before treating a sideways glance as looking away.
    // Fall back to head pose if the face is too small or a landmark is missing.
    static func eyesAverted(left: CGFloat?, right: CGFloat?) -> Bool {
        guard let left, let right else { return false }
        return (left < 0.32 && right < 0.32) || (left > 0.68 && right > 0.68)
    }

    private static func pupilPosition(_ pupil: VNFaceLandmarkRegion2D?, in eye: VNFaceLandmarkRegion2D?)
        -> CGFloat?
    {
        guard let x = pupil?.normalizedPoints.first?.x, let contour = eye?.normalizedPoints,
            let low = contour.map(\.x).min(), let high = contour.map(\.x).max(), high > low, x >= low, x <= high
        else { return nil }
        return (x - low) / (high - low)
    }

    static func analyze(_ image: CIImage, context: CIContext, at time: Double) throws -> Self {
        let request = VNDetectFaceLandmarksRequest()
        #if targetEnvironment(simulator)
            // Simulator cannot always create the default hardware inference context.
            for device in try request.supportedComputeStageDevices[.main] ?? [] {
                if case .cpu = device { request.setComputeDevice(device, for: .main) }
            }
        #endif
        try VNImageRequestHandler(ciImage: image).perform([request])
        let face = request.results?.max { $0.boundingBox.width < $1.boundingBox.width }
        let rect = face?.boundingBox
        let yaw = face?.yaw?.doubleValue ?? .infinity
        let pitch = face?.pitch?.doubleValue ?? 0
        let landmarks = face?.landmarks
        let away = eyesAverted(
            left: pupilPosition(landmarks?.leftPupil, in: landmarks?.leftEye),
            right: pupilPosition(landmarks?.rightPupil, in: landmarks?.rightEye))
        let points = landmarks?.innerLips?.normalizedPoints ?? []
        let mouth = points.reduce(CGRect.null) { $0.union(CGRect(origin: $1, size: .zero)) }
        let open = !mouth.isNull && mouth.width > 0 && mouth.height / mouth.width > 0.18
        // The front sensor sees the opposite horizontal direction from the display.
        let gaze = rect.map { CGPoint(x: 1 - 2 * $0.midX, y: 1 - 2 * $0.midY) }
        return Observation(
            gaze: gaze,
            photo: context.jpegRepresentation(
                of: image,
                colorSpace: CGColorSpaceCreateDeviceRGB()), time: time,
            facing: !away && abs(yaw) < 0.32 && abs(pitch) < 0.4, lipsParted: open)
    }
}

/// All capture configuration, frame handling and shutdown are serialized off the UI thread.
final class Camera: NSObject, AVCaptureVideoDataOutputSampleBufferDelegate {
    private let queue = DispatchQueue(label: "com.zwobill.Postie.camera", qos: .userInitiated)
    private let session = AVCaptureSession()
    private let context = CIContext()
    private var rotation: AVCaptureDevice.RotationCoordinator?
    private var last = 0.0
    private var receive: ((Observation?) -> Void)?

    func start(_ callback: @escaping (Observation?) -> Void) {
        queue.async { [self] in
            #if os(macOS)
                let camera =
                    AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .unspecified)
                    ?? AVCaptureDevice.default(for: .video)
            #else
                let camera = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .front)
            #endif
            guard let device = camera, let input = try? AVCaptureDeviceInput(device: device)
            else { return callback(nil) }
            let output = AVCaptureVideoDataOutput()
            output.alwaysDiscardsLateVideoFrames = true
            output.setSampleBufferDelegate(self, queue: queue)
            guard session.canAddInput(input) else { return callback(nil) }
            session.addInput(input)
            #if os(macOS)
                let preset: AVCaptureSession.Preset =
                    session.canSetSessionPreset(.hd1280x720) ? .hd1280x720 : .medium
            #else
                let preset: AVCaptureSession.Preset = .vga640x480
            #endif
            guard session.canSetSessionPreset(preset) else { return callback(nil) }
            session.sessionPreset = preset
            guard session.canAddOutput(output) else { return callback(nil) }
            session.addOutput(output)
            #if os(iOS)
                rotation = .init(device: device, previewLayer: nil)
            #endif
            receive = callback
            session.startRunning()
            if !session.isRunning { callback(nil) }
        }
    }

    func stop() {
        queue.async { [self] in
            receive = nil
            session.stopRunning()
            for output in session.outputs { session.removeOutput(output) }
            for input in session.inputs { session.removeInput(input) }
            rotation = nil
        }
    }

    func captureOutput(
        _ output: AVCaptureOutput, didOutput sampleBuffer: CMSampleBuffer,
        from connection: AVCaptureConnection
    ) {
        let now = ProcessInfo.processInfo.systemUptime
        guard now - last >= 0.24, let receive,
            let buffer = CMSampleBufferGetImageBuffer(sampleBuffer)
        else { return }
        last = now
        if let angle = rotation?.videoRotationAngleForHorizonLevelCapture,
            connection.isVideoRotationAngleSupported(angle), connection.videoRotationAngle != angle
        {
            connection.videoRotationAngle = angle
            return
        }
        if connection.isVideoMirrored {
            connection.automaticallyAdjustsVideoMirroring = false
            connection.isVideoMirrored = false
            return
        }
        var image = CIImage(cvPixelBuffer: buffer)
        #if os(macOS)
            let scale = min(1, 800 / image.extent.width)
            image = image.transformed(by: CGAffineTransform(scaleX: scale, y: scale))
        #endif
        if let frame = try? Observation.analyze(image, context: context, at: now) {
            receive(frame)
        }
    }
}

// The serial queue owns all mutable state except the lock-protected audio tap.
final class Microphone: @unchecked Sendable {
    private let queue = DispatchQueue(label: "com.zwobill.Postie.microphone", qos: .userInitiated)
    private var engine: AVAudioEngine?
    private var task: SFSpeechRecognitionTask?
    private let speech = SFSpeechRecognizer(locale: Locale(identifier: "en-US"))

    private var receive: ((String?, Bool) -> Void)?
    private var level: ((Int?) -> Void)?
    private var monitor: DispatchSourceTimer?
    private var lastAudio = 0.0
    private var lastReport = 0.0
    private var retryAt = 0.0
    private var lastRecognition = 0.0
    private var generation = UUID()
    private var retries = 0

    // Only the recognition request changes at an utterance boundary. Audio never
    // queues behind speech callbacks or model requests on the main thread.
    private final class Input {
        private let lock = NSLock()
        private var active: SFSpeechAudioBufferRecognitionRequest?
        #if os(macOS)
            private var processor: AcousticEcho?
            var echo: AcousticEcho? {
                get {
                    lock.lock()
                    defer { lock.unlock() }
                    return processor
                }
                set {
                    lock.lock()
                    processor = newValue
                    lock.unlock()
                }
            }
        #endif
        private var frames = 0
        private var peak: Float = 0

        func takeLevel() -> (Int, Float) {
            lock.lock()
            defer { lock.unlock() }
            let reading = (frames, peak)
            frames = 0
            peak = 0
            return reading
        }

        func replace(_ request: SFSpeechAudioBufferRecognitionRequest?) {
            lock.lock()
            active = request
            lock.unlock()
        }
        func append(_ raw: AVAudioPCMBuffer, time: AVAudioTime) {
            #if os(macOS)
                let buffer = echo?.clean(raw, time: time) ?? raw
                RoomRecording.shared?.append(raw, buffer, at: time)
            #else
                let buffer = raw
            #endif
            var value: Float = 0
            if let samples = buffer.floatChannelData?[0], buffer.frameLength > 0 {
                vDSP_maxmgv(samples, 1, &value, vDSP_Length(buffer.frameLength))
            }
            lock.lock()
            peak = max(peak, value)
            frames += Int(buffer.frameLength)
            let request = active
            lock.unlock()
            request?.append(buffer)
        }
    }
    private let input = Input()

    func play(_ player: AVAudioPlayer) -> Bool {
        #if os(macOS)
            if let processor = input.echo { return processor.play(player) }
        #endif
        return player.play()
    }

    func cancelReference() {
        #if os(macOS)
            input.echo?.cancel()
        #endif
    }

    static func authorize() async -> Bool {
        #if os(macOS)
            let permitted = await AVCaptureDevice.requestAccess(for: .audio)
            NSLog("Postie microphone permission %@", permitted ? "allowed" : "denied")
        #else
            let permitted = await AVAudioApplication.requestRecordPermission()
        #endif
        guard permitted else { return false }
        let access = await withCheckedContinuation { continuation in
            SFSpeechRecognizer.requestAuthorization { continuation.resume(returning: $0) }
        }
        #if os(macOS)
            NSLog("Postie speech recognition %@", access == .authorized ? "allowed" : "unavailable")
        #endif
        return access == .authorized
    }

    #if os(iOS)
        // Serialize playback activation with input teardown so a just-finished microphone
        // cannot deactivate the session underneath the next reply.
        func preparePlayback(_ data: Data) async -> AVAudioPlayer? {
            await withCheckedContinuation { continuation in
                queue.async {
                    let session = AVAudioSession.sharedInstance()
                    if self.engine == nil {
                        try? session.setCategory(.playback, mode: .spokenAudio)
                    }
                    let player = try? AVAudioPlayer(data: data)
                    continuation.resume(returning: player?.prepareToPlay() == true ? player : nil)
                }
            }
        }

        func deactivatePlayback() {
            queue.async {
                guard self.engine == nil else { return }
                try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
            }
        }
    #endif

    func start(_ update: @escaping (String?, Bool) -> Void, level: @escaping (Int?) -> Void) {
        queue.async { [self] in
            receive = update
            self.level = level
            guard monitor == nil else { return }
            let timer = DispatchSource.makeTimerSource(queue: queue)
            monitor = timer
            timer.setEventHandler { [weak self] in self?.checkInput() }
            timer.schedule(deadline: .now(), repeating: .milliseconds(200))
            timer.resume()
        }
    }

    private func checkInput() {
        guard monitor != nil else { return }
        let now = ProcessInfo.processInfo.systemUptime
        if engine == nil {
            guard now >= retryAt else { return }
            do {
                try begin()
                lastAudio = now
                lastReport = 0
            } catch {
                recover()
            }
            return
        }
        let (frames, peak) = input.takeLevel()
        if frames > 0 {
            lastAudio = now
            let bars = min(5, max(0, Int(6 + log10(max(peak, 0.000001)) * 2)))
            level?(retries > 0 ? nil : bars)
            #if os(macOS)
                if now - lastReport >= 15 {
                    NSLog(
                        "Postie input flowing · %d audio frames · recognition %@", frames,
                        task?.state == .running ? "running" : "starting")
                    lastReport = now
                }
            #endif
        }
        // Check the audio tap itself. A running engine can still stop supplying buffers.
        if engine?.isRunning != true || now - lastAudio > 1.5 {
            recover()
        } else if now - lastRecognition > 45 && retries == 0 {
            // Rotate a silent recognizer, keeping the engine and tap connected.
            recognize()
        }
    }

    private func recover() {
        level?(nil)
        closeEngine()
        retryAt = ProcessInfo.processInfo.systemUptime + 1
        #if os(macOS)
            NSLog("Postie audio input stalled · retrying")
        #endif
    }

    private func begin() throws {
        guard speech != nil else { throw CocoaError(.featureUnsupported) }
        #if os(iOS)
            let audio = AVAudioSession.sharedInstance()
            try audio.setCategory(.playAndRecord, mode: .voiceChat, options: [.defaultToSpeaker])
            try audio.setActive(true)
        #endif
        let capture = AVAudioEngine()
        let node = capture.inputNode
        // The Mac's voice-processing unit produced repeated I/O faults even
        // when CoreAudio reported that both directions were running.
        #if os(iOS)
            try? node.setVoiceProcessingEnabled(true)
            if node.isVoiceProcessingEnabled {
                node.voiceProcessingOtherAudioDuckingConfiguration.duckingLevel = .min
            }
        #endif
        let format = node.outputFormat(forBus: 0)
        guard format.sampleRate > 0, format.channelCount > 0 else { throw CocoaError(.featureUnsupported) }
        #if os(macOS)
            input.echo = AcousticEcho(rate: format.sampleRate)
            RoomRecording.shared?.start()
        #endif
        node.installTap(onBus: 0, bufferSize: 1024, format: format) { [input] buffer, time in
            input.append(buffer, time: time)
        }
        engine = capture
        try capture.start()
        #if os(macOS)
            NSLog(
                "Postie continuous microphone started at %.0f Hz · voice processing %@", format.sampleRate,
                node.isVoiceProcessingEnabled ? "on" : "off")
        #endif
        recognize()
    }

    private func recognize() {
        guard let speech, engine != nil else { return }
        let id = UUID()
        generation = id
        task?.cancel()
        let request = SFSpeechAudioBufferRecognitionRequest()
        request.contextualStrings = ["Postie", "Hey Postie"]
        #if os(macOS)
            // Never fall back to network transcription for the continuous room mic.
            request.requiresOnDeviceRecognition = true
        #endif
        request.shouldReportPartialResults = true
        input.replace(request)
        let started = ProcessInfo.processInfo.systemUptime
        lastRecognition = started
        task = speech.recognitionTask(with: request) { [weak self] result, error in
            let text = result?.bestTranscription.formattedString
            let done = result?.isFinal == true || error != nil
            self?.queue.async { [weak self] in
                guard let self, self.generation == id else { return }
                self.lastRecognition = ProcessInfo.processInfo.systemUptime
                if text != nil { self.retries = 0 }
                self.receive?(text, done)
                guard done else { return }
                let transient = error != nil && ProcessInfo.processInfo.systemUptime - started < 1
                self.retries = transient ? self.retries + 1 : 0
                #if os(macOS)
                    NSLog(
                        "Postie recognition cycle ended · input %@",
                        self.engine?.isRunning == true ? "running" : "stopped")
                #endif
                // Recognition service errors must never turn off the audio input.
                let delay = min(3, Double(self.retries) * 0.5)
                self.queue.asyncAfter(deadline: .now() + delay) { [weak self] in
                    guard let self, self.generation == id else { return }
                    self.recognize()
                }
            }
        }
    }

    func newUtterance(_ update: @escaping (String?, Bool) -> Void) {
        queue.async {
            guard self.monitor != nil else { return }
            self.receive = update
            self.recognize()
        }
    }

    func stop() {
        queue.async { [self] in
            monitor?.cancel()
            monitor = nil
            receive = nil
            level = nil
            retryAt = 0
            closeEngine()
            #if os(iOS)
                try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
            #endif
        }
    }

    private func closeEngine() {
        generation = UUID()
        retries = 0
        input.replace(nil)
        task?.cancel()
        task = nil
        engine?.stop()
        engine?.inputNode.removeTap(onBus: 0)
        engine = nil
        #if os(macOS)
            RoomRecording.shared?.stop()
            input.echo = nil
        #endif
        _ = input.takeLevel()
    }
}

enum Signal: String, Encodable { case appeared, lookBack, parted, sample }

/// Debounce physical visibility. Report observed absence without choosing when to greet.
struct Visit {
    enum Event { case arrived, lost }
    private(set) var present = false
    private(set) var absence = 0.0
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
            if present, let lastVisible, now - lastVisible < 0.8 { return nil }
            return lose()
        }
        if samples == 0 { absence = now - (absentSince ?? now) }
        lastVisible = now
        absentSince = nil
        samples += 1
        if seenSince == nil { seenSince = now }
        guard !present, samples >= 3, now - (seenSince ?? now) >= 1 else { return nil }
        present = true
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
/// Emit a change once per observed edge.
struct AttentionEdges {
    private var away: Double?
    private var facingSince: Double?
    private var readyForLook = false
    private var closed: Double?
    private var parted: Double?
    private var readyForSpeech = false

    mutating func observe(facing: Bool, open: Bool, at time: Double) -> Signal? {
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
        if readyForLook, time - (facingSince ?? time) >= 0.45 {
            self = AttentionEdges()
            return .lookBack
        }
        if readyForSpeech, let parted, time - parted >= 0.2 {
            self = AttentionEdges()
            return .parted
        }
        return nil
    }
}
