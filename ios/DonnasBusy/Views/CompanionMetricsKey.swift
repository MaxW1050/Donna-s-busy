import SwiftUI

struct CompanionMetricsKey: PreferenceKey {
    static let defaultValue = CompanionMetrics()

    static func reduce(value: inout CompanionMetrics, nextValue: () -> CompanionMetrics) {
        let next = nextValue()
        if next != CompanionMetrics() { value = next }
    }
}
