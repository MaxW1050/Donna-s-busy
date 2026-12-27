import DonnaCore
import SwiftUI

/// Search and the chamber filter, under the tally.
struct ListToolsView: View {
    @Bindable var model: AppModel
    @FocusState private var isSearching: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            searchField
            FlowLayout(horizontalSpacing: 10, verticalSpacing: 10) {
                Menu {
                    Picker("Filter by chamber", selection: $model.chamber) {
                        ForEach(Chamber.allCases) { chamber in
                            Text(chamber.title).tag(chamber)
                        }
                    }
                } label: {
                    FilterPill(title: model.chamber.title)
                }
                .accessibilityLabel("Filter by chamber")
                .accessibilityValue(model.chamber.title)
            }
        }
        .padding(.bottom, 26)
    }

    private var searchField: some View {
        HStack(spacing: 0) {
            TextField(
                "Search bills",
                text: $model.query,
                prompt: Text("Search by bill number or title").foregroundStyle(Theme.muted)
            )
            .font(Theme.font(15, .regular, relativeTo: .subheadline))
            .foregroundStyle(Theme.ink)
            .autocorrectionDisabled()
            .submitLabel(.search)
            .focused($isSearching)
            .padding(.leading, 16)
            if model.query.isEmpty {
                Spacer().frame(width: 16)
            } else {
                Button("Clear search", systemImage: "xmark.circle.fill") {
                    model.query = ""
                }
                .labelStyle(.iconOnly)
                .foregroundStyle(Theme.muted)
                .frame(width: 44, height: 44)
            }
        }
        .frame(maxWidth: 320, minHeight: 44)
        .background(Theme.surface, in: .capsule)
        .overlay(Capsule().strokeBorder(Theme.line))
        // The text line is short: a tap anywhere in the box starts typing.
        .contentShape(.capsule)
        .onTapGesture {
            isSearching = true
        }
    }
}
