import DonnaCore
import SwiftUI
import UIKit

/// The site's colors and font (css/styles.css).
enum Theme {
    // Raw values, for blending between two colors during the line's animation.
    private static let rawInk: UInt32 = 0xECECED
    private static let rawMuted: UInt32 = 0x9C9FA6
    private static let rawLaw: UInt32 = 0x9575DC
    private static let rawOk: UInt32 = 0x3DD6A0
    private static let rawBad: UInt32 = 0xFF2A4A
    private static let rawSession: UInt32 = 0xFF9A2E

    static let bg = hex(0x111112)
    static let surface = hex(0x1A1A1C)
    static let ink = hex(rawInk)
    static let muted = hex(rawMuted)
    static let line = hex(0x2A2B2E)
    static let accent = hex(0x8097FF)
    static let rep = hex(0xF2575C)
    static let dem = hex(0x2F8DFF)
    /// Purple: links, the progress line, the waiting station.
    static let law = hex(rawLaw, increasedContrast: 0xB9A0F5)
    /// Green: became law.
    static let ok = hex(rawOk)
    /// Electric red: a final no.
    static let bad = hex(rawBad, increasedContrast: 0xFF6B7F)
    static let track = hex(0x35373C, increasedContrast: 0x6B6E76)
    /// Neutral grey: this bill's partner became law, so it can no longer move.
    static let gone = hex(0x7D8087, increasedContrast: 0xA6A9B0)
    /// Orange: "In session" and a veto Congress can still override.
    static let session = hex(rawSession)
    static let total = hex(0xFFB84D)
    static let tipBackground = hex(0x2C2D31)
    static let tipBorder = hex(0x3D3F45)
    /// The pale border of a station as it lights, and the core of the spark.
    static let lightBorder = hex(0xD4C5FF)
    static let sparkCore = hex(0xEFE7FF)

    static func color(for party: Party) -> Color {
        switch party {
        case .r: rep
        case .d: dem
        }
    }

    /// The line's color: purple while in progress, blending to green, red or (a veto that can still be overridden)
    /// orange (`mix` 0 to 1) once it has an outcome.
    static func tone(for outcome: Outcome, mix: Double) -> Color {
        switch outcome {
        case .none: law
        case .ok: blend(rawLaw, rawOk, mix)
        case .bad: blend(rawLaw, rawBad, mix)
        case .veto: blend(rawLaw, rawSession, mix)
        }
    }

    /// A label's color as it brightens from muted to ink (`mix` 0 to 1).
    static func label(mix: Double) -> Color {
        blend(rawMuted, rawInk, mix)
    }

    /// Figtree at the given size, scaling with Dynamic Type like `style`. Falls back to the system font if Figtree is missing.
    static func font(_ size: CGFloat, _ weight: Font.Weight, relativeTo style: Font.TextStyle = .body) -> Font {
        .custom(fontName(for: weight), size: size, relativeTo: style)
    }

    /// Figtree at exactly this size, for text whose size is worked out from the room it has.
    static func font(fixedSize size: CGFloat, _ weight: Font.Weight) -> Font {
        .custom(fontName(for: weight), fixedSize: size)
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

    private static func blend(_ from: UInt32, _ to: UInt32, _ amount: Double) -> Color {
        let t = min(max(amount, 0), 1)
        func channel(_ shift: UInt32) -> Double {
            let a = Double((from >> shift) & 0xFF)
            let b = Double((to >> shift) & 0xFF)
            return (a + (b - a) * t) / 255
        }
        return Color(.sRGB, red: channel(16), green: channel(8), blue: channel(0), opacity: 1)
    }

    /// A color with a brighter form for the Increase Contrast setting.
    private static func hex(_ value: UInt32, increasedContrast: UInt32) -> Color {
        let normal = UIColor(hex(value))
        let strong = UIColor(hex(increasedContrast))
        return Color(uiColor: UIColor { $0.accessibilityContrast == .high ? strong : normal })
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
