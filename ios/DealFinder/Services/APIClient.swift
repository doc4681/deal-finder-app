import Foundation
import UIKit

enum APIError: LocalizedError {
    case notConfigured, http(Int, String)
    var errorDescription: String? {
        switch self {
        case .notConfigured: return "Imposta l'indirizzo del server in Impostazioni."
        case .http(let c, _): return c == 429 ? "Limite di ricerche giornaliere raggiunto. Riprova domani." : "Il server non risponde (errore \(c)). Riprova tra poco."
        }
    }
}

struct APIClient {
    /// Indirizzo Render dal blueprint (servizio Render creato dal blueprint). Modificabile in Impostazioni.
    static let defaultBackend = "https://deal-finder-api-pxun.onrender.com"

    var baseURL: String = {
        let saved = UserDefaults.standard.string(forKey: "backendURL") ?? ""
        return saved.trimmingCharacters(in: .whitespaces).isEmpty ? APIClient.defaultBackend : saved
    }()
    var token: String = UserDefaults.standard.string(forKey: "appToken") ?? ""
    var language: String = UserDefaults.standard.string(forKey: "language") ?? "de"

    private var decoder: JSONDecoder {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }

    private func url(_ path: String, _ items: [URLQueryItem] = []) throws -> URL {
        guard var c = URLComponents(string: baseURL.trimmingCharacters(in: .whitespaces)),
              c.scheme != nil else { throw APIError.notConfigured }
        c.path = (c.path.hasSuffix("/") ? String(c.path.dropLast()) : c.path) + path
        c.queryItems = items.isEmpty ? nil : items
        guard let u = c.url else { throw APIError.notConfigured }
        return u
    }

    private func send<T: Decodable>(_ req: URLRequest) async throws -> T {
        var req = req
        if !token.isEmpty { req.setValue(token, forHTTPHeaderField: "X-App-Token") }
        req.timeoutInterval = 90
        let (data, resp) = try await URLSession.shared.data(for: req)
        let code = (resp as? HTTPURLResponse)?.statusCode ?? 0
        guard (200..<300).contains(code) else {
            throw APIError.http(code, String(data: data, encoding: .utf8) ?? "")
        }
        return try decoder.decode(T.self, from: data)
    }

    func search(_ query: String) async throws -> SearchResponse {
        let u = try url("/search", [.init(name: "q", value: query), .init(name: "hl", value: language)])
        return try await send(URLRequest(url: u))
    }

    func lens(_ image: UIImage) async throws -> LensResponse {
        let resized = image.resized(maxSide: 1600)
        guard let jpeg = resized.jpegData(compressionQuality: 0.8) else { throw APIError.http(0, "immagine non valida") }
        let boundary = "Boundary-\(UUID().uuidString)"
        var req = URLRequest(url: try url("/lens", [.init(name: "hl", value: language)]))
        req.httpMethod = "POST"
        req.setValue("multipart/form-data; boundary=\(boundary)", forHTTPHeaderField: "Content-Type")
        var body = Data()
        body.append("--\(boundary)\r\n".data(using: .utf8)!)
        body.append("Content-Disposition: form-data; name=\"image\"; filename=\"photo.jpg\"\r\n".data(using: .utf8)!)
        body.append("Content-Type: image/jpeg\r\n\r\n".data(using: .utf8)!)
        body.append(jpeg)
        body.append("\r\n--\(boundary)--\r\n".data(using: .utf8)!)
        req.httpBody = body
        return try await send(req)
    }
}

extension UIImage {
    func resized(maxSide: CGFloat) -> UIImage {
        let longest = max(size.width, size.height)
        guard longest > maxSide else { return self }
        let scale = maxSide / longest
        let newSize = CGSize(width: size.width * scale, height: size.height * scale)
        return UIGraphicsImageRenderer(size: newSize).image { _ in draw(in: CGRect(origin: .zero, size: newSize)) }
    }
}
