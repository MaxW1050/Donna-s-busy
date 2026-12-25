import DonnaCore
import SwiftUI

/// The whole screen: header, search and filters, and a card for each bill.
struct BillListView: View {
    @Environment(AppModel.self) private var model
    @Environment(\.scenePhase) private var scenePhase
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var activeTip: StationTipTarget?
    @State private var openHistories: Set<String> = []
    @State private var openCompanions: Set<String> = []
    @State private var openSummaries: Set<String> = []
    @State private var scrollTarget: String?
    @State private var lineTracker = LineTracker()
    @State private var showingSteps = false

    var body: some View {
        let sections = model.movedSections
        let bills = sections == nil ? model.visibleBills : []
        ScrollViewReader { proxy in
            ScrollView {
                LazyVStack(alignment: .leading, spacing: 0) {
                    HeaderView(
                        generatedAt: model.snapshot.tracker.generatedAt,
                        tally: model.rules.tally(),
                        isUpdating: model.isUpdating,
                        refreshFailed: model.refreshFailed,
                        onShowSteps: showSteps
                    )
                    ListToolsView(model: model)
                    if let sections {
                        ForEach(sections) { section in
                            MovedHeaderView(section: section, isFirst: section.id == sections.first?.id)
                            ForEach(section.cards) { moved in
                                card(moved.bill, key: moved.key)
                            }
                            movedFooter(section)
                        }
                    } else {
                        ForEach(bills) { bill in
                            card(bill, key: bill.id)
                        }
                    }
                    if sections?.isEmpty ?? bills.isEmpty {
                        Text(emptyText(grouped: sections != nil))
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
                if newPhase == .interacting {
                    lineTracker.hasScrolled = true
                }
                if newPhase == .interacting || newPhase == .decelerating {
                    activeTip = nil
                }
            }
            .onScrollGeometryChange(for: CGFloat.self) { geometry in
                geometry.contentOffset.y
            } action: { oldValue, newValue in
                // Which way the list moved decides whether a line coming into view plays or is drawn finished.
                guard lineTracker.hasScrolled else { return }
                if newValue > oldValue {
                    lineTracker.scrollingDown = true
                } else if newValue < oldValue {
                    lineTracker.scrollingDown = false
                }
            }
            .onChange(of: model.needsList, initial: true) { _, needed in
                if needed {
                    model.loadOtherBills()
                }
            }
            .task(id: scrollTarget) {
                await scroll(to: scrollTarget, with: proxy)
            }
        }
        .background(Theme.bg.ignoresSafeArea())
        .refreshable {
            await model.refresh()
        }
        .safeAreaInset(edge: .top, spacing: 0) {
            Color.clear.frame(height: 0).background(Theme.bg)
        }
        .sheet(isPresented: $showingSteps) {
            StepsSheet(congressEnds: model.rules.congressEnds)
        }
        .environment(\.lineTracker, lineTracker)
        .task(id: scenePhase) {
            if scenePhase == .active {
                await model.becameActive()
                await model.keepClockFresh()
            }
        }
    }

    private func card(_ bill: Bill, key: String) -> some View {
        BillCardView(
            bill: bill,
            key: key,
            rules: model.rules,
            activeTip: $activeTip,
            openHistories: $openHistories,
            openCompanions: $openCompanions,
            openSummaries: $openSummaries,
            onShowCard: showCard
        )
        .id(key)
    }

    /// Under a group's cards: that its other bills are on the way, or "Show more".
    @ViewBuilder
    private func movedFooter(_ section: MovedSection) -> some View {
        if model.isWaiting(section) {
            Text(model.listFailed ? "Could not load the rest of these bills. Pull down to try again." : "Loading more bills\u{2026}")
                .font(Theme.font(15, .regular, relativeTo: .subheadline))
                .foregroundStyle(Theme.muted)
                .multilineTextAlignment(.center)
                .frame(maxWidth: .infinity)
                .padding(.top, 16)
                .padding(.bottom, 24)
        } else if section.hasMore {
            Button {
                model.showMore(of: section.actor)
            } label: {
                Text("Show more")
                    .font(Theme.font(16, .regular, relativeTo: .callout))
                    .foregroundStyle(Theme.ink)
                    .padding(.horizontal, 22)
                    .frame(minHeight: 44)
                    .overlay(Capsule().strokeBorder(Theme.line))
                    .contentShape(.capsule)
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Show more \(section.actor.title) bills")
            .frame(maxWidth: .infinity)
            .padding(.top, 16)
            .padding(.bottom, 24)
        }
    }

    private func emptyText(grouped: Bool) -> String {
        if grouped { return "No bills match that filter." }
        return model.query.isEmpty && model.sort == .buzz
            ? "No bills in the news this past week. Choose Recently moved, or search."
            : "No bills match that search."
    }

    /// Scrolls to a bill's card. If the search or the chamber filter hides it, they are cleared first.
    private func showCard(_ id: String) {
        if !model.visibleBills.contains(where: { $0.id == id }) {
            model.query = ""
            model.chamber = .all
        }
        // A short list leaves most bills out: search for one it does not show.
        if !model.visibleBills.contains(where: { $0.id == id }),
           let bill = model.snapshot.tracker.bills.first(where: { $0.id == id }) {
            model.query = bill.number
        }
        activeTip = nil
        scrollTarget = id
    }

    /// Scrolls once the list has been rebuilt for the new filter.
    private func scroll(to target: String?, with proxy: ScrollViewProxy) async {
        guard let target else { return }
        // Cleared even when the task is cancelled, so tapping the same companion number again scrolls again.
        defer {
            if scrollTarget == target { scrollTarget = nil }
        }
        // Let the list rebuild for a cleared filter first.
        try? await Task.sleep(for: .milliseconds(80))
        guard !Task.isCancelled else { return }
        withAnimation(reduceMotion ? nil : .easeInOut(duration: 0.4)) {
            proxy.scrollTo(target, anchor: .top)
        }
        // A lazy list estimates the height of rows it has not built, so the first scroll can land short: correct it once.
        try? await Task.sleep(for: .milliseconds(550))
        guard !Task.isCancelled else { return }
        proxy.scrollTo(target, anchor: .top)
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
