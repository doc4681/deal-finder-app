import SwiftUI
import SwiftData

/// Results: one clear answer on top (best price + shop), then a plain list of
/// shops sorted by price. The price breakdown is one tap away (ⓘ).
struct ResultsView: View {
    let response: SearchResponse
    @Environment(\.modelContext) private var context
    @State private var watched = false
    @State private var detail: Offer?

    var body: some View {
        ScrollView {
            if let best = response.best {
                LazyVStack(spacing: 20) {
                    BestPriceCard(product: response.product, offer: best, deal: response.deal,
                                  onInfo: { detail = best })
                    shopList
                    footer
                }
                .padding(.horizontal, 16)
                .padding(.top, 8)
            } else {
                ContentUnavailableView("Nessun risultato", systemImage: "magnifyingglass",
                    description: Text("Prova con il nome completo del modello o con il codice EAN."))
                    .padding(.top, 60)
            }
        }
        .safeAreaPadding(.bottom, 24)
        .background(Color(.systemGroupedBackground))
        .toolbar {
            if response.best != nil {
                ToolbarItem(placement: .topBarTrailing) {
                    Button {
                        context.insert(WatchItem(query: response.query,
                                                 lastBest: response.best?.priceChf,
                                                 lastShop: response.best?.shop))
                        watched = true
                    } label: {
                        Image(systemName: watched ? "bell.fill" : "bell")
                    }
                    .disabled(watched)
                    .accessibilityLabel(watched ? "Prezzo osservato" : "Osserva il prezzo")
                }
            }
        }
        .sheet(item: $detail) { OfferDetailSheet(offer: $0) }
    }

    private var shopList: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("\(response.offers.count) negozi")
                .font(.subheadline.weight(.semibold)).foregroundStyle(.secondary)
                .padding(.horizontal, 4)
            VStack(spacing: 0) {
                ForEach(Array(response.offers.enumerated()), id: \.element.id) { i, offer in
                    ShopRow(offer: offer, isBest: i == 0, onInfo: { detail = offer })
                    if i < response.offers.count - 1 { Divider().padding(.leading, 16) }
                }
            }
            .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 14))
        }
    }

    private var footer: some View {
        VStack(spacing: 4) {
            if let n = response.hiddenAccessories, n > 0 {
                Text("\(n) risultati non pertinenti nascosti (accessori, altri modelli)")
            }
            Text("Aggiornato \(formatted(response.checkedAt)) · Google Shopping")
            if response.demo == true { Text("Dati di esempio").foregroundStyle(.orange) }
        }
        .font(.caption2).foregroundStyle(.tertiary).multilineTextAlignment(.center)
    }

    private func formatted(_ iso: String) -> String {
        guard let d = ISO8601DateFormatter().date(from: iso) else { return iso }
        return d.formatted(date: .omitted, time: .shortened)
    }
}

struct BestPriceCard: View {
    let product: ProductInfo?
    let offer: Offer
    let deal: Deal?
    let onInfo: () -> Void
    @Environment(\.openURL) private var openURL

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .top, spacing: 14) {
                Thumb(url: offer.thumbnail ?? product?.thumbnail, size: 84)
                VStack(alignment: .leading, spacing: 4) {
                    Text(product?.title ?? offer.title ?? "")
                        .font(.subheadline).foregroundStyle(.secondary).lineLimit(3)
                    HStack(alignment: .firstTextBaseline, spacing: 6) {
                        Text(Fmt.chf(offer.priceChf)).font(.system(size: 34, weight: .bold, design: .rounded))
                        if offer.plusShipping {
                            Text("+ spedizione").font(.caption).foregroundStyle(.secondary)
                        }
                    }
                    Text("da \(offer.shop ?? "negozio")").font(.subheadline.weight(.medium))
                }
                Spacer(minLength: 0)
            }
            if let badge = deal?.badge {
                Label(badge, systemImage: "arrow.down.right.circle.fill")
                    .font(.footnote.weight(.semibold)).foregroundStyle(.green)
            }
            HStack(spacing: 10) {
                Button {
                    if let s = offer.url, let u = URL(string: s) { openURL(u) }
                } label: {
                    Text("Vai al negozio").font(.headline).frame(maxWidth: .infinity)
                }
                .buttonStyle(.borderedProminent).controlSize(.large)
                .disabled(offer.url == nil)
                Button(action: onInfo) { Image(systemName: "info.circle").font(.title3) }
                    .buttonStyle(.bordered).controlSize(.large)
                    .accessibilityLabel("Dettaglio del prezzo")
            }
        }
        .padding(16)
        .background(Color(.secondarySystemGroupedBackground), in: RoundedRectangle(cornerRadius: 18))
    }
}

struct ShopRow: View {
    let offer: Offer
    let isBest: Bool
    let onInfo: () -> Void
    @Environment(\.openURL) private var openURL

    var body: some View {
        HStack(spacing: 12) {
            Button {
                if let s = offer.url, let u = URL(string: s) { openURL(u) }
            } label: {
                HStack(spacing: 12) {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(offer.shop ?? "Negozio").font(.body.weight(.medium)).lineLimit(1)
                        if let sub = subtitle {
                            Text(sub).font(.caption).foregroundStyle(.secondary).lineLimit(1)
                        }
                    }
                    Spacer(minLength: 8)
                    VStack(alignment: .trailing, spacing: 2) {
                        Text(Fmt.chf(offer.priceChf))
                            .font(.body.weight(.semibold)).foregroundStyle(isBest ? .green : .primary)
                        if offer.plusShipping {
                            Text("+ spedizione").font(.caption2).foregroundStyle(.secondary)
                        }
                    }
                }
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)
            Button(action: onInfo) {
                Image(systemName: "info.circle").foregroundStyle(.secondary)
            }
            .buttonStyle(.plain)
            .accessibilityLabel("Dettaglio del prezzo")
        }
        .padding(.horizontal, 16).padding(.vertical, 12)
    }

    /// Delivery text only when the listing states it; no warnings.
    private var subtitle: String? {
        var parts: [String] = []
        if offer.foreign { parts.append("Estero") }
        if let s = offer.landed.shippingChf {
            parts.append(s == 0 ? "Spedizione gratuita" : "Spedizione \(Fmt.chf(s))")
        }
        return parts.isEmpty ? nil : parts.joined(separator: " · ")
    }
}

struct OfferDetailSheet: View {
    let offer: Offer
    @Environment(\.dismiss) private var dismiss
    @Environment(\.openURL) private var openURL

    var body: some View {
        NavigationStack {
            List {
                Section {
                    Text(offer.title ?? "").font(.subheadline)
                    line("Prezzo del negozio", "\(offer.currency) \(offer.price.formatted(.number.precision(.fractionLength(2))))")
                    if offer.currency != "CHF" { line("In franchi", Fmt.chf(offer.landed.itemChf)) }
                    line("Spedizione", offer.landed.shippingChf.map { $0 == 0 ? "gratuita" : Fmt.chf($0) } ?? "non indicata")
                    if offer.landed.importVatChf > 0 { line("IVA all'importazione (stima)", Fmt.chf(offer.landed.importVatChf)) }
                    if offer.landed.clearanceFeeChf > 0 { line("Sdoganamento (stima)", Fmt.chf(offer.landed.clearanceFeeChf)) }
                    HStack {
                        Text("Totale").bold(); Spacer()
                        Text(offer.landed.totalChf == nil ? "\(Fmt.chf(offer.priceChf)) + spedizione" : Fmt.chf(offer.landed.totalChf)).bold()
                    }
                }
                if !offer.landed.notes.isEmpty {
                    Section("Note") {
                        ForEach(offer.landed.notes, id: \.self) { Text($0).font(.footnote).foregroundStyle(.secondary) }
                    }
                }
                if offer.claimedDiscount, let old = offer.oldPrice {
                    Section { line("Prezzo barrato dal negozio", "\(offer.currency) \(old.formatted(.number.precision(.fractionLength(2))))") }
                }
                if let s = offer.url, let u = URL(string: s) {
                    Section { Button("Vai al negozio") { openURL(u) } }
                }
            }
            .navigationTitle(offer.shop ?? "Dettaglio")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Fine") { dismiss() } } }
        }
        .presentationDetents([.medium, .large])
    }

    private func line(_ a: String, _ b: String) -> some View {
        HStack { Text(a); Spacer(); Text(b).foregroundStyle(.secondary) }
    }
}

struct Thumb: View {
    let url: String?
    var size: CGFloat = 56
    var body: some View {
        AsyncImage(url: URL(string: url ?? "")) { img in
            img.resizable().scaledToFit().padding(4)
        } placeholder: { Image(systemName: "photo").foregroundStyle(.tertiary) }
        .frame(width: size, height: size)
        .background(Color(.systemBackground), in: RoundedRectangle(cornerRadius: 12))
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
