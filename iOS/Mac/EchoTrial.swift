#if DEBUG
    import AVFoundation
    import SwiftUI

    extension MacHome {
        /// Play the same reference twice with no model, camera or feedback into speech.
        /// Log only aggregate input power and recognizer activity, never words or samples.
        func checkEcho(path: String, bot: Companion) async {
            status = "Checking speaker echo"
            bot.caption = "Microphone test · automatic replies paused"
            guard await Microphone.authorize(), let data = try? Data(contentsOf: URL(fileURLWithPath: path))
            else {
                NSLog("Postie echo test unavailable")
                return
            }
            let mic = Microphone()
            var callbacks = 0
            let receive: (String?, Bool) -> Void = { text, _ in
                guard let text, !text.isEmpty else { return }
                Task { @MainActor in callbacks += 1 }
            }
            mic.start(receive) { _ in }
            defer {
                mic.stop()
                NSApplication.shared.terminate(nil)
            }
            do {
                try await Task.sleep(for: .seconds(1.5))
                for useReference in [false, true] {
                    mic.newUtterance(receive)
                    callbacks = 0
                    let player = try AVAudioPlayer(data: data)
                    bot.caption = useReference ? "Checking echo cancellation" : "Measuring speaker pickup"
                    let ok = useReference ? mic.play(player) : player.play()
                    guard ok else { throw CocoaError(.fileReadUnknown) }
                    try await Task.sleep(for: .seconds(player.duration + 1.5))
                    withExtendedLifetime(player) {
                        NSLog(
                            "Postie echo check · reference %@ · %d recognition callbacks",
                            useReference ? "on" : "off", callbacks)
                    }
                }
            } catch {
                NSLog("Postie echo test incomplete")
            }
        }
    }
#endif
