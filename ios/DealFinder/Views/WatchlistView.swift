import SwiftUI
import SwiftData
import UserNotifications

/// Price watch (from the plugin's price-watch skill): re-check on demand and
/// notify when the target is reached. Background checks: see README roadmap.
struct WatchlistView: View {
    @Query(sort: \WatchItem.created, order: .reverse) private var items: [WatchItem]
    @Environment(\.modelContext) private var context
    @State private var refreshing = false

    var body: some View {
        NavigationStack {
            List {
                ForEach(items) { item in
                    NavigationLink(value: item.query) { WatchRow(item: item) }
                }
                .onDelete { idx in for i in idx { context.delete(items[i]) } }
            }
            .overlay {
                if items.isEmpty {
                    ContentUnavailableView("Nessun prodotto osservato", systemImage: "bell.slash",
                        description: Text("Dopo una ricerca tocca \"Osserva il prezzo\"."))
                }
            }
            .keyboardDismissable()
            .navigationTitle("Osservati")
            .navigationDestination(for: String.self) { ResultsLoaderView(query: $0) }
            .refreshable { await refreshAll() }
            .task { _ = try? await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound]) }
        }
    }

    private func refreshAll() async {
        let api = APIClient()
        for item in items {
            guard let r = try? await api.search(item.query), let best = r.best?.landed.totalChf else { continue }
            let previous = item.lastBest
            item.lastBest = best
            item.lastShop = r.best?.shop
            item.lastChecked = .now
            let hitTarget = item.targetPrice.map { best <= $0 } ?? false
            let genuineLow = r.deal?.verdict == "genuine_low"
            let dropped5 = previous.map { best <= $0 * 0.95 } ?? false
            if hitTarget || genuineLow || dropped5 {
                notify(item.query, "\(Fmt.chf(best)) da \(r.best?.shop ?? "?")")
            }
        }
    }

    private func notify(_ title: String, _ body: String) {
        let c = UNMutableNotificationContent()
        c.title = title; c.body = body
        UNUserNotificationCenter.current().add(UNNotificationRequest(identifier: UUID().uuidString, content: c, trigger: nil))
    }
}

struct WatchRow: View {
    @Bindable var item: WatchItem
    @State private var target = ""

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(item.query).font(.headline)
            Text("Ultimo: \(Fmt.chf(item.lastBest)) \(item.lastShop.map { "da \($0)" } ?? "")")
                .font(.caption).foregroundStyle(.secondary)
            HStack {
                Text("Avvisami sotto CHF").font(.caption)
                TextField("—", text: $target)
                    .keyboardType(.decimalPad).font(.caption).frame(width: 80)
                    .onSubmit { item.targetPrice = Double(target.replacingOccurrences(of: ",", with: ".")) }
                    .onChange(of: target) { _, v in item.targetPrice = Double(v.replacingOccurrences(of: ",", with: ".")) }
            }
            if let d = item.lastChecked {
                Text("Controllato \(d.formatted(.relative(presentation: .named)))").font(.caption2).foregroundStyle(.tertiary)
            }
        }
        .onAppear { target = item.targetPrice.map { String($0) } ?? "" }
    }
}
