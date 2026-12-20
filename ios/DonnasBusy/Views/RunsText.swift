import DonnaCore
import SwiftUI

/// Text built from runs: a member's name in its party color, bold words, and the orange "In session".
/// Plain runs take the color the caller sets with `foregroundStyle`.
struct RunsText: View {
    let runs: [Run]
    var size: CGFloat = 14
    var weight: Font.Weight = .regular
    var textStyle: Font.TextStyle = .body

    var body: some View {
        Text(attributed)
            .font(Theme.font(size, weight, relativeTo: textStyle))
    }

    private var attributed: AttributedString {
        var result = AttributedString()
        for run in runs {
            var piece = AttributedString(run.text)
            if run.live {
                style(&piece, color: Theme.session, weight: .bold)
            } else if run.bold {
                style(&piece, color: run.party.map(Theme.color(for:)), weight: .bold)
            } else if let party = run.party {
                style(&piece, color: Theme.color(for: party), weight: .semibold)
            }
            result.append(piece)
        }
        return result
    }

    /// Sets the color and weight of a run. The attribute keys are named in full so they cannot be confused with UIKit's.
    private func style(_ piece: inout AttributedString, color: Color?, weight: Font.Weight) {
        if let color {
            piece[AttributeScopes.SwiftUIAttributes.ForegroundColorAttribute.self] = color
        }
        piece[AttributeScopes.SwiftUIAttributes.FontAttribute.self] = Theme.font(size, weight, relativeTo: textStyle)
    }
}
