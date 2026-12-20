import DonnaCore
import SwiftUI

/// The whole screen: header, search, filter and sort, and a card for each bill.
struct BillListView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.scenePhase) private var scenePhase
    @State private var activeTip: StationTipTarget?
    @State private var showingSteps = false

    var body: some View {
        @Bindable var model = model
        let bills = model.visibleBills
        NavigationStack {
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 0) {
                    HeaderView(
                        generatedAt: model.snapshot.tracker.generatedAt,
                        tally: model.rules.tally(),
                        isRefreshing: model.isRefreshing,
                        refreshFailed: model.refreshFailed
                    )
                    ForEach(bills) { bill in
                        BillCardView(bill: bill, rules: model.rules, activeTip: $activeTip)
                    }
                    if bills.isEmpty {
                        Text("No bills match that search.")
                            .font(Theme.font(16, .regular, relativeTo: .callout))
                            .foregroundStyle(Theme.muted)
                            .frame(maxWidth: .infinity)
                            .padding(.vertical, 40)
                            .overlay(alignment: .top) {
                                Rectangle().fill(Theme.ink).frame(height: 2)
                            }
                    }
                }
                .padding(.horizontal, 20)
                .padding(.bottom, 40)
                // A tap on a bubble's surroundings hides the tooltip. Buttons and links keep their own taps.
                .contentShape(.rect)
                .onTapGesture {
                    activeTip = nil
                }
            }
            .scrollDismissesKeyboard(.interactively)
            .onScrollPhaseChange { _, newPhase in
                if newPhase == .interacting || newPhase == .decelerating {
                    activeTip = nil
                }
            }
            .background(Theme.bg.ignoresSafeArea())
            .refreshable {
                await model.refresh()
            }
            .searchable(
                text: $model.query,
                placement: .navigationBarDrawer(displayMode: .always),
                prompt: "Search by bill number or title"
            )
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .principal) {
                    Text("Federal bill tracker")
                        .font(Theme.font(16, .heavy, relativeTo: .headline))
                        .foregroundStyle(Theme.ink)
                        .accessibilityAddTraits(.isHeader)
                }
                ToolbarItemGroup(placement: .topBarTrailing) {
                    FilterSortMenu(model: model)
                    Button("The five steps", systemImage: "info.circle", action: showSteps)
                }
            }
            .sheet(isPresented: $showingSteps) {
                StepsSheet()
            }
        }
        .task(id: scenePhase) {
            if scenePhase == .active {
                await model.becameActive()
            }
        }
    }

    private func showSteps() {
        showingSteps = true
    }
}

#Preview {
    BillListView()
        .environment(AppModel())
        .preferredColorScheme(.dark)
}
