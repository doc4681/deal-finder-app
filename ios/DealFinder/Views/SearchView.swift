import SwiftUI

struct SearchView: View {
    @State private var query = ""
    @State private var result: SearchResponse?
    @State private var loading = false
    @State private var error: String?
    @State private var showScanner = false

    var body: some View {
        NavigationStack {
            Group {
                if loading {
                    ProgressView("Confronto i prezzi…")
                } else if let error {
                    ContentUnavailableView {
                        Label("Ricerca non riuscita", systemImage: "wifi.exclamationmark")
                    } description: {
                        Text(error)
                    } actions: {
                        Button("Riprova") { Task { await run(query) } }.buttonStyle(.bordered)
                    }
                } else if let result {
                    ResultsView(response: result)
                } else {
                    ContentUnavailableView("Cerca un prodotto",
                        systemImage: "tag",
                        description: Text("Scrivi il modello o scansiona il codice a barre."))
                }
            }
            .navigationTitle("Cerca")
            .keyboardDismissable()
            .searchable(text: $query, prompt: "es. AirPods Pro 3")
            .onSubmit(of: .search) { Task { await run(query) } }
            .toolbar {
                Button { showScanner = true } label: { Image(systemName: "barcode.viewfinder") }
                    .disabled(!BarcodeScannerView.isAvailable)
            }
            .sheet(isPresented: $showScanner) {
                BarcodeScannerView { code in
                    showScanner = false
                    query = code
                    Task { await run(code) }
                }
                .ignoresSafeArea()
            }
        }
    }

    private func run(_ q: String) async {
        let q = q.trimmingCharacters(in: .whitespaces)
        guard !q.isEmpty else { return }
        loading = true; error = nil
        defer { loading = false }
        do { result = try await APIClient().search(q) }
        catch { self.error = error.localizedDescription }
    }
}

/// Results for one query: used by text search, barcode and photo search.
struct ResultsLoaderView: View {
    let query: String
    @State private var result: SearchResponse?
    @State private var error: String?

    var body: some View {
        Group {
            if let result { ResultsView(response: result) }
            else if let error { ContentUnavailableView("Ricerca non riuscita", systemImage: "wifi.exclamationmark", description: Text(error)) }
            else { ProgressView("Confronto i prezzi…") }
        }
        .navigationTitle(query)
        .navigationBarTitleDisplayMode(.inline)
        .task {
            do { result = try await APIClient().search(query) }
            catch { self.error = error.localizedDescription }
        }
    }
}
