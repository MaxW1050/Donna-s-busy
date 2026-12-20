import SwiftUI

/// A hyperlink the way the site draws every one: muted text with a faint dashed line under it.
struct DashedLink: View {
    let title: String
    let url: String?
    var size: CGFloat = 14
    var weight: Font.Weight = .regular

    var body: some View {
        if let url, let destination = URL(string: url) {
            Link(destination: destination) {
                label
            }
        } else {
            label
        }
    }

    private var label: some View {
        Text(title)
            .font(Theme.font(size, weight, relativeTo: .subheadline))
            .foregroundStyle(Theme.muted)
            .overlay(alignment: .bottom) {
                DashedLine()
                    .stroke(Theme.muted.opacity(0.4), style: StrokeStyle(lineWidth: 1, dash: [3, 2]))
                    .frame(height: 1)
            }
    }
}
