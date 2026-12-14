import SwiftUI

extension Color {
    init(rgb: Int) {
        self.init(red: Double(rgb >> 16) / 255, green: Double(rgb >> 8 & 255) / 255, blue: Double(rgb & 255) / 255)
    }
    static let ink = Color(rgb: 0x43251F)
    static let poppy = Color(rgb: 0xFA5946)
}

struct Face: View {
    let mood: Mood
    let talking: Bool
    let listening: Bool
    let gaze: CGPoint?
    @State private var look = CGPoint.zero
    @State private var start = Date.now
    @Environment(\.accessibilityReduceMotion) var reduceMotion

    var body: some View {
        TimelineView(.animation(minimumInterval: 1 / 30, paused: reduceMotion)) { tick in
            let t = reduceMotion ? 0 : tick.date.timeIntervalSince(start)
            Canvas { ctx, size in
                let scale = min(size.width / 360, size.height / 250)
                ctx.translateBy(x: size.width / 2, y: size.height / 2)
                ctx.scaleBy(x: scale, y: scale)
                ctx.translateBy(x: -180, y: -125 + sin(2.4 * t) * 2.2)
                let blinkTime = t.truncatingRemainder(dividingBy: 8.8)
                let blink = min(1, min(abs(blinkTime - 3), abs(blinkTime - 7.4)) / 0.105)
                let shift = gaze == nil ? sin(t * 1.75) * 2.6 : look.x * 14
                let lift = look.y * 10 + (listening ? -6 : 0)
                for side in [-1.0, 1.0] {
                    let x = 180 + 81 * side
                    cheek(&ctx, x: 180 + 118 * side, y: 175)
                    let inquisitive = mood == .curious && side == 1
                    var brow = ctx
                    brow.translateBy(
                        x: x + 6 * side, y: (inquisitive || mood == .surprised ? 27 : 41) + lift * 0.4)
                    brow.rotate(by: .degrees((mood == .gentle ? 21 : 9) * side))
                    arc(&brow, width: 31, depth: -12, thickness: 6.5, color: Color(rgb: 0x774239))
                    var eye = ctx
                    eye.translateBy(x: x + shift, y: 115 + lift)
                    if mood == .sleepy || blink < 0.22 {
                        arc(&eye, width: 61, depth: 28, thickness: 10, color: .ink)
                    } else {
                        eye.scaleBy(x: 1, y: blink * (inquisitive ? 0.84 : 1))
                        if mood == .love {
                            heart(&eye)
                        } else {
                            lens(&eye, t: t)
                        }
                    }
                }
                mouth(&ctx, t: t, shift: shift)
                if mood == .happy || mood == .love || mood == .surprised {
                    sparkle(&ctx, at: CGPoint(x: 39, y: 80), radius: 10 + sin(t * 3) * 2)
                    sparkle(&ctx, at: CGPoint(x: 310, y: 54), radius: 12 - sin(t * 3) * 2)
                    sparkle(&ctx, at: CGPoint(x: 324, y: 73), radius: 5.5)
                }
            }
        }
        .aspectRatio(1.44, contentMode: .fit)
        .onChange(of: gaze, initial: true) { _, value in
            withAnimation(.easeOut(duration: 0.23)) { look = value ?? .zero }
        }
    }

    private func arc(
        _ ctx: inout GraphicsContext, width: CGFloat, depth: CGFloat, thickness: CGFloat, color: Color
    ) {
        var line = Path()
        line.move(to: CGPoint(x: -width / 2, y: 0))
        line.addQuadCurve(to: CGPoint(x: width / 2, y: 0), control: CGPoint(x: 0, y: depth))
        ctx.stroke(line, with: .color(color), style: StrokeStyle(lineWidth: thickness, lineCap: .round))
    }

    private func lens(_ ctx: inout GraphicsContext, t: Double) {
        let r: CGFloat = mood == .surprised ? 47 : 41
        let eye = Path(ellipseIn: CGRect(x: -r, y: -50, width: 2 * r, height: 100))
        ctx.fill(
            eye,
            with: .linearGradient(
                Gradient(colors: [Color(rgb: 0x442326), Color(rgb: 0x24131A), Color(rgb: 0x663524)]),
                startPoint: CGPoint(x: 0, y: -50), endPoint: CGPoint(x: 0, y: 49)))
        ctx.stroke(eye, with: .color(Color(rgb: 0x351B1A)), lineWidth: 3)
        var gleam = ctx
        gleam.translateBy(x: 0, y: 30)
        arc(&gleam, width: 41, depth: 19, thickness: 4, color: Color(rgb: 0xFFAE67).opacity(0.53))
        ctx.translateBy(x: 1.2 * sin(t * 2), y: 0.9 * cos(t * 2))
        ctx.fill(
            Path(ellipseIn: CGRect(x: -25, y: -35, width: 26, height: 29)), with: .color(Color(rgb: 0xFFFCF3)))
        ctx.fill(Path(ellipseIn: CGRect(x: 6, y: -16, width: 11, height: 11)), with: .color(.white))
    }

    private func heart(_ ctx: inout GraphicsContext) {
        var path = Path()
        path.move(to: CGPoint(x: 0, y: 42))
        path.addCurve(
            to: CGPoint(x: 0, y: -29), control1: CGPoint(x: -90, y: -8), control2: CGPoint(x: -29, y: -72))
        path.addCurve(to: CGPoint(x: 0, y: 42), control1: CGPoint(x: 29, y: -72), control2: CGPoint(x: 90, y: -8))
        ctx.fill(
            path,
            with: .linearGradient(
                Gradient(colors: [.poppy, Color(rgb: 0xE62951)]), startPoint: CGPoint(x: 0, y: -40),
                endPoint: CGPoint(x: 0, y: 42)))
        ctx.fill(
            Path(ellipseIn: CGRect(x: -30, y: -29, width: 13, height: 13)), with: .color(.white.opacity(0.85)))
    }

    private func cheek(_ ctx: inout GraphicsContext, x: CGFloat, y: CGFloat) {
        var blush = ctx
        blush.translateBy(x: x, y: y)
        blush.scaleBy(x: 1, y: 0.57)
        let pink = Color(rgb: 0xFF8068)
        blush.fill(
            Path(ellipseIn: CGRect(x: -45, y: -45, width: 90, height: 90)),
            with: .radialGradient(
                Gradient(colors: [pink.opacity(0.76), pink.opacity(0.41), pink.opacity(0)]), center: .zero,
                startRadius: 5, endRadius: 45))
        for offset in [-8.0, 2, 12] {
            var line = Path()
            line.move(to: CGPoint(x: x + offset, y: y - 4))
            line.addLine(to: CGPoint(x: x + offset - 5, y: y + 4))
            ctx.stroke(line, with: .color(.white.opacity(0.67)), style: StrokeStyle(lineWidth: 3, lineCap: .round))
        }
    }

    private func mouth(_ ctx: inout GraphicsContext, t: Double, shift: CGFloat) {
        var pen = ctx
        pen.translateBy(x: 180 + shift * 0.6, y: 166)
        if !talking && (mood == .surprised || mood == .curious) {
            let r: CGFloat = mood == .surprised ? 15 : 8
            pen.fill(Path(ellipseIn: CGRect(x: -r, y: 0, width: 2 * r, height: 2.3 * r)), with: .color(.ink))
        } else if !talking && mood != .happy {
            arc(&pen, width: mood == .sleepy ? 22 : 44, depth: mood == .sleepy ? 6 : 24, thickness: 7, color: .ink)
        } else {
            let h = talking ? 22 + 15 * sin(18 * t) * cos(7 * t) : 32
            var path = Path()
            path.move(to: CGPoint(x: -27, y: 0))
            path.addQuadCurve(to: CGPoint(x: 27, y: 0), control: CGPoint(x: 0, y: 8))
            path.addCurve(
                to: CGPoint(x: -27, y: 0), control1: CGPoint(x: 24, y: h * 1.38),
                control2: CGPoint(x: -24, y: h * 1.38))
            path.closeSubpath()
            pen.fill(path, with: .color(.ink))
            pen.stroke(path, with: .color(.ink), style: StrokeStyle(lineWidth: 6, lineJoin: .round))
            pen.clip(to: path)
            pen.fill(
                Path(ellipseIn: CGRect(x: -21, y: h * 0.52, width: 47, height: 34)),
                with: .color(Color(rgb: 0xFF796E)))
        }
    }

    private func sparkle(_ ctx: inout GraphicsContext, at point: CGPoint, radius: CGFloat) {
        var path = Path()
        path.move(to: CGPoint(x: radius * 0.8, y: 0))
        for pt in [
            CGPoint(x: 0, y: radius), CGPoint(x: -radius * 0.8, y: 0), CGPoint(x: 0, y: -radius),
            CGPoint(x: radius * 0.8, y: 0),
        ] {
            path.addQuadCurve(to: pt, control: .zero)
        }
        var star = ctx
        star.translateBy(x: point.x, y: point.y)
        star.fill(path, with: .color(Color(rgb: 0xFFAB32)))
    }
}

/// Green requires recent audio samples, independent of the conversation phase.
struct MicMeter: View {
    let enabled: Bool
    let level: Int?

    var body: some View {
        let online = enabled && level != nil
        HStack(spacing: 5) {
            Image(systemName: enabled ? "mic.fill" : "mic.slash.fill")
            Text(enabled ? (online ? "Mic on" : "Connecting") : "Mic off")
            if let level, enabled {
                HStack(alignment: .center, spacing: 2) {
                    ForEach(0..<5) { bar in
                        Capsule().opacity(bar < level ? 1 : 0.22)
                            .frame(width: 3, height: CGFloat(5 + bar * 2))
                    }
                }
            }
        }
        .font(.system(size: 12, weight: .bold, design: .rounded))
        .foregroundStyle(online ? Color(rgb: 0x267259) : Color(rgb: 0x895342))
        .padding(.horizontal, 10).padding(.vertical, 6)
        .background(.white.opacity(0.72), in: Capsule())
        .accessibilityElement(children: .combine)
        .allowsHitTesting(false)
    }
}
