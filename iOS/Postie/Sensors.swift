import AVFoundation
import Speech
import UIKit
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
            guard let device = AVCaptureDevice.default(.builtInWideAngleCamera, for: .video, position: .front),
                let input = try? AVCaptureDeviceInput(device: device)
            else { return callback(nil) }
            let output = AVCaptureVideoDataOutput()
            output.alwaysDiscardsLateVideoFrames = true
            output.setSampleBufferDelegate(self, queue: queue)
            guard session.canAddInput(input) else { return callback(nil) }
            session.addInput(input)
            guard session.canSetSessionPreset(.vga640x480) else { return callback(nil) }
            session.sessionPreset = .vga640x480
            guard session.canAddOutput(output) else { return callback(nil) }
            session.addOutput(output)
            rotation = .init(device: device, previewLayer: nil)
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
        if let frame = try? Observation.analyze(CIImage(cvPixelBuffer: buffer), context: context, at: now) {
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
        let permitted = await AVAudioApplication.requestRecordPermission()
        guard permitted else { return false }
        let access = await withCheckedContinuation { continuation in
            SFSpeechRecognizer.requestAuthorization { continuation.resume(returning: $0) }
        }
        return access == .authorized
    }

    func start(_ update: @escaping (String?, Bool) -> Void, failed: @escaping () -> Void) {
        queue.async {
            do { try self.begin(update) } catch { failed() }
        }
    }

    private func begin(_ update: @escaping (String?, Bool) -> Void) throws {
        guard let speech, speech.isAvailable else { throw CocoaError(.featureUnsupported) }
        let audio = AVAudioSession.sharedInstance()
        try audio.setCategory(.playAndRecord, mode: .default, options: [.defaultToSpeaker])
        try audio.setActive(true)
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
        try? AVAudioSession.sharedInstance().setActive(false, options: .notifyOthersOnDeactivation)
    }
}
