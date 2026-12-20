import DonnaCore
import SwiftUI

/// A bill's progress line: five stations, the fill up to where it has got, labels, and the bubble over the
/// waiting station. Tapping a station with something to say asks the parent to show its tooltip.
///
/// The line is "armed" (drawn empty) until it scrolls into view from below, then plays once; one that arrives from
/// above is drawn finished (see `LineAnimation` and `LineTimeline`).
struct ProgressLineView: View {
    let meter: MeterModel
    /// The bill's number, for VoiceOver ("H.R. 185 progress").
    let title: String
    /// Identifies this line to the `LineTracker`: the bill's id, with "t:" in front for a companion's line.
    let trackerKey: String
    /// The tooltip for `activeStation`, when one is showing on this line.
    let tip: [[Run]]?
    let activeStation: Int?
    let onSelect: (Int) -> Void

    @State private var phase: LinePhase = .armed
    /// Whether `onScrollVisibilityChange` has reported at all; if it never does, a short fallback plays the line.
    @State private var heardVisibility = false
    @State private var isOnScreen = true
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.lineTracker) private var tracker
    /// Room above the line for the popup, as the site leaves; grows with the text size.
    @ScaledMetric(relativeTo: .footnote) private var roomWithPopup: CGFloat = 56
    @ScaledMetric(relativeTo: .footnote) private var roomWithoutPopup: CGFloat = 22

    private var isShowingTooltip: Bool {
        activeStation != nil && tip != nil
    }

    /// A tooltip replaces the default popup while it shows.
    private var bubble: StationBubble? {
        if let activeStation, let tip {
            return StationBubble(station: activeStation, lines: tip)
        }
        if let popup = meter.popup {
            return StationBubble(station: popup.station, lines: [popup.runs])
        }
        return nil
    }

    private var spokenStatus: String {
        guard let popup = meter.popup else { return meter.stageName }
        return meter.stageName + ". " + popup.runs.map(\.text).joined()
    }

    var body: some View {
        let animation = LineAnimation(timeline: LineTimeline(meter: meter), phase: phase, reduceMotion: reduceMotion, onScreen: isOnScreen)
        TimelineView(.animation(paused: !phase.isPlaying)) { context in
            let frame = animation.frame(at: context.date)
            VStack(spacing: 6) {
                LineTrackView(
                    meter: meter,
                    bubble: bubble,
                    frame: frame,
                    pulses: animation.pulses,
                    reduceMotion: reduceMotion,
                    bubbleReveal: isShowingTooltip ? 1 : frame.popup
                )
                .accessibilityHidden(true)
                LineLabelsView(stations: meter.stations, brightness: frame.labels)
                    .accessibilityHidden(true)
            }
        }
        .overlay {
            StationHitsView(stations: meter.stations, onSelect: onSelect)
        }
        .padding(.top, meter.popup == nil ? roomWithoutPopup : roomWithPopup)
        .onScrollVisibilityChange(threshold: 0.35) { visible in
            visibilityChanged(visible)
        }
        .onAppear(perform: startFinishedIfOnScreen)
        .onDisappear {
            tracker?.leave(trackerKey)
        }
        .task {
            await playIfNoVisibilityReport()
        }
        .task(id: phase) {
            await finishWhenPlayed()
        }
        .accessibilityElement(children: .contain)
        .accessibilityLabel("\(title) progress")
        .accessibilityValue(spokenStatus)
    }

    /// A line re-created while it is already on screen (after the list was rebuilt) is not replayed.
    private func startFinishedIfOnScreen() {
        guard phase == .armed else { return }
        // Created while the list moves up the page: it is arriving from above, so it is drawn finished at once.
        if tracker?.isOnScreen(trackerKey) == true || tracker?.scrollingDown == false {
            phase = .finished
        }
    }

    /// Safety net for lines that start on screen: if no visibility report has come shortly after the line appeared and
    /// the list has not been scrolled, play it, so a first-screen line is never left drawn empty.
    private func playIfNoVisibilityReport() async {
        try? await Task.sleep(for: .milliseconds(500))
        guard !Task.isCancelled, !heardVisibility, phase == .armed, let tracker,
              !tracker.hasScrolled, tracker.scrollingDown else { return }
        phase = .playing(since: .now)
    }

    private func visibilityChanged(_ visible: Bool) {
        heardVisibility = true
        isOnScreen = visible
        guard let tracker else {
            phase = .finished
            return
        }
        if visible {
            tracker.enter(trackerKey)
        } else {
            tracker.leave(trackerKey)
        }
        phase = LineAnimation.phase(afterVisibility: visible, current: phase, scrollingDown: tracker.scrollingDown, now: .now)
    }

    /// Once the animation has run its course the line is simply finished, and the waiting station starts to pulse.
    private func finishWhenPlayed() async {
        guard phase.isPlaying else { return }
        try? await Task.sleep(for: .seconds(LineTimeline(meter: meter).playLength))
        if !Task.isCancelled, phase.isPlaying {
            phase = .finished
        }
    }
}
