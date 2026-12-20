import SwiftUI

@main
struct DonnasBusyApp: App {
    @State private var model = AppModel()

    var body: some Scene {
        WindowGroup {
            BillListView()
                .environment(model)
                .preferredColorScheme(.dark)
                .tint(Theme.law)
        }
    }
}
