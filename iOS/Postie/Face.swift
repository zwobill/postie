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
    let expression: Expression?
    let talking: Bool
    let listening: Bool
    let gaze: CGPoint?
    @State private var look = CGPoint.zero
    @State private var start = Date.now
    @Environment(\.accessibilityReduceMotion) var reduceMotion

    var body: some View {
        TimelineView(.animation(minimumInterval: 1 / 30, paused: reduceMotion)) { tick in
            portrait(at: reduceMotion ? 0 : tick.date.timeIntervalSince(start), looking: look)
        }
        .aspectRatio(1.44, contentMode: .fit)
        .onChange(of: gaze, initial: true) { _, value in
            withAnimation(reduceMotion ? nil : .easeOut(duration: 0.23)) { look = value ?? .zero }
        }
    }

    // One drawing surface for Home-composed expressions and the offline preview.
    func portrait(at t: Double, looking look: CGPoint) -> some View {
        Canvas { ctx, size in
            let scale = min(size.width / 360, size.height / 250)
            ctx.translateBy(x: size.width / 2, y: size.height / 2)
            ctx.scaleBy(x: scale, y: scale)
            let tilt = Double(max(-10, min(10, expression?.tilt ?? 0)))
            ctx.rotate(by: .degrees(tilt * (0.95 + 0.05 * cos(t * 2))))
            ctx.translateBy(x: -180, y: -125 + sin(2.4 * t) * 2.2)
            let blinkTime = t.truncatingRemainder(dividingBy: 8.8)
            let blink = min(1, min(abs(blinkTime - 3), abs(blinkTime - 7.4)) / 0.105)
            let shift = gaze == nil ? sin(t * 1.75) * 2.6 : look.x * 14
            let lift = look.y * 10 + (listening ? -6 : 0)
            let brows = expression?.brows ?? defaultBrows
            let accent = expression?.accent ?? ([.happy, .love, .surprised].contains(mood) ? .sparkles : .none)
            for side in [-1.0, 1.0] {
                let x = 180 + 81 * side
                var tint = ctx
                if accent == .blush { tint.scaleBy(x: 1, y: 1.04) }
                else if expression != nil { tint.opacity = 0.72 }
                cheek(&tint, x: 180 + 118 * side, y: 175)
                let raised = brows == .raised || (brows == .oneUp && side > 0)
                var brow = ctx
                brow.translateBy(x: x + 6 * side, y: (raised ? 27 : 41) + lift * 0.4)
                let angle: Double = brows == .worried ? 27 : brows == .focused ? -24 : 9
                brow.rotate(by: .degrees(angle * side))
                arc(&brow, width: raised ? 35 : 31, depth: brows == .focused ? -3 : -12,
                    thickness: 6.5, color: Color(rgb: 0x774239))
                let shape = side < 0 ? expression?.left : expression?.right
                var eye = ctx
                eye.translateBy(x: x + shift, y: 115 + lift)
                if expression == nil && raised && mood == .curious { eye.scaleBy(x: 1, y: 0.84) }
                drawEye(&eye, shape ?? defaultEye, side: side, blink: blink, t: t)
            }
            mouth(&ctx, t: t, shift: shift)
            decorate(&ctx, accent, t: t, shift: shift, lift: lift)
        }
    }

    private var defaultBrows: Expression.Brows {
        switch mood {
        case .curious: return .oneUp
        case .surprised: return .raised
        case .gentle: return .worried
        default: return .soft
        }
    }

    private var defaultEye: Expression.Eye {
        switch mood {
        case .surprised: return .wide
        case .love: return .heart
        case .sleepy: return .wink
        default: return .open
        }
    }

    private func drawEye(_ ctx: inout GraphicsContext, _ shape: Expression.Eye, side: Double, blink: Double, t: Double) {
        if shape == .joy {
            ctx.translateBy(x: 0, y: 12)
            arc(&ctx, width: 66, depth: -46, thickness: 12, color: .ink)
            return
        }
        if shape == .wink || blink < 0.22 {
            ctx.rotate(by: .degrees(shape == .wink ? -side * 7 : 0))
            arc(&ctx, width: 61, depth: 26, thickness: 10, color: .ink)
            if expression != nil && shape == .wink {
                var lash = Path()
                lash.move(to: CGPoint(x: 21 * side, y: 5))
                lash.addLine(to: CGPoint(x: 36 * side, y: 14))
                ctx.stroke(lash, with: .color(.ink), style: .init(lineWidth: 6, lineCap: .round))
            }
            return
        }
        ctx.scaleBy(x: 1, y: blink)
        switch shape {
        case .heart:
            ctx.scaleBy(x: 1 + 0.045 * sin(t * 5), y: 1 + 0.045 * sin(t * 5))
            heart(&ctx)
        case .star:
            lens(&ctx, shape: shape, t: t)
            ctx.rotate(by: .degrees(6 * sin(3 * t) + 8 * side))
            var star = Path()
            for i in 0..<10 {
                let angle = Double(i) * .pi / 5 - .pi / 2
                let radius = i.isMultiple(of: 2) ? 33.0 : 17.0
                let pt = CGPoint(x: cos(angle) * radius, y: sin(angle) * radius)
                if i == 0 { star.move(to: pt) } else { star.addLine(to: pt) }
            }
            star.closeSubpath()
            ctx.fill(star, with: .linearGradient(Gradient(colors: [Color(rgb: 0xFFF9B1), Color(rgb: 0xFFAD29)]),
                                                startPoint: .init(x: 0, y: -25), endPoint: .init(x: 0, y: 25)))
            ctx.stroke(star, with: .color(Color(rgb: 0xFFCE53)), style: .init(lineWidth: 3, lineJoin: .round))
        case .spiral:
            ctx.rotate(by: .radians(side * t * 1.65))
            var coil = Path()
            coil.move(to: .zero)
            for i in 1...100 {
                let a = Double(i) * 0.151
                coil.addLine(to: CGPoint(x: cos(a) * a * 2.7, y: sin(a) * a * 2.7))
            }
            ctx.stroke(coil, with: .color(.ink), style: .init(lineWidth: 9, lineCap: .round))
        case .half:
            ctx.translateBy(x: 0, y: 8)
            ctx.rotate(by: .degrees(6 * side))
            let lid = CGRect(x: -46, y: -15, width: 92, height: 62)
            ctx.clip(to: Path(lid))
            ctx.scaleBy(x: 1, y: 0.79)
            lens(&ctx, shape: shape, t: t)
            ctx.translateBy(x: 0, y: -16)
            arc(&ctx, width: 83, depth: 0, thickness: 8, color: .ink)
        case .open, .wide:
            lens(&ctx, shape: shape, t: t)
        case .wink, .joy: break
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

    private func lens(_ ctx: inout GraphicsContext, shape: Expression.Eye, t: Double) {
        let r: CGFloat = shape == .wide ? 47 : 41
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
        if shape == .star { return }
        var highlight = ctx
        if shape == .half {
            highlight.translateBy(x: -5, y: 12)
            highlight.scaleBy(x: 0.68, y: 0.68)
        }
        highlight.translateBy(x: 1.2 * sin(t * 2), y: 0.9 * cos(t * 2))
        highlight.fill(
            Path(ellipseIn: CGRect(x: -25, y: -35, width: 26, height: 29)), with: .color(Color(rgb: 0xFFFCF3)))
        highlight.fill(Path(ellipseIn: CGRect(x: 6, y: -16, width: 11, height: 11)), with: .color(.white))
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
        let shape = expression?.mouth ?? (mood == .surprised || mood == .curious ? .oh : mood == .happy ? .grin : .smile)
        let jaw = talking ? 16 + 11 * sin(18 * t) * cos(7 * t) : 0
        switch shape {
        case .oh:
            let r: CGFloat = expression == nil && mood == .curious ? 8 : 14
            pen.fill(Path(ellipseIn: CGRect(x: -r, y: 0, width: 2 * r, height: r * 2.1 + jaw * 0.55)), with: .color(.ink))
            return
        case .cat:
            for side in [-1.0, 1.0] {
                var curl = pen
                curl.translateBy(x: 12 * side, y: 8 + jaw * 0.45)
                arc(&curl, width: 24, depth: 23, thickness: 7, color: .ink)
                for y in [0.0, 12.0] {
                    var whisker = pen
                    whisker.translateBy(x: 80 * side, y: 12 + y)
                    whisker.rotate(by: .degrees((y - 4) * side))
                    arc(&whisker, width: 24, depth: 0, thickness: 4, color: .ink.opacity(0.75))
                }
            }
            return
        case .smirk:
            pen.rotate(by: .degrees(-17))
            pen.translateBy(x: 5, y: 5)
        case .pout, .flat:
            pen.translateBy(x: 0, y: 16)
        default: break
        }
        let grin = shape == .grin || shape == .tongue
        let depth: Double = shape == .pout ? -21 : shape == .flat ? 0 : grin ? 7 : 24
        let width: Double = grin ? 58 : shape == .flat || shape == .pout ? 34 : 44
        if !talking && !grin {
            let sleepy = expression == nil && mood == .sleepy
            arc(&pen, width: sleepy ? 22 : width, depth: sleepy ? 6 : depth, thickness: 7, color: .ink)
            return
        }
        let h = talking ? jaw + 6 : 32
        var path = Path()
        path.move(to: CGPoint(x: -width / 2, y: 0))
        path.addQuadCurve(to: CGPoint(x: width / 2, y: 0), control: CGPoint(x: 0, y: depth))
        path.addCurve(to: CGPoint(x: -width / 2, y: 0),
                      control1: CGPoint(x: width * 0.46, y: h * 1.3 + depth * 0.62),
                      control2: CGPoint(x: -width * 0.46, y: h * 1.3 + depth * 0.62))
        path.closeSubpath()
        pen.fill(path, with: .color(.ink))
        pen.stroke(path, with: .color(.ink), style: StrokeStyle(lineWidth: 6, lineJoin: .round))
        if shape == .tongue {
            pen.translateBy(x: 5, y: 17 + jaw * 0.2)
            pen.rotate(by: .degrees(-10 + sin(4 * t) * 5))
            let tongue = Path(roundedRect: CGRect(x: -14, y: -4, width: 28, height: 36), cornerRadius: 14)
            pen.fill(tongue, with: .color(Color(rgb: 0xFF796E)))
            pen.stroke(tongue, with: .color(.ink), lineWidth: 4)
            pen.rotate(by: .degrees(90))
            pen.translateBy(x: 5, y: 0)
            arc(&pen, width: 12, depth: 0, thickness: 3, color: Color(rgb: 0xCA494F))
        } else {
            pen.clip(to: path)
            pen.fill(Path(ellipseIn: CGRect(x: -21, y: h * 0.54 + depth * 0.5, width: 47, height: 34)),
                     with: .color(Color(rgb: 0xFF796E)))
        }
    }

    private func decorate(_ ctx: inout GraphicsContext, _ accent: Expression.Accent, t: Double, shift: Double, lift: Double) {
        let bob = sin(t * 3)
        switch accent {
        case .none, .blush: break
        case .sparkles:
            sparkle(&ctx, at: CGPoint(x: 39, y: 80), radius: 10 + bob * 2)
            sparkle(&ctx, at: CGPoint(x: 310, y: 54), radius: 12 - bob * 2)
            sparkle(&ctx, at: CGPoint(x: 324, y: 73), radius: 5.5)
        case .hearts:
            for (x, y, s) in [(39.0, 74.0, 0.28), (315.0, 60.0, 0.35), (330.0, 88.0, 0.16)] {
                var mark = ctx
                mark.translateBy(x: x, y: y + sin(3 * t + x) * 4)
                mark.rotate(by: .degrees(x < 180 ? -17 : 18))
                mark.scaleBy(x: s, y: s)
                heart(&mark)
            }
        case .tears, .sweat:
            for side in [-1.0, 1.0] where accent == .tears || side > 0 {
                var mark = ctx
                if accent == .tears {
                    mark.translateBy(x: 180 + side * 103 + shift, y: 150 + lift + bob * 4)
                } else {
                    mark.translateBy(x: 316, y: 70 + bob * 4)
                    mark.rotate(by: .degrees(-23))
                    mark.scaleBy(x: 1.2, y: 1.2)
                }
                var drop = Path()
                drop.move(to: CGPoint(x: 0, y: -16))
                drop.addCurve(to: CGPoint(x: 0, y: 15), control1: .init(x: -4, y: -10), control2: .init(x: -21, y: 13))
                drop.addCurve(to: CGPoint(x: 0, y: -16), control1: .init(x: 21, y: 13), control2: .init(x: 4, y: -10))
                mark.fill(drop, with: .color(Color(rgb: 0x65C8F4)))
                mark.fill(Path(ellipseIn: CGRect(x: -6, y: 2, width: 5, height: 7)), with: .color(.white))
            }
        case .confetti:
            for side in [-1.0, 1.0] {
                for i in 0..<6 {
                    var ribbon = ctx
                    let phase = Double(i) * 4 + side + t * 2.5
                    let x = 180 + side * (i.isMultiple(of: 2) ? 136 : 153)
                    ribbon.translateBy(x: x + 4 * cos(phase), y: 52 + Double(i) * 27 + sin(phase) * 7)
                    ribbon.rotate(by: .radians(phase * side))
                    let color = [0xF85363, 0x5EBDB8, 0xFFAF28, 0x9976E5][i % 4]
                    ribbon.fill(Path(roundedRect: CGRect(x: -3, y: -7, width: 6, height: 14), cornerRadius: 2),
                                with: .color(Color(rgb: color)))
                }
            }
            sparkle(&ctx, at: .init(x: 180, y: 68), radius: 9 + bob * 2)
        case .zzz:
            for i in 0...2 {
                let z = Text("Z").font(.system(size: CGFloat(14 + i * 5), weight: .black, design: .rounded))
                    .foregroundColor(Color(rgb: 0x88669D))
                ctx.draw(z, at: CGPoint(x: 301 + 12 * Double(i), y: 94 - 21 * Double(i) + bob * 3))
            }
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
