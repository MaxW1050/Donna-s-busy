import DonnaCore
import SwiftUI

/// One dated line: the date above, the text below, with the source link at the end of it.
struct HistoryEntryView: View {
    let item: HistoryItem

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(item.date)
                .font(Theme.font(12, .semibold, relativeTo: .caption))
                .foregroundStyle(item.unofficial ? Theme.session : Theme.muted)
            RunsText(runs: item.runs, size: 14, textStyle: .subheadline, link: item.source)
                .lineSpacing(4.5)
                .foregroundStyle(item.unofficial ? Theme.session : Theme.ink)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }
}
