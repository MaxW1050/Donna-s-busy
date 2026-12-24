import DonnaCore
import SwiftUI

/// "The five steps" and the notes under them, from the site's footer.
struct StepsSheet: View {
    /// When each Congress shown ends, or ended.
    let congressEnds: String
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    ForEach(Stage.allCases) { stage in
                        HStack(alignment: .firstTextBaseline, spacing: 12) {
                            Text("\(stage.rawValue + 1)")
                                .font(Theme.font(12, .bold, relativeTo: .caption))
                                .foregroundStyle(Theme.surface)
                                .frame(width: 22, height: 22)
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
                    Text("Bill status is pulled automatically from the Congress.gov API, which is run by the Library of Congress. The step shown is worked out from each bill’s recorded actions, so check Congress.gov for the official record.")
                        .font(Theme.font(13, .regular, relativeTo: .footnote))
                        .padding(.top, 8)
                }
                .font(Theme.font(14, .regular, relativeTo: .subheadline))
                .foregroundStyle(Theme.muted)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(20)
            }
            .background(Theme.bg)
            .navigationTitle("The five steps")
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

    /// "Introduced. A member files the bill." with the name in bright type.
    private func description(of stage: Stage) -> AttributedString {
        var name = AttributedString("\(stage.name). ")
        name[AttributeScopes.SwiftUIAttributes.ForegroundColorAttribute.self] = Theme.ink
        name[AttributeScopes.SwiftUIAttributes.FontAttribute.self] = Theme.font(14, .semibold, relativeTo: .subheadline)
        return name + AttributedString(stage.desc)
    }
}
