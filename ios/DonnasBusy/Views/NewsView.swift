import DonnaCore
import SwiftUI

/// "In the news": the newest headlines about a bill, each with its outlet and date. The outlet links to the article.
struct NewsView: View {
    let headlines: [Headline]

    var body: some View {
        if !headlines.isEmpty {
            VStack(alignment: .leading, spacing: 8) {
                Text("In the news")
                    .font(Theme.font(14, .semibold, relativeTo: .subheadline))
                    .foregroundStyle(Theme.law)
                    .accessibilityAddTraits(.isHeader)
                ForEach(headlines.indices, id: \.self) { index in
                    let headline = headlines[index]
                    VStack(alignment: .leading, spacing: 2) {
                        HStack(alignment: .firstTextBaseline, spacing: 0) {
                            DashedLink(title: headline.source, url: headline.url, size: 12, weight: .semibold)
                            Text(", \(Rules.formatDate(headline.date))")
                                .font(Theme.font(12, .semibold, relativeTo: .caption))
                                .foregroundStyle(Theme.muted)
                        }
                        Text(headline.title)
                            .font(Theme.font(14, .regular, relativeTo: .subheadline))
                            .foregroundStyle(Theme.ink)
                            .lineSpacing(4.5)
                            .fixedSize(horizontal: false, vertical: true)
                    }
                }
            }
            .padding(.top, 18)
        }
    }
}
