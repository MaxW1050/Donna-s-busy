import SwiftUI

/// Collects every `LineMark` below a view. Only lines in a card that has a companion publish any.
struct LineMarksKey: PreferenceKey {
    static let defaultValue: [LineMark] = []

    static func reduce(value: inout [LineMark], nextValue: () -> [LineMark]) {
        value.append(contentsOf: nextValue())
    }
}
