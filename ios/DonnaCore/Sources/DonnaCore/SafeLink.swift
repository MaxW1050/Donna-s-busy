import Foundation

/// The app opens only secure web pages, so altered data cannot send someone anywhere else.
public enum SafeLink {
    /// The address `text` names, if it is an https page on a plainly named host; otherwise nil, and no link is drawn.
    public static func url(_ text: String?) -> URL? {
        guard let text, let parts = URLComponents(string: text), parts.scheme?.lowercased() == "https",
              parts.host?.isEmpty == false, parts.user == nil, parts.password == nil else { return nil }
        return parts.url
    }
}
