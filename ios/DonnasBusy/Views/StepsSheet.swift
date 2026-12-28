import DonnaCore
import SwiftUI

/// How to read a bill's line and use the list, the five steps, then where the information comes from.
struct StepsSheet: View {
    /// When each Congress shown ends, or ended.
    let congressEnds: String
    @Environment(\.dismiss) private var dismiss
    /// The circle behind a step's number, growing with the number.
    @ScaledMetric(relativeTo: .caption) private var numberCircle: CGFloat = 22

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Text("Tap a station on a bill's line to see what happened there. Pull down to refresh.")

                    heading("Colors")
                    colorRow(MiniLine(color: Theme.law), "Still moving.")
                    colorRow(MiniLine(color: Theme.ok), "Became law.")
                    colorRow(MiniLine(color: Theme.bad), "A final no.")
                    colorRow(MiniLine(color: Theme.session, end: .ring), "Stuck: a vote fell short, or a veto can still be overridden.")
                    colorRow(MiniLine(color: Theme.gone, end: .dashed), "Dead: a companion bill went ahead, or it didn't pass before Congress ended.")

                    heading("The list")
                    Text("It opens on Recently moved: what the Senate, the House and the President each did on their last active day, with the bills that have got furthest first.")
                    filterRow("Type a bill number, title or common name.") {
                        Label("Search", systemImage: "magnifyingglass")
                            .font(Theme.font(15, .regular, relativeTo: .subheadline))
                            .padding(.horizontal, 16)
                            .frame(minWidth: 180, minHeight: 44, alignment: .leading)
                            .background(Theme.surface, in: .capsule)
                            .overlay(Capsule().strokeBorder(Theme.line))
                    }
                    filterRow("Show only House bills or only Senate bills.") {
                        FilterPill(title: Chamber.all.title)
                    }

                    heading("The five steps")
                    ForEach(Stage.allCases) { stage in
                        HStack(alignment: .firstTextBaseline, spacing: 12) {
                            Text("\(stage.rawValue + 1)")
                                .font(Theme.font(12, .bold, relativeTo: .caption))
                                .foregroundStyle(Theme.surface)
                                .frame(width: numberCircle, height: numberCircle)
                                .background(Theme.accent, in: .circle)
                            Text(description(of: stage))
                                .font(Theme.font(14, .regular, relativeTo: .subheadline))
                                .foregroundStyle(Theme.muted)
                        }
                        .accessibilityElement(children: .combine)
                    }
                    Text("Labels under each bar follow the bill's own path. A bill that starts in the Senate shows Senate, then House.")
                        .padding(.top, 6)
                    Text("\(congressEnds) A bill on the President's desk has ten days, not counting Sundays: unsigned, it becomes law, unless Congress has adjourned and so cannot take it back (a pocket veto).")

                    heading("Where it comes from")
                    Text("Bills, their steps and their descriptions come from the Congress.gov API, run by the Library of Congress. Floor notes and vote results come from the House Clerk and the Senate. The app reads no news.")
                    Text("The step shown is worked out from each bill’s recorded actions, so check Congress.gov for the official record.")
                    Text("This is not a government app. It is not affiliated with or endorsed by the U.S. government, Congress or the Library of Congress.")
                        .foregroundStyle(Theme.ink)
                    // One link a row, so each can wrap at large text sizes, far enough apart that their 44 point tap
                    // areas do not overlap.
                    VStack(alignment: .leading, spacing: 28) {
                        DashedLink(title: "Data retrieved from Congress.gov", url: "https://www.congress.gov/")
                        if let page = AppAddresses.privacyPage {
                            DashedLink(title: "Privacy policy", url: page.absoluteString)
                        }
                        if let page = AppAddresses.supportPage {
                            DashedLink(title: "Support", url: page.absoluteString)
                        }
                    }
                    .padding(.top, 8)
                    .padding(.bottom, 14)
                }
                .font(Theme.font(14, .regular, relativeTo: .subheadline))
                .foregroundStyle(Theme.muted)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(20)
            }
            .background(Theme.bg)
            .navigationTitle("How it works")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .confirmationAction) {
                    Button("Done") {
                        dismiss()
                    }
                }
            }
        }
        .presentationDetents([.large])
        .presentationBackground(Theme.bg)
    }

    private func heading(_ title: String) -> some View {
        Text(title)
            .font(Theme.font(17, .bold, relativeTo: .headline))
            .foregroundStyle(Theme.ink)
            .padding(.top, 10)
            .accessibilityAddTraits(.isHeader)
    }

    private func colorRow(_ line: MiniLine, _ meaning: String) -> some View {
        HStack(spacing: 14) {
            line.frame(width: 62, alignment: .leading)
            Text(meaning)
        }
        // The picture is hidden from VoiceOver, so the color is named for it.
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(colorName(line.color)): \(meaning)")
    }

    private func colorName(_ color: Color) -> String {
        switch color {
        case Theme.ok: "Green"
        case Theme.bad: "Red"
        case Theme.session: "Orange"
        case Theme.gone: "Grey"
        default: "Purple"
        }
    }

    /// A picture of the control, not a working one, above what it does.
    private func filterRow(_ meaning: String, @ViewBuilder picture: () -> some View) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            picture().accessibilityHidden(true)
            Text(meaning)
        }
    }

    /// "Introduced. A member files the bill." with the name in bright type.
    private func description(of stage: Stage) -> AttributedString {
        var name = AttributedString("\(stage.name). ")
        name[AttributeScopes.SwiftUIAttributes.ForegroundColorAttribute.self] = Theme.ink
        name[AttributeScopes.SwiftUIAttributes.FontAttribute.self] = Theme.font(14, .semibold, relativeTo: .subheadline)
        return name + AttributedString(stage.desc)
    }
}
