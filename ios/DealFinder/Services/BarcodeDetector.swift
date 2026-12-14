import UIKit
import Vision

/// On-device first step for photos: if the picture shows an EAN/UPC barcode,
/// search by that code (exact variant, free, no upload) before using Google Lens.
enum BarcodeDetector {
    static func detect(in image: UIImage) async -> String? {
        guard let cg = image.cgImage else { return nil }
        let orientation = image.cgOrientation
        return await Task.detached(priority: .userInitiated) {
            let req = VNDetectBarcodesRequest()
            req.symbologies = [.ean13, .ean8, .upce, .itf14]
            let handler = VNImageRequestHandler(cgImage: cg, orientation: orientation)
            guard (try? handler.perform([req])) != nil else { return nil }
            return req.results?
                .compactMap(\.payloadStringValue)
                .first { $0.allSatisfy(\.isNumber) && [8, 12, 13, 14].contains($0.count) }
        }.value
    }
}

extension UIImage {
    var cgOrientation: CGImagePropertyOrientation {
        switch imageOrientation {
        case .up: return .up
        case .down: return .down
        case .left: return .left
        case .right: return .right
        case .upMirrored: return .upMirrored
        case .downMirrored: return .downMirrored
        case .leftMirrored: return .leftMirrored
        case .rightMirrored: return .rightMirrored
        @unknown default: return .up
        }
    }
}
