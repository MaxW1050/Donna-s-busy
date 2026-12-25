import DonnaCore
import SwiftUI

/// The top of the page: title, when the data was last updated, and the tally.
struct HeaderView: View {
    let generatedAt: String?
    let tally: Tally
    /// True while a refresh that started by itself (launch, returning to the app) runs; pull-to-refresh has its own spinner.
    let isUpdating: Bool
    let refreshFailed: Bool
    let onShowSteps: () -> Void

    /// "2:32 PM EST, December 20, 2026", in the device's time zone.
    private var updatedText: String? {
        guard let generatedAt, let date = try? Date(generatedAt, strategy: .iso8601) else { return nil }
        let time = date.formatted(.dateTime.hour().minute().timeZone(.specificName(.short)))
        let day = date.formatted(.dateTime.month(.wide).day().year())
        return "\(time), \(day)"
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            HStack(alignment: .top, spacing: 8) {
                Text("Follow a bill from filing to law")
                    .font(Theme.font(28, .bold, relativeTo: .title))
                    .tracking(-0.5)
                    .lineSpacing(-4)
                    .foregroundStyle(Theme.ink)
                    .fixedSize(horizontal: false, vertical: true)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .accessibilityAddTraits(.isHeader)
                Button("How it works", systemImage: "info.circle", action: onShowSteps)
                    .labelStyle(.iconOnly)
                    .font(.title2)
                    .foregroundStyle(Theme.law)
                    .frame(width: 44, height: 44, alignment: .topTrailing)
                    .contentShape(.rect)
            }
            if let updatedText {
                Text("Last update: \(updatedText).")
                    .font(Theme.font(16, .regular, relativeTo: .callout))
                    .foregroundStyle(Theme.muted)
                    .padding(.top, 4)
            }
            if refreshFailed {
                Text("Couldn't refresh. Showing the last saved bills.")
                    .font(Theme.font(13, .medium, relativeTo: .footnote))
                    .foregroundStyle(Theme.session)
                    .padding(.top, 4)
            } else if isUpdating {
                Text("Updating…")
                    .font(Theme.font(13, .medium, relativeTo: .footnote))
                    .foregroundStyle(Theme.muted)
                    .padding(.top, 4)
            }
            TallyView(tally: tally)
                .padding(.top, 21)
                .padding(.bottom, 18)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.top, 4)
    }
}
