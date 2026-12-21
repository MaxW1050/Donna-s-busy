import SwiftUI

extension View {
    /// Makes the tap area `vertical` points taller above and below without changing the layout.
    func expandedTapArea(vertical: CGFloat = 13) -> some View {
        padding(.vertical, vertical)
            .contentShape(.rect)
            .padding(.vertical, -vertical)
    }
}
