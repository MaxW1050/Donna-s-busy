import Foundation

/// How one progress line looks at one instant of its scroll-in animation. All values are plain numbers so the
/// SwiftUI layer only has to draw them.
public struct LineFrame: Equatable, Sendable {
    /// A ring that leaves a station when the line lands on it.
    public struct Ring: Equatable, Sendable {
        public var scale: Double
        public var opacity: Double
    }

    public struct Node: Equatable, Sendable {
        /// 0 draws the unlit station (grey ring, dark center); 1 draws it as it finally looks.
        public var lit: Double
        /// A reached station swells to 1.55 as it lights; the waiting one to 1.7 as it lands.
        public var scale: Double
        /// A pale border for a lighting station, or the glow around a landing one.
        public var glow: Double
        /// The big halo: two rings, the second a beat behind.
        public var halo: [Ring]
    }

    /// How much of the colored line is drawn, 0 to 1 of its final length.
    public var fill: Double
    /// Where the spark is along the colored line, 0 to 1.
    public var sparkPosition: Double
    public var sparkOpacity: Double
    /// 0 is the in-progress purple, 1 the outcome color (green or red). Always 0 for a bill with no outcome yet.
    public var toneMix: Double
    /// 0 to 1: the line swells to 1.6 times its thickness at 1 while it changes color.
    public var swell: Double
    /// 0 to 1: how far the popup has faded and slid in.
    public var popup: Double
    /// Per station, 0 to 1: how far its label has brightened from muted to ink.
    public var labels: [Double]
    public var nodes: [Node]
}
