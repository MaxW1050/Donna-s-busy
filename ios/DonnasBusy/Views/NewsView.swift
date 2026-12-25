import DonnaCore
import SwiftUI

/// "In the news": the newest headlines about a bill, each with its outlet and date, linked to the article.
struct NewsView: View {
    let headlines: [Headline]

    var body: some View {
        if !headlines.isEmpty {
            VStack(alignment: .leading, spacing: 8) {
                Text("In the news")
                    .font(Theme.font(14, .semibold, relativeTo: .subheadline))
                    .foregroundStyle(Theme.ink)
                    .accessibilityAddTraits(.isHeader)
                ForEach(headlines.indices, id: \.self) { index in
                    let headline = headlines[index]
                    VStack(alignment: .leading, spacing: 0) {
                        Text("\(headline.source), \(Rules.formatDate(headline.date))")
                            .font(Theme.font(12, .semibold, relativeTo: .caption))
                            .foregroundStyle(Theme.muted)
                        RunsText(runs: [], size: 14, textStyle: .subheadline,
                                 link: Source(label: headline.title, url: headline.url))
                            .lineSpacing(4.5)
                    }
                }
            }
            .padding(.top, 18)
        }
    }
}
