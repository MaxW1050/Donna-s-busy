import DonnaCore
import SwiftUI

/// The toolbar menu with the chamber filter and the sort order.
struct FilterSortMenu: View {
    @Bindable var model: AppModel

    var body: some View {
        Menu("Filter and sort", systemImage: model.chamber == .all ? "line.3.horizontal.decrease.circle" : "line.3.horizontal.decrease.circle.fill") {
            Section("Show") {
                Picker("Show", selection: $model.chamber) {
                    ForEach(Chamber.allCases) { chamber in
                        Text(chamber.title).tag(chamber)
                    }
                }
                .pickerStyle(.inline)
            }
            Section("Sort by") {
                Picker("Sort by", selection: $model.sort) {
                    ForEach(BillSort.allCases) { order in
                        Text(order.title).tag(order)
                    }
                }
                .pickerStyle(.inline)
            }
            .disabled(Rules.isSearch(model.query))  // a search is ordered by how well bills match
        }
        .accessibilityValue("\(model.chamber.title), \(model.sort.title)")
    }
}
