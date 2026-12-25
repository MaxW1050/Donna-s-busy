import DonnaCore
import SwiftUI

/// Search, the chamber filter and the sort order, under the tally as on the website.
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
                    pill(model.chamber.title, outline: Theme.line)
                }
                .accessibilityLabel("Filter by chamber")
                .accessibilityValue(model.chamber.title)
                Menu {
                    Picker("Sort bills", selection: $model.sort) {
                        ForEach(BillSort.allCases) { order in
                            Text(order.title).tag(order)
                        }
                    }
                } label: {
                    // Outlined while it is what orders the list.
                    pill(model.sort.title, outline: model.query.isEmpty ? Theme.law : Theme.line)
                }
                // A search is ordered by how well bills match.
                .disabled(!model.query.isEmpty)
                .opacity(model.query.isEmpty ? 1 : 0.45)
                .accessibilityLabel("Sort bills")
                .accessibilityValue(model.sort.title)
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

    private func pill(_ title: String, outline: Color) -> some View {
        HStack(spacing: 8) {
            Text(title)
            Image(systemName: "chevron.down")
                .imageScale(.small)
                .foregroundStyle(Theme.muted)
        }
        .font(Theme.font(15, .regular, relativeTo: .subheadline))
        .foregroundStyle(Theme.ink)
        .padding(.horizontal, 16)
        .frame(minHeight: 44)
        .background(Theme.surface, in: .capsule)
        .overlay(Capsule().strokeBorder(outline))
    }
}
