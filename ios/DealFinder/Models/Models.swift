import Foundation
import SwiftData

// Mirrors the backend JSON (snake_case -> camelCase via the decoder).

struct Landed: Codable, Hashable {
    let itemChf: Double?
    let shippingChf: Double?
    let importVatChf: Double
    let clearanceFeeChf: Double
    let totalChf: Double?
    let isEstimate: Bool
    let notes: [String]
}

struct Offer: Codable, Identifiable, Hashable {
    var id = UUID()
    let title: String?
    let shop: String?
    let price: Double
    let currency: String
    let oldPrice: Double?
    let shipping: Double?
    let deliveryText: String?
    let url: String?
    let thumbnail: String?
    let rating: Double?
    let reviews: Int?
    let landed: Landed
    let claimedDiscount: Bool

    enum CodingKeys: String, CodingKey {
        case title, shop, price, currency, oldPrice, shipping, deliveryText,
             url, thumbnail, rating, reviews, landed, claimedDiscount
    }
}

struct Deal: Codable, Hashable {
    let verdict: String
    let daysObserved: Int
    let low30: Double?
    let low90: Double?
    let typical90: Double?

    /// Labels from the deal-finder plugin's deal-verification rules.
    var label: String {
        switch verdict {
        case "genuine_low": return "Minimo reale (≤ minimo 90 giorni)"
        case "good": return "Buon prezzo (entro 5% dal minimo 90 gg)"
        case "normal": return "Prezzo normale"
        default: return "Storico insufficiente (\(daysObserved) giorni osservati)"
        }
    }
}

struct SearchResponse: Codable {
    let query: String
    let checkedAt: String
    let source: String
    let best: Offer?
    let cheapestUnverified: Offer?
    let deal: Deal?
    let hiddenAccessories: Int?
    let offers: [Offer]
}

struct LensMatch: Codable, Identifiable, Hashable {
    var id = UUID()
    let title: String?
    let source: String?
    let url: String?
    let thumbnail: String?
    let price: Double?
    let currency: String?
    let exactMatch: Bool

    enum CodingKeys: String, CodingKey {
        case title, source, url, thumbnail, price, currency, exactMatch
    }
}

struct LensResponse: Codable {
    let suggestedQuery: String?
    let suggestions: [String]?
    let matches: [LensMatch]
    let source: String
}

@Model
final class WatchItem {
    var query: String
    var targetPrice: Double?
    var lastBest: Double?
    var lastShop: String?
    var lastChecked: Date?
    var created: Date

    init(query: String, targetPrice: Double? = nil, lastBest: Double? = nil, lastShop: String? = nil) {
        self.query = query
        self.targetPrice = targetPrice
        self.lastBest = lastBest
        self.lastShop = lastShop
        self.lastChecked = lastBest == nil ? nil : .now
        self.created = .now
    }
}

enum Fmt {
    static func chf(_ v: Double?) -> String {
        guard let v else { return "n/d" }
        return v.formatted(.currency(code: "CHF").locale(Locale(identifier: "de_CH")))
    }
}
