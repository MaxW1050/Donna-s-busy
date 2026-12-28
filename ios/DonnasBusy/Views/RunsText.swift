import DonnaCore
import SwiftUI

/// Text built from runs: a member's name in its party color, bold words, and orange live text ("In session", "not yet official").
/// Plain runs take the color the caller sets with `foregroundStyle`.
struct RunsText: View {
    let runs: [Run]
    var size: CGFloat = 14
    var weight: Font.Weight = .regular
    var textStyle: Font.TextStyle = .body
    /// A source link added after the text, muted with a dashed underline, as the site draws it.
    var link: Source?

    var body: some View {
        Text(attributed)
            .font(Theme.font(size, weight, relativeTo: textStyle))
            .tint(Theme.muted)  // links take the tint color
    }

    private var attributed: AttributedString {
        var result = AttributedString()
        for run in runs {
            var piece = AttributedString(run.text)
            if run.live {
                style(&piece, color: Theme.session, weight: run.bold ? .bold : weight)
            } else if run.bold {
                style(&piece, color: run.party.map(Theme.color(for:)), weight: .bold)
            } else if let party = run.party {
                style(&piece, color: Theme.color(for: party), weight: .semibold)
            }
            result.append(piece)
        }
        if let link, let url = SafeLink.url(link.url) {
            if !result.characters.isEmpty { result.append(AttributedString(" ")) }
            result.append(linkPiece(link.label, url: url))
        }
        return result
    }

    private func linkPiece(_ label: String, url: URL) -> AttributedString {
        var piece = AttributedString(label)
        piece[AttributeScopes.FoundationAttributes.LinkAttribute.self] = url
        piece[AttributeScopes.SwiftUIAttributes.ForegroundColorAttribute.self] = Theme.muted
        piece[AttributeScopes.SwiftUIAttributes.UnderlineStyleAttribute.self] = Text.LineStyle(pattern: .dash, color: Theme.muted.opacity(0.4))
        return piece
    }

    /// Sets the color and weight of a run. The attribute keys are named in full so they cannot be confused with UIKit's.
    private func style(_ piece: inout AttributedString, color: Color?, weight: Font.Weight) {
        if let color {
            piece[AttributeScopes.SwiftUIAttributes.ForegroundColorAttribute.self] = color
        }
        piece[AttributeScopes.SwiftUIAttributes.FontAttribute.self] = Theme.font(size, weight, relativeTo: textStyle)
    }
}
