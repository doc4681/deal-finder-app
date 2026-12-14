import SwiftUI
import SwiftData

@main
struct DealFinderApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
        }
        .modelContainer(for: WatchItem.self)
    }
}

struct ContentView: View {
    var body: some View {
        TabView {
            SearchView()
                .tabItem { Label("Cerca", systemImage: "magnifyingglass") }
            PhotoSearchView()
                .tabItem { Label("Foto", systemImage: "camera.viewfinder") }
            WatchlistView()
                .tabItem { Label("Osservati", systemImage: "bell") }
            SettingsView()
                .tabItem { Label("Impostazioni", systemImage: "gear") }
        }
    }
}
