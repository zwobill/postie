import AVFoundation
import CoreImage
import Speech
import Vision

struct Observation {
    let gaze: CGPoint?
    let photo: Data?
    let time: Double

    static func analyze(_ image: CIImage, context: CIContext, at time: Double) throws -> Self {
        let request = VNDetectFaceRectanglesRequest()
        #if targetEnvironment(simulator)
            // Simulator cannot always create the default hardware inference context.
            for device in try request.supportedComputeStageDevices[.main] ?? [] {
                if case .cpu = device { request.setComputeDevice(device, for: .main) }
            }
        #endif
        try VNImageRequestHandler(ciImage: image).perform([request])
        let rect = request.results?.map(\.boundingBox).max { $0.width < $1.width }
        // The front sensor sees the opposite horizontal direction from the display.
        let gaze = rect.map { CGPoint(x: 1 - 2 * $0.midX, y: 1 - 2 * $0.midY) }
        return Observation(
            gaze: gaze,
            photo: context.jpegRepresentation(
                of: image,
                colorSpace: CGColorSpaceCreateDeviceRGB()), time: time)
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

final class Microphone {
    private let queue = DispatchQueue(label: "com.zwobill.Postie.microphone", qos: .userInitiated)
    private var engine: AVAudioEngine?
    private var task: SFSpeechRecognitionTask?
    private let speech = SFSpeechRecognizer(locale: Locale(identifier: "en-US"))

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
                    try? session.setCategory(.playback, mode: .spokenAudio)
                    let player = try? AVAudioPlayer(data: data)
                    continuation.resume(returning: player?.prepareToPlay() == true ? player : nil)
                }
            }
        }

        func deactivatePlayback() {
            queue.async {
                try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
            }
        }
    #endif

    func start(_ update: @escaping (String?, Bool) -> Void, failed: @escaping () -> Void) {
        queue.async {
            do { try self.begin(update) } catch { failed() }
        }
    }

    private func begin(_ update: @escaping (String?, Bool) -> Void) throws {
        guard let speech, speech.isAvailable else { throw CocoaError(.featureUnsupported) }
        #if os(iOS)
            let audio = AVAudioSession.sharedInstance()
            try audio.setCategory(.playAndRecord, mode: .default, options: [.defaultToSpeaker])
            try audio.setActive(true)
        #endif
        let capture = AVAudioEngine()
        let node = capture.inputNode
        let format = node.outputFormat(forBus: 0)
        guard format.sampleRate > 0, format.channelCount > 0 else { throw CocoaError(.featureUnsupported) }
        let request = SFSpeechAudioBufferRecognitionRequest()
        request.shouldReportPartialResults = true
        node.installTap(onBus: 0, bufferSize: 1024, format: format) { buffer, _ in
            request.append(buffer)
        }
        engine = capture
        try capture.start()
        #if os(macOS)
            NSLog("Postie microphone started at %.0f Hz", format.sampleRate)
        #endif
        task = speech.recognitionTask(with: request) { result, error in
            update(result?.bestTranscription.formattedString, result?.isFinal == true || error != nil)
        }
    }

    func stop() {
        queue.async { self.end() }
    }

    private func end() {
        engine?.stop()
        engine?.inputNode.removeTap(onBus: 0)
        task?.cancel()
        task = nil
        engine = nil
        #if os(iOS)
            try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
        #endif
    }
}
