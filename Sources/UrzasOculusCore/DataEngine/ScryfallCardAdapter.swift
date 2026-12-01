import CryptoKit
import Foundation

public struct ScryfallNormalizedInputManifest: Codable, Equatable, Sendable {
    public let schemaVersion: Int
    public let adapterVersion: String
    public let setCode: String
    public let source: String
    public let sourceSHA256: String
    public let cardCount: Int

    public init(setCode: String, sourceSHA256: String, cardCount: Int,
                adapterVersion: String = "scryfall-card-adapter-1.0.0") {
        self.schemaVersion = 1
        self.adapterVersion = adapterVersion
        self.setCode = setCode.uppercased()
        self.source = "Scryfall default_cards JSONL"
        self.sourceSHA256 = sourceSHA256
        self.cardCount = cardCount
    }
}

public struct ScryfallNormalizedInput: Codable, Equatable, Sendable {
    public let manifest: ScryfallNormalizedInputManifest
    public let cards: [CardRecord]
}

/// Converts a pinned Scryfall default_cards JSONL file into the core CardRecord
/// contract. Output ordering and JSON encoding are stable for identical inputs.
public enum ScryfallCardAdapter {
    public static let version = "scryfall-card-adapter-1.0.0"

    public static func normalize(data: Data, expectedSetCode: String) throws -> ScryfallNormalizedInput {
        let expected = expectedSetCode.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
        guard !expected.isEmpty else {
            throw DataEngineError.invalidCardRecord("Expected set code must not be empty.")
        }

        var cards: [CardRecord] = []
        var seen = Set<String>()
        var lineNumber = 0

        for rawLine in data.split(separator: 0x0A, omittingEmptySubsequences: false) {
            lineNumber += 1
            let trimmed = rawLine.drop(while: { $0 == 0x20 || $0 == 0x09 || $0 == 0x0D })
            guard !trimmed.isEmpty else { continue }
            let dto: ScryfallCardDTO
            do {
                dto = try JSONDecoder().decode(ScryfallCardDTO.self, from: Data(trimmed))
            } catch {
                throw DataEngineError.invalidJSONLine(lineNumber)
            }
            let card = dto.record
            guard card.setCode == expected else {
                throw DataEngineError.invalidCardRecord(
                    "Line \(lineNumber) has set \(card.setCode); expected \(expected)."
                )
            }
            guard seen.insert(card.id).inserted else {
                throw DataEngineError.invalidCardRecord("Duplicate Scryfall printing ID: \(card.id)")
            }
            cards.append(card)
        }

        guard !cards.isEmpty else {
            throw DataEngineError.invalidCardRecord("No cards found for set \(expected).")
        }

        cards.sort { $0.id < $1.id }
        let digest = SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
        let manifest = ScryfallNormalizedInputManifest(
            setCode: expected, sourceSHA256: digest, cardCount: cards.count,
            adapterVersion: version
        )
        return ScryfallNormalizedInput(manifest: manifest, cards: cards)
    }

    public static func encodeCards(_ cards: [CardRecord]) throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        return try encoder.encode(cards.sorted { $0.id < $1.id })
    }

    public static func encodeManifest(_ manifest: ScryfallNormalizedInputManifest) throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        return try encoder.encode(manifest)
    }
}
