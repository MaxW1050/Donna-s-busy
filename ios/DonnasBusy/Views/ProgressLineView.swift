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
    /// A companion's line: no President station, label or tap area (their space stays), a small gap above, and it
    /// plays the first time it opens whichever way the list last moved.
    var isCompanion = false
    /// Publish the track and label measurements (see `LineMark`); set for lines in a card that has a companion.
    var publishesMarks = false

    @State private var phase: LinePhase = .armed
    /// Whether `onScrollVisibilityChange` has reported at all; if it never does, a short fallback plays the line.
    @State private var heardVisibility = false
    @State private var isOnScreen = true
    /// Whether the line has actually been visible. A line the lazy list built but never showed stays armed.
    @State private var wasVisible = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.lineTracker) private var tracker
    /// Room above the line for the popup, as the site leaves; grows with the text size.
    @ScaledMetric(relativeTo: .footnote) private var roomWithPopup: CGFloat = 56
    @ScaledMetric(relativeTo: .footnote) private var roomWithoutPopup: CGFloat = 10
    /// The bubble's widest, growing with its text so large text does not stack it high. The desk popup holds two facts,
    /// one to a line, so it is wider, as on the site.
    @ScaledMetric(relativeTo: .footnote) private var oneFactWidth: CGFloat = 180
    @ScaledMetric(relativeTo: .footnote) private var twoFactWidth: CGFloat = 240

    private var isShowingTooltip: Bool {
        activeStation != nil && tip != nil
    }

    /// A tooltip replaces the default popup while it shows.
    private var bubble: StationBubble? {
        if let activeStation, let tip {
            return StationBubble(station: activeStation, lines: tip)
        }
        if let popup = meter.popup {
            return StationBubble(station: popup.station, lines: [popup.runs], muted: meter.gone)
        }
        return nil
    }

    /// The last station drawn: a superseded line ends at its dashed stop, and a joined companion's line has no
    /// President station (the line that joins it to its bill's rises from there instead).
    private var shownThrough: Int {
        if meter.gone { return meter.lastStation }
        return meter.stations.count - (meter.joinsPartner ? 2 : 1)
    }

    private func bubbleWidth(_ lines: [[Run]]) -> CGFloat {
        lines.joined().contains { $0.text.contains("\n") } ? twoFactWidth : oneFactWidth
    }

    private var spokenStatus: String {
        guard let popup = meter.popup else { return meter.stageName }
        return meter.stageName + ". " + popup.runs.map(\.text).joined()
    }

    private var topSpace: CGFloat {
        if meter.popup != nil { return roomWithPopup }
        return isCompanion ? 4 : roomWithoutPopup
    }

    var body: some View {
        // The space above the line: the usual room, or the popup's own height when large text makes it taller than that.
        // A tapped tooltip does not change it, so the card does not jump.
        VStack(spacing: 0) {
            ZStack(alignment: .top) {
                Color.clear.frame(height: topSpace)
                if let popup = meter.popup {
                    StationTip(lines: [popup.runs])
                        .frame(maxWidth: bubbleWidth([popup.runs]))
                        .padding(.horizontal, 8)
                        .padding(.bottom, 6)
                        .hidden()
                        .accessibilityHidden(true)
                }
            }
            line
        }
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

    /// The track, its names and their tap areas.
    private var line: some View {
        let animation = LineAnimation(timeline: LineTimeline(meter: meter), phase: phase, reduceMotion: reduceMotion, onScreen: isOnScreen)
        // Worked out once, not for every frame.
        let shownBubble = bubble
        let shownWidth = shownBubble.map { bubbleWidth($0.lines) } ?? oneFactWidth
        return VStack(spacing: 6) {
            TimelineView(.animation(paused: !phase.isPlaying)) { context in
                let frame = animation.frame(at: context.date)
                LineTrackView(
                    meter: meter,
                    bubble: shownBubble,
                    frame: frame,
                    pulses: animation.pulses,
                    reduceMotion: reduceMotion,
                    shownThrough: shownThrough,
                    bubbleReveal: isShowingTooltip ? 1 : frame.popup,
                    bubbleWidth: shownWidth
                )
            }
            .anchorPreference(key: LineMarksKey.self, value: .bounds) { anchor in
                publishesMarks ? [LineMark(lineKey: trackerKey, part: .track, bounds: anchor)] : []
            }
            .accessibilityHidden(true)
            LineLabelsView(
                stations: meter.stations,
                duration: meter.duration,
                lit: phase != .armed || reduceMotion,
                animates: phase.isPlaying && !reduceMotion,
                shownThrough: shownThrough,
                markKey: publishesMarks ? trackerKey : nil
            )
            .accessibilityHidden(true)
        }
        .overlay {
            StationHitsView(stations: meter.stations, shownThrough: shownThrough, onSelect: onSelect)
        }
    }

    /// A line re-created while it is already on screen (after the list was rebuilt) is not replayed.
    private func startFinishedIfOnScreen() {
        guard phase == .armed else { return }
        // Created while the list moves up the page: it is arriving from above, so it is drawn finished at once.
        if tracker?.isOnScreen(trackerKey) == true || (tracker?.scrollingDown == false && !isCompanion) {
            phase = .finished
        }
    }

    /// Safety net for lines that start on screen: if no visibility report has come shortly after the line appeared and
    /// the list has not been scrolled, play it, so a first-screen line is never left drawn empty.
    private func playIfNoVisibilityReport() async {
        try? await Task.sleep(for: .milliseconds(500))
        guard !Task.isCancelled, !heardVisibility, phase == .armed, let tracker,
              !tracker.hasScrolled, tracker.scrollingDown else { return }
        phase = reduceMotion ? .finished : .playing(since: .now)
    }

    private func visibilityChanged(_ visible: Bool) {
        heardVisibility = true
        isOnScreen = visible
        guard let tracker else {
            phase = .finished
            return
        }
        if visible {
            wasVisible = true
            tracker.enter(trackerKey)
        } else {
            tracker.leave(trackerKey)
            // Only a line that was on screen can have left through the top or the bottom.
            guard wasVisible else { return }
            wasVisible = false
        }
        // With Reduce Motion a line is never played: no frames are drawn for it.
        if reduceMotion {
            phase = .finished
            return
        }
        // A companion plays the first time it opens, even if the list last moved up.
        let scrollingDown = tracker.scrollingDown || (visible && isCompanion)
        phase = LineAnimation.phase(afterVisibility: visible, current: phase, scrollingDown: scrollingDown, now: .now)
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
