import DonnaCore
import SwiftUI

/// One dated line: the date above, the text below, then the source link.
struct HistoryEntryView: View {
    let item: HistoryItem

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(item.date)
                .font(Theme.font(12, .semibold, relativeTo: .caption))
                .foregroundStyle(Theme.muted)
            RunsText(runs: item.runs, size: 14, textStyle: .subheadline)
                .lineSpacing(4.5)
                .foregroundStyle(Theme.ink)
            if let source = item.source {
                DashedLink(title: source.label, url: source.url)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}
