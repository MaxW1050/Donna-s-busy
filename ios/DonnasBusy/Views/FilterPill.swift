import SwiftUI

/// The rounded menu button for a filter. The info sheet shows the same one as a picture of the control.
struct FilterPill: View {
    let title: String
    var outline = Theme.line

    var body: some View {
        HStack(spacing: 8) {
            Text(title)
            Image(systemName: "chevron.down")
                .imageScale(.small)
                .foregroundStyle(Theme.muted)
        }
        .font(Theme.font(15, .regular, relativeTo: .subheadline))
        .foregroundStyle(Theme.ink)
        .padding(.horizontal, 16)
        .frame(minHeight: 44)
        .background(Theme.surface, in: .capsule)
        .overlay(Capsule().strokeBorder(outline))
    }
}
