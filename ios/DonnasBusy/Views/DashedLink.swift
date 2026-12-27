import DonnaCore
import SwiftUI

/// A hyperlink the way the site draws every one: muted text with a faint dashed line under it.
/// The tap area is at least 44 points tall without taking more room in the layout.
/// An address that is not a secure web page (SafeLink) is drawn as plain text.
struct DashedLink: View {
    let title: String
    let url: String?
    var size: CGFloat = 14
    var weight: Font.Weight = .regular

    var body: some View {
        if let destination = SafeLink.url(url) {
            Link(destination: destination) {
                tappableLabel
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

    /// Padding makes the tap area taller; the same amount of negative padding gives the room back.
    private var tappableLabel: some View {
        label
            .padding(.vertical, 14)
            .contentShape(.rect)
            .padding(.vertical, -14)
    }
}
