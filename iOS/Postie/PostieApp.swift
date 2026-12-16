import AVFoundation
import SwiftUI

@main
struct PostieApp: App {
    var body: some Scene {
        WindowGroup {
            Room()
                .preferredColorScheme(.light)
                .tint(.poppy)
                .fontDesign(.rounded)
        }
    }
}

struct Room: View {
    enum Sheet: String, Identifiable {
        case settings, keyboard
        var id: String { rawValue }
    }

    @Environment(\.scenePhase) private var scene
    @StateObject private var bot = Companion()
    @State private var sheet: Sheet?
    @State private var controls = true
    @State private var reset = 0
    @State private var showReply = false
    @State private var restoreMic = false
    @State private var restoreCamera = false

    var body: some View {
        GeometryReader { geo in
            let wide = geo.size.width > geo.size.height
            let show = !wide || controls
            ZStack {
                LinearGradient(
                    colors: [Color(rgb: 0xFFF7DE), Color(rgb: 0xFFE8BD), Color(rgb: 0xFFD9AC)], startPoint: .top,
                    endPoint: .bottom
                )
                .ignoresSafeArea()
                RadialGradient(
                    colors: [.white.opacity(0.33), .clear], center: .center, startRadius: 15,
                    endRadius: geo.size.width * 0.62
                )
                .ignoresSafeArea()
                Button {
                    if !wide || controls || bot.phase != .idle { bot.nextFace() }
                    reveal()
                } label: {
                    Face(
                        mood: bot.mood, expression: bot.expression, talking: bot.phase == .speaking, listening: bot.listening,
                        gaze: bot.gaze
                    )
                    .padding(.horizontal, wide ? 42 : 5)
                    .padding(.vertical, wide ? 0 : 12)
                    .frame(
                        maxWidth: .infinity,
                        maxHeight: wide ? geo.size.height * (show ? 0.77 : 1.11) : geo.size.height * 0.55
                    )
                    .offset(y: wide ? (show ? -18 : 10) : -geo.size.height * 0.065)
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .accessibilityLabel("Postie’s face")
                .accessibilityValue(bot.faceDescription)
                .accessibilityIdentifier("face")
                if show {
                    VStack {
                        header
                        Spacer()
                        if wide {
                            HStack(spacing: 20) {
                                caption(wide: true)
                                controlsRow(wide: true)
                            }.padding(.horizontal, 18)
                        } else {
                            VStack(spacing: min(40, geo.size.height * 0.044)) {
                                caption(wide: false)
                                controlsRow(wide: false)
                            }
                            .padding(.bottom, geo.size.height * 0.046)
                        }
                    }
                    .padding(.top, wide ? 4 : 14)
                    .padding(.horizontal, wide ? 0 : 20)
                    .transition(.opacity)
                } else if bot.phase != .idle || showReply {
                    Text(bot.caption)
                        .font(.headline).lineLimit(2)
                        .multilineTextAlignment(.center)
                        .padding(.horizontal, 15).padding(.vertical, 7)
                        .background(.white.opacity(0.84), in: Capsule())
                        .frame(maxHeight: .infinity, alignment: .bottom)
                        .allowsHitTesting(false)
                }
                if bot.live {
                    MicMeter(enabled: bot.micEnabled, level: bot.micLevel)
                        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .top)
                        .padding(.top, show && !wide ? 58 : 6)
                        .allowsHitTesting(false)
                }
                if let action = bot.action {
                    ActionView(bot: bot, action: action).padding(.horizontal, 20)
                }
            }
            .foregroundStyle(Color.ink)
            .onChange(of: wide, initial: true) { _, _ in reveal() }
            .task(id: bot.caption) {
                showReply = wide && !bot.voice && !bot.caption.isEmpty && bot.phase == .idle
                guard showReply else { return }
                do { try await Task.sleep(for: .seconds(8)) } catch { return }
                showReply = false
            }
            .task(id: reset) {
                guard wide else { return }
                do { try await Task.sleep(for: .seconds(4)) } catch { return }
                withAnimation(.easeInOut(duration: 0.4)) { controls = false }
            }
        }
        .statusBarHidden(true)
        .persistentSystemOverlays(.hidden)
        .sheet(
            item: $sheet,
            onDismiss: {
                bot.editing = false
                reveal()
            }
        ) { detail in
            switch detail {
            case .keyboard: QuestionForm(bot: bot)
            case .settings: Preferences(bot: bot)
            }
        }
        .onChange(of: scene) { _, phase in
            bot.foreground = phase == .active
            if phase == .background {
                restoreMic = restoreMic || (bot.live && bot.micEnabled)
                restoreCamera = bot.live && bot.watching
                bot.setMic(false)
                bot.cameraOff()
            } else if phase == .active {
                if restoreMic { bot.setMic(true) }
                if restoreCamera && !bot.watching { bot.toggleCamera() }
                restoreMic = false
                restoreCamera = false
            }
        }
        .onReceive(NotificationCenter.default.publisher(for: AVAudioSession.interruptionNotification)) { event in
            if (event.userInfo?[AVAudioSessionInterruptionTypeKey] as? UInt)
                == AVAudioSession.InterruptionType.began.rawValue
            {
                restoreMic = restoreMic || bot.micEnabled
                bot.setMic(false)
                bot.interrupt()
            } else if restoreMic && scene == .active {
                restoreMic = false
                bot.setMic(true)
            }
        }
        .alert("Postie", isPresented: Binding(get: { bot.notice != nil }, set: { if !$0 { bot.notice = nil } })) {
            Button("OK") { bot.notice = nil }
        } message: {
            Text(bot.notice ?? "")
        }
    }

    private func reveal() {
        controls = true
        reset += 1
    }

    private func show(_ detail: Sheet) {
        if bot.phase != .idle { bot.interrupt() }
        bot.editing = true
        sheet = detail
    }

    private var header: some View {
        HStack(spacing: 10) {
            Button {
                show(.settings)
            } label: {
                HStack(spacing: 7) {
                    Image(systemName: "envelope.fill")
                        .font(.system(size: 21, weight: .heavy))
                        .foregroundStyle(Color.poppy)
                        .overlay(
                            Image(systemName: "heart.fill").font(.system(size: 10)).foregroundStyle(.white).offset(
                                y: 1)
                        )
                        .rotationEffect(.degrees(-12))
                    Text("postie").font(.system(size: 26, weight: .black, design: .rounded)).tracking(-1.1)
                    Text(bot.live ? "Home" : "Preview")
                        .font(.system(size: 12, weight: .bold, design: .rounded))
                        .foregroundStyle(bot.live ? Color(rgb: 0x267259) : Color(rgb: 0x8C5440))
                        .padding(.horizontal, 9).padding(.vertical, 5)
                        .background(.white.opacity(0.6), in: Capsule())
                        .accessibilityIdentifier("mode")
                }
            }.accessibilityLabel(bot.live ? "Postie Home" : "Preview")
            Spacer()
            circle(bot.voice ? "speaker.wave.2.fill" : "speaker.slash.fill", bot.voice ? "Mute" : "Unmute", 43) {
                if bot.phase != .idle { bot.interrupt() }
                bot.voice.toggle()
            }
            circle("slider.horizontal.3", "Settings", 43) { show(.settings) }
        }
        .buttonStyle(.plain)
    }

    private func caption(wide: Bool) -> some View {
        VStack(spacing: 8) {
            Text(bot.caption.isEmpty ? "I’m here." : bot.caption)
                .font(.system(size: wide ? 19 : 29, weight: .bold, design: .rounded))
                .tracking(-0.6)
                .lineLimit(wide ? 2 : 4).minimumScaleFactor(0.58)
                .multilineTextAlignment(.center)
                .accessibilityIdentifier("caption")
            if !wide {
                Text(
                    bot.phase == .speaking && bot.live
                        ? "AI voice · " + (bot.voiceName ?? "Postie") + " · Tap to stop" : bot.hint
                )
                .font(.system(size: 16, weight: .medium, design: .rounded))
                .foregroundStyle(Color(rgb: 0x895342))
                .accessibilityIdentifier("hint")
            }
        }
        .frame(maxWidth: .infinity)
    }

    private func controlsRow(wide: Bool) -> some View {
        HStack(spacing: wide ? 17 : 29) {
            circle(
                bot.watching ? "video.fill" : "video", bot.watching ? "Turn camera off" : "Turn camera on",
                wide ? 46 : 60, on: bot.watching
            ) {
                bot.toggleCamera()
            }
            Button {
                bot.micTapped()
                reveal()
            } label: {
                let size: CGFloat = wide ? 56 : 84
                let active = bot.phase != .idle
                ZStack {
                    Circle().fill(Color.poppy.opacity(0.14)).padding(-9)
                    Circle().fill(
                        .linearGradient(
                            colors: [Color(rgb: 0xFF7959), Color(rgb: 0xF14439)], startPoint: .top,
                            endPoint: .bottom)
                    )
                    .shadow(color: Color(rgb: 0xAC4224).opacity(0.22), radius: 8, y: 6)
                    Image(systemName: active ? "stop.fill" : bot.live ? "mic.fill" : "face.smiling")
                        .font(.system(size: size * 0.4, weight: .medium))
                        .foregroundStyle(.white)
                }.frame(width: size, height: size)
            }
            .accessibilityLabel(bot.phase == .idle ? (bot.live ? "Talk" : "Next expression") : bot.phase == .listening ? "Finish" : "Stop")
            circle("keyboard", "Type a question", wide ? 46 : 60) { show(.keyboard) }
        }
        .buttonStyle(.plain)
    }

    private func circle(
        _ symbol: String, _ label: String, _ size: CGFloat, on: Bool = false, action: @escaping () -> Void
    ) -> some View {
        Button {
            action()
            reveal()
        } label: {
            Image(systemName: symbol)
                .font(.system(size: size * 0.4, weight: .semibold))
                .foregroundStyle(on ? Color.white : .ink)
                .frame(width: size, height: size)
                .background(on ? Color(rgb: 0x33836A) : .white.opacity(0.72), in: Circle())
                .shadow(color: Color.ink.opacity(0.055), radius: 6, y: 4)
        }
        .accessibilityLabel(label)
    }
}

struct QuestionForm: View {
    @Environment(\.dismiss) var dismiss
    @ObservedObject var bot: Companion
    @State private var text = ""
    @FocusState private var focused: Bool
    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 18) {
                if bot.live {
                    HStack {
                        TextField("Say something…", text: $text)
                            .accessibilityIdentifier("message")
                            .focused($focused)
                            .submitLabel(.send)
                            .onSubmit { send() }
                        Button(action: send) {
                            Image(systemName: "arrow.up.circle.fill").font(.largeTitle)
                        }
                        .accessibilityLabel("Send")
                        .accessibilityIdentifier("sendMessage")
                        .disabled(text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                    }
                    .padding(12).background(.quaternary, in: RoundedRectangle(cornerRadius: 19))
                } else {
                    HStack {
                        Button("Show me hearts") { demo(.love, "This is the heart expression. Tap Stop to interrupt this voice sample.") }
                        Button("Surprise me") { demo(.surprised, "Oh! You got me!") }
                        Button("Sleepy") { demo(.sleepy, "Five more minutes…") }
                    }
                    .font(.footnote.bold()).buttonStyle(.bordered).buttonBorderShape(.capsule)
                }
                Spacer()
            }
            .padding()
            .navigationTitle(bot.live ? "Ask Postie" : "Try an expression")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { Button("Cancel") { dismiss() } }
            .onAppear { focused = true }
        }.presentationDetents([.height(230), .large])
    }
    private func demo(_ mood: Mood, _ caption: String) {
        dismiss()
        bot.previewFace(mood, caption: caption)
    }
    private func send() {
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else { return }
        dismiss()
        bot.ask(text)
    }
}

struct Preferences: View {
    @Environment(\.dismiss) var dismiss
    @ObservedObject var bot: Companion
    #if targetEnvironment(simulator)
        @AppStorage("host") private var host = "127.0.0.1"
    #else
        @AppStorage("host") private var host = ""
    #endif
    @State private var code = ""
    @State private var error: String?
    @State private var busy = false
    @State private var connection: Task<Void, Never>?

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    if let model = bot.model {
                        Label(model, systemImage: "checkmark.circle.fill").foregroundStyle(.green)
                        Text(host)
                        Button("Disconnect and use preview") { bot.configure(nil, model: nil) }
                    } else {
                        TextField("Mac name, e.g. studio.local", text: $host)
                            .textInputAutocapitalization(.never).autocorrectionDisabled()
                            .keyboardType(.URL).accessibilityIdentifier("host")
                        TextField("Pairing code", text: $code)
                            .textInputAutocapitalization(.never).autocorrectionDisabled()
                        Button(busy ? "Connecting…" : "Connect to Home") { connect() }
                            .disabled(busy || host.isEmpty)
                        if let error { Text(error).foregroundStyle(.red).font(.footnote) }
                    }
                } header: {
                    Text("Postie Home")
                } footer: {
                    Text(
                        bot.live
                            ? "The Mac sends your words, recent replies and a camera snapshot when available to the online model."
                            : "Preview shows face and voice samples. For live conversation, run Start Postie Home on your Mac and enter the address and code it shows."
                    )
                }
                Section {
                    Toggle("Speak replies", isOn: $bot.voice)
                    Toggle("Keep microphone on", isOn: Binding(get: { bot.micEnabled }, set: { bot.setMic($0) }))
                        .disabled(!bot.live)
                } header: {
                    Text("Conversation")
                } footer: {
                    Text(
                        "Start with “Postie” or “Hey Postie”, or tap to talk. While Listening appears, follow up without the name. Say “stop” to interrupt. Mute to pause spoken offers."
                    )
                }
                Section("Desk mode") {
                    Label(
                        "Rotate your iPhone sideways. Controls fade away after four seconds. Tap to bring them back.",
                        systemImage: "iphone.landscape")
                }
            }
            .navigationTitle("Settings")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { Button("Done") { dismiss() } }
            .onDisappear { connection?.cancel() }
        }
    }

    private func connect() {
        let home = Home(
            host: host.trimmingCharacters(in: .whitespacesAndNewlines),
            code: code.trimmingCharacters(in: .whitespacesAndNewlines))
        busy = true
        error = nil
        connection = Task {
            defer { busy = false }
            do {
                let model = try await home.connect()
                guard !Task.isCancelled else { return }
                bot.configure(home, model: model)
                #if !targetEnvironment(simulator)
                    bot.setMic(true)
                    if !bot.watching { bot.toggleCamera() }
                #endif
                dismiss()
            } catch { self.error = error.localizedDescription }
        }
    }
}
