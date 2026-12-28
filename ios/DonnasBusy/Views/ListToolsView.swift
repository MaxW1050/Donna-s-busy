import DonnaCore
import SwiftUI

/// Search, then the list's name beside the chamber filter, under the tally.
struct ListToolsView: View {
    @Bindable var model: AppModel
    @FocusState private var isSearching: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            searchField
            // Side by side, or stacked when the text is too large for one line.
            ViewThatFits(in: .horizontal) {
                HStack(spacing: 12) {
                    listName
                    Spacer(minLength: 0)
                    // At its full width, so that a row too narrow for it stacks instead of wrapping it.
                    chamberMenu.fixedSize()
                }
                VStack(alignment: .leading, spacing: 6) {
                    listName
                    chamberMenu
                }
            }
        }
        .padding(.bottom, 26)
    }

    private var listName: some View {
        Text(model.hasQuery ? "Search results" : "Recently moved")
            .font(Theme.font(17, .bold, relativeTo: .headline))
            .foregroundStyle(Theme.ink)
            .accessibilityAddTraits(.isHeader)
    }

    private var chamberMenu: some View {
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
