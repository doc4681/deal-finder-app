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
    /// The single price shown in the list: full total if known, else shelf price.
    let priceChf: Double
    /// True when shipping is unknown: the app shows a subtle "+ spedizione".
    let plusShipping: Bool
    let foreign: Bool

    enum CodingKeys: String, CodingKey {
        case title, shop, price, currency, oldPrice, shipping, deliveryText,
             url, thumbnail, rating, reviews, landed, claimedDiscount,
             priceChf, plusShipping, foreign
    }
}

struct Deal: Codable, Hashable {
    let verdict: String
    let daysObserved: Int
    let low30: Double?
    let low90: Double?
    let typical90: Double?

    /// Shown only for good news; "normal" or "no history" are not worth a badge.
    var badge: String? {
        switch verdict {
        case "genuine_low": return "Minimo storico"
        case "good": return "Buon prezzo"
        default: return nil
        }
    }
}

struct ProductInfo: Codable, Hashable {
    let title: String?
    let thumbnail: String?
}

struct SearchResponse: Codable {
    let demo: Bool?
    let product: ProductInfo?
    let query: String
    let checkedAt: String
    let source: String
    let best: Offer?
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
        guard let v else { return "–" }
        return v.formatted(.currency(code: "CHF").locale(Locale(identifier: "de_CH")))
    }
}
