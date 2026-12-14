import SwiftUI

struct ActionView: View {
    @ObservedObject var bot: Companion
    let action: ActionCard
    var body: some View {
        VStack(spacing: 8) {
            Text(action.detail)
                .font(.callout).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true)
            HStack(spacing: 16) {
                Button("Cancel") { bot.dismissAction() }.buttonStyle(.borderless)
                Button(action.button) { bot.approve(action) }
                    .buttonStyle(.borderedProminent).tint(Color(rgb: 0x267259))
            }
        }
        .foregroundStyle(Color.ink)
        .padding(12)
        .frame(maxWidth: 460)
        .background(.white.opacity(0.96), in: RoundedRectangle(cornerRadius: 20))
    }
}
