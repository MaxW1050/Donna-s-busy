import DonnaCore
import SwiftUI

/// The top of the page: title, what the lines mean, when the data was last updated, and the tally.
struct HeaderView: View {
    let generatedAt: String?
    let tally: Tally
    /// "the 119th Congress (2025 to 2027)", with every Congress shown.
    let congresses: String
    /// True while a refresh that started by itself (launch, returning to the app) runs; pull-to-refresh has its own spinner.
    let isUpdating: Bool
    let refreshFailed: Bool

    /// "December 20, 2026 at 2:32 PM EST", in the device's time zone.
    private var updatedText: String? {
        guard let generatedAt, let date = try? Date(generatedAt, strategy: .iso8601) else { return nil }
        return date.formatted(.dateTime.month(.wide).day().year().hour().minute().timeZone(.specificName(.short)))
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text("Follow a bill from filing to law")
                .font(Theme.font(40, .bold, relativeTo: .largeTitle))
                .tracking(-0.8)
                .lineSpacing(-6)
                .foregroundStyle(Theme.ink)
                .fixedSize(horizontal: false, vertical: true)
                .accessibilityAddTraits(.isHeader)
            Text("Each line shows how far a bill in \(congresses) has travelled. Tap a station to see what happened.")
                .font(Theme.font(16, .regular, relativeTo: .callout))
                .lineSpacing(5.5)
                .foregroundStyle(Theme.muted)
                .padding(.top, 20)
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
                .padding(.top, 28)
                .padding(.bottom, 26)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(.top, 24)
    }
}
