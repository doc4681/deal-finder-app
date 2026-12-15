import SwiftUI
import SwiftData

struct ResultsView: View {
    let response: SearchResponse
    @Environment(\.modelContext) private var context
    @State private var watched = false
    @State private var chfOnly = false

    private var shownOffers: [Offer] {
        chfOnly ? response.offers.filter { $0.currency == "CHF" } : response.offers
    }

    var body: some View {
        List {
            if let best = response.best {
                Section("Miglior prezzo verificato") {
                    OfferRow(offer: best, highlight: true)
                    if let deal = response.deal {
                        VerdictView(deal: deal)
                    }
                }
            } else {
                Section {
                    Text("Nessuna offerta con prezzo finale verificato (spedizione o tasse non note). Controlla le offerte qui sotto.")
                        .font(.footnote).foregroundStyle(.secondary)
                }
            }

            if let cheap = response.cheapestUnverified {
                Section {
                    OfferRow(offer: cheap)
                } header: {
                    Text("Più economica, da verificare")
                } footer: {
                    Text("Il prezzo dell'articolo è più basso del miglior totale verificato, ma spedizione o tasse non sono note: controlla sul sito del negozio.")
                }
            }

            Section {
                Toggle("Solo prezzi in CHF", isOn: $chfOnly)
                ForEach(shownOffers) { OfferRow(offer: $0) }
            } header: {
                Text("Tutte le offerte (\(shownOffers.count)) – dalla più economica")
            } footer: {
                if let n = response.hiddenAccessories, n > 0 {
                    Text("Nascosti \(n) risultati che sembrano accessori (custodie, cavi…).")
                }
            }

            Section {
                Button(watched ? "Aggiunto agli osservati" : "Osserva il prezzo", systemImage: "bell.badge") {
                    context.insert(WatchItem(query: response.query,
                                             lastBest: response.best?.landed.totalChf,
                                             lastShop: response.best?.shop))
                    watched = true
                }
                .disabled(watched)
            } footer: {
                Text("Prezzi letti il \(formatted(response.checkedAt)). Fonte: \(response.source). Le offerte estere sono stime: verifica al checkout se l'IVA svizzera è già inclusa.")
            }
        }
    }

    private func formatted(_ iso: String) -> String {
        guard let d = ISO8601DateFormatter().date(from: iso) else { return iso }
        return d.formatted(date: .abbreviated, time: .shortened)
    }
}

struct VerdictView: View {
    let deal: Deal
    var color: Color {
        switch deal.verdict {
        case "genuine_low": return .green
        case "good": return .teal
        case "normal": return .orange
        default: return .secondary
        }
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Label(deal.label, systemImage: "chart.line.downtrend.xyaxis").foregroundStyle(color)
            if deal.low90 != nil {
                Text("Minimo 30 gg \(Fmt.chf(deal.low30)) · minimo 90 gg \(Fmt.chf(deal.low90)) · tipico \(Fmt.chf(deal.typical90))")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Text("Storico costruito dalle ricerche dell'app, non dal negozio.")
                .font(.caption2).foregroundStyle(.tertiary)
        }
    }
}

struct OfferRow: View {
    let offer: Offer
    var highlight = false

    var body: some View {
        let content = HStack(alignment: .top, spacing: 12) {
            AsyncImage(url: URL(string: offer.thumbnail ?? "")) { img in
                img.resizable().scaledToFit()
            } placeholder: { Color.gray.opacity(0.1) }
            .frame(width: 56, height: 56)
            .clipShape(RoundedRectangle(cornerRadius: 8))

            VStack(alignment: .leading, spacing: 3) {
                Text(offer.shop ?? "Negozio sconosciuto").font(.headline)
                Text(offer.title ?? "").font(.caption).lineLimit(2).foregroundStyle(.secondary)
                HStack(spacing: 6) {
                    Text(offer.landed.totalChf == nil ? "Totale n/d" : Fmt.chf(offer.landed.totalChf))
                        .font(highlight ? .title3.bold() : .body.bold())
                    if offer.landed.isEstimate { Tag("stima", .orange) }
                    if offer.claimedDiscount { Tag("sconto dichiarato", .purple) }
                }
                Text(breakdown).font(.caption2).foregroundStyle(.secondary)
                ForEach(offer.landed.notes, id: \.self) {
                    Text("• \($0)").font(.caption2).foregroundStyle(.orange)
                }
            }
        }
        if let s = offer.url, let u = URL(string: s) {
            Link(destination: u) { content }.buttonStyle(.plain)
        } else {
            content
        }
    }

    private var breakdown: String {
        var parts = ["Prezzo \(offer.currency) \(offer.price.formatted(.number.precision(.fractionLength(2))))"]
        parts.append("spedizione " + (offer.landed.shippingChf == nil ? "non verificata" : Fmt.chf(offer.landed.shippingChf)))
        if offer.landed.importVatChf > 0 { parts.append("IVA import \(Fmt.chf(offer.landed.importVatChf))") }
        if offer.landed.clearanceFeeChf > 0 { parts.append("sdoganamento \(Fmt.chf(offer.landed.clearanceFeeChf))") }
        return parts.joined(separator: " · ")
    }
}

struct Tag: View {
    let text: String; let color: Color
    init(_ text: String, _ color: Color) { self.text = text; self.color = color }
    var body: some View {
        Text(text).font(.caption2.bold())
            .padding(.horizontal, 6).padding(.vertical, 2)
            .background(color.opacity(0.15), in: Capsule())
            .foregroundStyle(color)
    }
}
