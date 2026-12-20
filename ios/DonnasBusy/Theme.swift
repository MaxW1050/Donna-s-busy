import DonnaCore
import SwiftUI

/// The site's colors and font (css/styles.css).
enum Theme {
    static let bg = hex(0x111112)
    static let surface = hex(0x1A1A1C)
    static let ink = hex(0xECECED)
    static let muted = hex(0x9C9FA6)
    static let line = hex(0x2A2B2E)
    static let accent = hex(0x8097FF)
    static let rep = hex(0xF2575C)
    static let dem = hex(0x2F8DFF)
    /// Purple: links, the progress line, the waiting station.
    static let law = hex(0x9575DC)
    /// Green: signed into law.
    static let ok = hex(0x3DD6A0)
    /// Electric red: a final no.
    static let bad = hex(0xFF2A4A)
    static let track = hex(0x35373C)
    /// Orange: "In session" and a veto Congress can still override.
    static let session = hex(0xFF9A2E)
    static let total = hex(0xFFB84D)
    static let tipBackground = hex(0x2C2D31)
    static let tipBorder = hex(0x3D3F45)

    static func color(for party: Party) -> Color {
        switch party {
        case .r: rep
        case .d: dem
        }
    }

    /// Figtree at the given size, scaling with Dynamic Type like `style`. Falls back to the system font if Figtree is missing.
    static func font(_ size: CGFloat, _ weight: Font.Weight, relativeTo style: Font.TextStyle = .body) -> Font {
        .custom(fontName(for: weight), size: size, relativeTo: style)
    }

    private static func fontName(for weight: Font.Weight) -> String {
        switch weight {
        case .medium: "Figtree-Medium"
        case .semibold: "Figtree-SemiBold"
        case .bold: "Figtree-Bold"
        case .heavy, .black: "Figtree-ExtraBold"
        default: "Figtree-Regular"
        }
    }

    private static func hex(_ value: UInt32) -> Color {
        Color(
            .sRGB,
            red: Double((value >> 16) & 0xFF) / 255,
            green: Double((value >> 8) & 0xFF) / 255,
            blue: Double(value & 0xFF) / 255,
            opacity: 1
        )
    }
}
