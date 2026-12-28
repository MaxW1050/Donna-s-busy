import SwiftUI

/// Views in equal columns across the width, each centred in its own. Its ideal width is what it takes for the widest
/// view to fit a column, so `ViewThatFits` can tell whether every one of them fits.
struct EqualColumns: Layout {
    /// The least room to keep between neighbours when judging whether they fit.
    var spacing: CGFloat = 4

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout Void) -> CGSize {
        let count = CGFloat(max(subviews.count, 1))
        let width = proposal.width
            ?? count * ((subviews.map { $0.sizeThatFits(.unspecified).width }.max() ?? 0) + spacing)
        let column = ProposedViewSize(width: width / count, height: nil)
        let height = subviews.map { $0.sizeThatFits(column).height }.max() ?? 0
        return CGSize(width: width, height: height)
    }

    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout Void) {
        let column = bounds.width / CGFloat(max(subviews.count, 1))
        for (index, subview) in subviews.enumerated() {
            subview.place(
                at: CGPoint(x: bounds.minX + column * (CGFloat(index) + 0.5), y: bounds.minY),
                anchor: .top,
                proposal: ProposedViewSize(width: column, height: bounds.height)
            )
        }
    }
}
