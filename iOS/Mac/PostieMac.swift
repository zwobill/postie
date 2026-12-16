import AVFoundation
import SwiftUI

@main
struct PostieMac: App {
    @NSApplicationDelegateAdaptor(AppDelegate.self) var delegate
    var body: some Scene {
        Window("Postie", id: "desk") {
            Desk()
                .preferredColorScheme(.light)
                .fontDesign(.rounded)
        }
        .windowStyle(.hiddenTitleBar)
        .defaultSize(width: 690, height: 580)
        .windowResizability(.contentMinSize)
    }
}

final class AppDelegate: NSObject, NSApplicationDelegate {
    func applicationDidFinishLaunching(_ notification: Notification) {
        NSApplication.shared.applicationIconImage = NSImage(named: "Postie")
        NSApplication.shared.activate(ignoringOtherApps: true)
    }

    func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
}

/// The Mac app owns only the bridge process that it starts.
@MainActor
final class MacHome: ObservableObject {
    private var process: Process?
    private var lifetime: Pipe?
    @Published var pairingCode = ""
    @Published var needsCode = false
    var home: Home { Home(host: "127.0.0.1", code: pairingCode) }
    @Published var status = "Starting Postie Home…"
    @Published var error: String?

    func connect() async throws -> String {
        do {
            return try await home.connect()
        } catch let error as Home.Failure {
            // An existing Home owns this port. Do not start a competing process.
            throw error
        } catch let error as URLError where error.code == .cannotConnectToHost {
            pairingCode = ""
        }
        guard let script = Bundle.main.url(forResource: "server", withExtension: "py") else {
            throw CocoaError(.fileNoSuchFile)
        }
        let child = Process()
        let candidates = [NSHomeDirectory() + "/.local/bin/uv", "/opt/homebrew/bin/uv", "/usr/local/bin/uv"]
        guard let uv = candidates.first(where: { FileManager.default.isExecutableFile(atPath: $0) }) else {
            throw CocoaError(.fileNoSuchFile)
        }
        child.executableURL = URL(fileURLWithPath: uv)
        child.arguments = ["run", "--no-project", "--script", script.path, "--exit-on-eof"]
        lifetime = Pipe()
        child.standardInput = lifetime
        try child.run()
        process = child
        for _ in 0..<60 {
            try await Task.sleep(for: .milliseconds(350))
            if let model = try? await home.connect() { return model }
            if !child.isRunning { break }
        }
        throw Home.Failure.failed
    }

    func quit() {
        try? lifetime?.fileHandleForWriting.close()
        lifetime = nil
        process = nil
    }

    func start(_ bot: Companion) async {
        #if DEBUG
            if let file = ProcessInfo.processInfo.environment["POSTIE_ECHO_TEST_WAV"] {
                await checkEcho(path: file, bot: bot)
                return
            }
        #endif
        error = nil
        needsCode = false
        status = "Starting Postie Home…"
        do {
            let model = try await connect()
            NSLog("Postie Home connected to %@", model)
            bot.configure(home, model: model)
            bot.setMic(true)
            status = "Waiting for camera access"
            NSLog("Postie requesting camera access")
            let video = await AVCaptureDevice.requestAccess(for: .video)
            NSLog("Postie camera permission %@", video ? "allowed" : "denied")
            if video { bot.toggleCamera() }
            if !video {
                bot.notice =
                    "Allow Camera, Microphone and Speech Recognition for Postie in System Settings → Privacy & Security, then reopen the app."
            }
            status = model == "gemini-4-hydrogen" ? "Gemini 4 Hydrogen" : model
        } catch Home.Failure.pairing {
            needsCode = true
            self.error = "Enter the pairing code from the running Postie Home."
        } catch {
            quit()
            self.error = "Check Google ADC, the uv installation and port 8765."
            NSLog("Postie Home failed %@", error.localizedDescription)
        }
    }
}

struct Desk: View {
    @StateObject private var bot = Companion()
    @StateObject private var bridge = MacHome()
    @State private var input = ""
    @State private var recording = ""
    @State private var keyboard = false
    @State private var launchID = 0
    @FocusState private var focused: Bool

    var body: some View {
        ZStack {
            LinearGradient(
                colors: [Color(rgb: 0xFFF7DE), Color(rgb: 0xFFE8BD), Color(rgb: 0xFFD9AC)],
                startPoint: .top, endPoint: .bottom
            ).ignoresSafeArea()
            VStack(spacing: 8) {
                HStack(spacing: 9) {
                    Image(systemName: "envelope.fill")
                        .foregroundStyle(Color.poppy)
                        .font(.system(size: 22, weight: .heavy))
                        .overlay(Image(systemName: "heart.fill").font(.system(size: 11)).foregroundStyle(.white))
                        .rotationEffect(.degrees(-12))
                    Text("postie").font(.system(size: 27, weight: .black, design: .rounded)).tracking(-1)
                    Spacer()
                    if bot.live { MicMeter(enabled: bot.micEnabled, level: bot.micLevel) }
                    Circle().fill(bot.live ? Color(rgb: 0x358564) : .orange).frame(width: 9, height: 9)
                    VStack(alignment: .trailing, spacing: 2) {
                        Text(bridge.status).font(.system(size: 14, weight: .bold))
                        if let voice = bot.voiceName, bot.voice {
                            Text("AI voice · " + voice).font(.caption).foregroundStyle(.secondary)
                        }
                    }
                }
                .padding(.horizontal, 8)
                if !recording.isEmpty {
                    Button {
                        if let folder = RoomRecording.shared?.root { NSWorkspace.shared.open(folder) }
                    } label: {
                        Label(recording, systemImage: "record.circle.fill")
                            .font(.callout.weight(.semibold)).foregroundStyle(Color.red)
                    }
                    .buttonStyle(.plain)
                    .help("Open local recordings. All room audio is saved while the microphone is on.")
                }
                Face(
                    mood: bot.mood, expression: bot.expression, talking: bot.phase == .speaking, listening: bot.listening,
                    gaze: bot.gaze
                )
                .frame(maxWidth: .infinity, maxHeight: .infinity)
                .contentShape(Rectangle())
                .onTapGesture { bot.nextFace() }
                .accessibilityLabel("Postie’s face")
                .accessibilityValue(bot.faceDescription)
                if let error = bridge.error {
                    Text(error)
                    if bridge.needsCode {
                        SecureField("Pairing code", text: $bridge.pairingCode)
                            .frame(maxWidth: 220).onSubmit { launchID += 1 }
                    }
                    Button(bridge.needsCode ? "Connect" : "Retry") { launchID += 1 }
                } else if keyboard {
                    TextField("Ask Postie", text: $input)
                        .textFieldStyle(.roundedBorder)
                        .font(.title3)
                        .focused($focused)
                        .onSubmit {
                            bot.ask(input)
                            input = ""
                            showKeyboard(false)
                        }
                        .onExitCommand { showKeyboard(false) }
                        .padding(.horizontal, 30)
                } else {
                    Text(bot.caption.isEmpty ? "I’m here." : bot.caption)
                        .font(.system(size: 26, weight: .bold, design: .rounded))
                        .minimumScaleFactor(0.62).lineLimit(3).multilineTextAlignment(.center)
                        .frame(maxWidth: .infinity, minHeight: 34)
                }
                if let action = bot.action, !keyboard { ActionView(bot: bot, action: action) }
                Text(bot.live ? bot.hint.replacingOccurrences(of: "Tap", with: "Click") : "Connecting…")
                    .font(.system(size: 15, weight: .medium))
                    .foregroundStyle(Color(rgb: 0x895342))
                HStack(spacing: 18) {
                    action(bot.voice ? "speaker.wave.2.fill" : "speaker.slash.fill", "Toggle sound") {
                        bot.interrupt()
                        bot.voice.toggle()
                    }
                    action(bot.watching ? "video.fill" : "video.slash", "Toggle camera", active: bot.watching) {
                        bot.toggleCamera()
                    }
                    action(bot.phase == .idle ? "mic.fill" : "stop.fill", "Talk or stop", primary: true) {
                        showKeyboard(false)
                        bot.micTapped()
                    }
                    action("keyboard", "Type a message", active: keyboard) {
                        if bot.phase != .idle { bot.interrupt() }
                        showKeyboard(!keyboard)
                    }
                    action(
                        bot.micEnabled ? "waveform" : "mic.slash",
                        bot.micEnabled ? "Turn microphone off" : "Turn microphone on", active: bot.micEnabled
                    ) {
                        bot.setMic(!bot.micEnabled)
                    }
                }.padding(.top, 9).disabled(!bot.live)
            }
            .foregroundStyle(Color.ink)
            .padding(.horizontal, 26).padding(.top, 15).padding(.bottom, 24)
        }
        .frame(minWidth: 480, minHeight: 465)
        .task(id: launchID) { await bridge.start(bot) }
        .onReceive(NotificationCenter.default.publisher(for: RoomRecording.changed)) { notification in
            recording = notification.object as? String ?? ""
        }
        .onChange(of: bot.phase) { _, value in
            RoomRecording.shared?.marker(String(describing: value))
            NSLog("Postie state %@", String(describing: value))
        }
        .onChange(of: bot.notice) { _, message in
            if let message { NSLog("Postie notice %@", message) }
        }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.willTerminateNotification)) { _ in
            bot.setMic(false)
            bot.cameraOff()
            RoomRecording.shared?.stop()
            bridge.quit()
        }
        .onDisappear {
            bot.setMic(false)
            bot.cameraOff()
            bridge.quit()
        }
        .alert("Postie", isPresented: Binding(get: { bot.notice != nil }, set: { if !$0 { bot.notice = nil } })) {
            Button("OK") { bot.notice = nil }
        } message: {
            Text(bot.notice ?? "")
        }
    }

    private func showKeyboard(_ visible: Bool) {
        keyboard = visible
        bot.editing = visible
        focused = visible
    }

    private func action(
        _ image: String, _ label: String, primary: Bool = false, active: Bool = false,
        perform: @escaping () -> Void
    ) -> some View {
        Button(action: perform) {
            Image(systemName: image)
                .font(.system(size: primary ? 26 : 18, weight: .semibold))
                .foregroundStyle((primary || active) ? Color.white : .ink)
                .frame(width: primary ? 66 : 46, height: primary ? 66 : 46)
                .background(
                    primary ? Color.poppy : active ? Color(rgb: 0x33836A) : .white.opacity(0.72), in: Circle()
                )
                .shadow(color: Color.ink.opacity(0.07), radius: 6, y: 4)
        }
        .buttonStyle(.plain)
        .accessibilityLabel(label)
        .help(label)
    }
}
