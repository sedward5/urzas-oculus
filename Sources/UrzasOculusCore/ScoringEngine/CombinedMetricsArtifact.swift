import Foundation
import CryptoKit

/// Canonical, source-separated metrics contract consumed by both presentation clients.
/// Version 1 deliberately embeds the original run manifests rather than flattening provenance.
public struct CombinedMetricsArtifact: Codable, Equatable, Sendable {
    public let schemaVersion: Int
    public let artifactType: String
    public let set: CombinedSetMetadata
    public let generatedAt: String
    public let predictive: CombinedPredictiveSection?
    public let observed: CombinedObservedSection?
    public let cards: [CombinedCardMetrics]
    public let readiness: CombinedReadiness
    public let limitations: [String]
}

public struct CombinedSetMetadata: Codable, Equatable, Sendable {
    public let code: String
    public let name: String?
    public let cardCount: Int
}

public struct CombinedPredictiveSection: Codable, Equatable, Sendable {
    public let runID: String
    public let modelVersion: String
    public let cutoff: String
    public let generatedAt: String
    public let manifest: JSONValue
}

public struct CombinedObservedSection: Codable, Equatable, Sendable {
    public let snapshotID: String
    public let source: String
    public let scope: JSONValue
    public let generatedAt: String
    public let manifest: JSONValue
}

public struct CombinedCardMetrics: Codable, Equatable, Sendable, Identifiable {
    public var id: String { printingID }
    public let printingID: String
    public let oracleID: String?
    public let name: String
    public let predictive: PredictiveCardScore?
    public let observed: JSONValue?
}

public struct CombinedReadiness: Codable, Equatable, Sendable {
    public let predictive: String
    public let observed: String
    public let notes: [String]
}

/// JSON value used only for preserving source manifests and the observed metric payload.
/// Object keys are serialized in sorted order by the canonical encoder.
public indirect enum JSONValue: Codable, Equatable, Sendable {
    case object([String: JSONValue])
    case array([JSONValue])
    case string(String)
    case number(Double)
    case bool(Bool)
    case null

    public init(from decoder: Decoder) throws {
        let container = try decoder.singleValueContainer()
        if try container.decodeNil() { self = .null }
        else if let value = try? container.decode(Bool.self) { self = .bool(value) }
        else if let value = try? container.decode(Double.self) { self = .number(value) }
        else if let value = try? container.decode(String.self) { self = .string(value) }
        else if let value = try? container.decode([String: JSONValue].self) { self = .object(value) }
        else if let value = try? container.decode([JSONValue].self) { self = .array(value) }
        else { throw DecodingError.dataCorruptedError(in: container, debugDescription: "Unsupported JSON value") }
    }

    public func encode(to encoder: Encoder) throws {
        var container = encoder.singleValueContainer()
        switch self {
        case .object(let value): try container.encode(value)
        case .array(let value): try container.encode(value)
        case .string(let value): try container.encode(value)
        case .number(let value):
            guard value.isFinite else { throw EncodingError.invalidValue(value, .init(codingPath: encoder.codingPath, debugDescription: "Non-finite JSON number")) }
            try container.encode(value)
        case .bool(let value): try container.encode(value)
        case .null: try container.encodeNil()
        }
    }

    fileprivate var objectValue: [String: JSONValue]? {
        if case .object(let value) = self { return value }
        return nil
    }
    fileprivate var stringValue: String? {
        if case .string(let value) = self { return value }
        return nil
    }
    fileprivate var arrayValue: [JSONValue]? {
        if case .array(let value) = self { return value }
        return nil
    }
}

public enum CombinedMetricsError: Error, Equatable, CustomStringConvertible {
    case malformed(String)
    case unsupportedSchema(Int)
    case setMismatch(expected: String, actual: String)
    case duplicatePrintingID(String)
    case invalidMetric(String)
    case invalidManifest(String)

    public var description: String {
        switch self {
        case .malformed(let message): return message
        case .unsupportedSchema(let version): return "Unsupported combined metrics schema version: \(version)"
        case .setMismatch(let expected, let actual): return "Set mismatch: expected \(expected), received \(actual)."
        case .duplicatePrintingID(let id): return "Duplicate Scryfall printing ID: \(id)"
        case .invalidMetric(let message): return "Invalid metric: \(message)"
        case .invalidManifest(let message): return "Invalid source manifest: \(message)"
        }
    }
}

public enum CombinedMetricsValidator {
    public static let currentSchemaVersion = 1
    public static let artifactType = "urzas-oculus-card-metrics"

    private struct PredictiveManifest: Decodable {
        let schemaVersion: Int
        let artifactType: String
        let runID: String
        let setCode: String
        let modelVersion: String
        let cutoff: String
        let generatedAt: String
        let predictionCount: Int
    }

    public static func build(
        setCode rawSetCode: String,
        setName: String? = nil,
        predictiveManifestData: Data? = nil,
        predictiveCardsData: Data? = nil,
        observedArtifactData: Data? = nil,
        generatedAt: String
    ) throws -> CombinedMetricsArtifact {
        let setCode = rawSetCode.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
        guard !setCode.isEmpty else { throw CombinedMetricsError.malformed("Set code must not be empty.") }
        guard (predictiveManifestData == nil) == (predictiveCardsData == nil) else {
            throw CombinedMetricsError.invalidManifest("Predictive manifest and predictions must be supplied together.")
        }

        let predictiveManifestValue: JSONValue?
        let predictiveSection: CombinedPredictiveSection?
        var predictiveByID: [String: PredictiveCardScore] = [:]
        if let manifestData = predictiveManifestData, let cardsData = predictiveCardsData {
            let manifest: PredictiveManifest
            do { manifest = try JSONDecoder().decode(PredictiveManifest.self, from: manifestData) }
            catch { throw CombinedMetricsError.invalidManifest("Cannot decode predictive manifest: \(error)") }
            guard manifest.schemaVersion == 1,
                  manifest.artifactType == "urzas-oculus-predictive-run",
                  !manifest.runID.isEmpty, manifest.predictionCount >= 0 else {
                throw CombinedMetricsError.invalidManifest("Predictive manifest has an unsupported schema or invalid identity.")
            }
            guard manifest.setCode.uppercased() == setCode else {
                throw CombinedMetricsError.setMismatch(expected: setCode, actual: manifest.setCode)
            }
            let cards: [PredictiveCardScore]
            do { cards = try JSONDecoder().decode([PredictiveCardScore].self, from: cardsData) }
            catch { throw CombinedMetricsError.malformed("Cannot decode predictive card scores: \(error)") }
            guard cards.count == manifest.predictionCount else {
                throw CombinedMetricsError.invalidManifest("Predictive predictionCount does not match the score payload.")
            }
            for card in cards {
                guard card.setCode.uppercased() == setCode else {
                    throw CombinedMetricsError.setMismatch(expected: setCode, actual: card.setCode)
                }
                guard !card.id.isEmpty, predictiveByID.updateValue(card, forKey: card.id) == nil else {
                    throw CombinedMetricsError.duplicatePrintingID(card.id)
                }
                try validate(score: card)
            }
            predictiveManifestValue = try decodeJSONValue(manifestData)
            predictiveSection = CombinedPredictiveSection(
                runID: manifest.runID, modelVersion: manifest.modelVersion, cutoff: manifest.cutoff,
                generatedAt: manifest.generatedAt, manifest: predictiveManifestValue!
            )
        } else {
            predictiveManifestValue = nil
            predictiveSection = nil
        }

        let observedRoot: JSONValue?
        let observedSection: CombinedObservedSection?
        var observedByID: [String: JSONValue] = [:]
        var observedNames: [String: String] = [:]
        if let observedData = observedArtifactData {
            let root = try decodeJSONValue(observedData)
            guard let object = root.objectValue,
                  let version = object["schemaVersion"], case .number(let schema) = version,
                  Int(schema) == 1,
                  let type = object["artifactType"]?.stringValue, type == "observed-17lands",
                  let snapshotID = object["snapshotID"]?.stringValue, !snapshotID.isEmpty,
                  let scope = object["scope"],
                  let generated = object["generatedAt"]?.stringValue,
                  let metrics = object["metrics"]?.arrayValue else {
                throw CombinedMetricsError.invalidManifest("Observed artifact is missing required schema, snapshot, scope, or metrics fields.")
            }
            guard let observedSet = scope.objectValue?["setCode"]?.stringValue,
                  observedSet.uppercased() == setCode else {
                throw CombinedMetricsError.setMismatch(expected: setCode, actual: scope.objectValue?["setCode"]?.stringValue ?? "missing")
            }
            for metric in metrics {
                guard let fields = metric.objectValue,
                      let name = fields["cardName"]?.stringValue else {
                    throw CombinedMetricsError.invalidMetric("Observed metric is missing cardName.")
                }
                try validateObservedMetric(fields, name: name)
                if let id = fields["scryfallID"]?.stringValue, !id.isEmpty {
                    guard observedByID[id] == nil else { throw CombinedMetricsError.duplicatePrintingID(id) }
                    observedByID[id] = metric
                    observedNames[id] = name
                }
            }
            observedRoot = root
            observedSection = CombinedObservedSection(
                snapshotID: snapshotID, source: object["source"]?.stringValue ?? "17lands-public-datasets",
                scope: scope, generatedAt: generated, manifest: root
            )
        } else {
            observedRoot = nil
            observedSection = nil
        }

        let allIDs = Set(predictiveByID.keys).union(observedByID.keys)
        let cards = allIDs.sorted().map { id -> CombinedCardMetrics in
            let predictive = predictiveByID[id]
            let observed = observedByID[id]
            return CombinedCardMetrics(
                printingID: id, oracleID: predictive?.oracleID, name: predictive?.cardName ?? observedNames[id] ?? id,
                predictive: predictive, observed: observed
            )
        }
        let observedMetricCount = observedRoot?.objectValue?["metrics"]?.arrayValue?.count ?? 0
        let notes = [
            "Predictive dimensions are experimental ordinal assessments, not pick grades or probabilities.",
            "Observed 17Lands values are copy-weighted where applicable and are not independent game samples.",
            "Oculus has not established exact 17Lands whole-game eligibility parity.",
            "Missing metrics remain absent; no values are synthesized for unsupported sets or scopes."
        ]
        return CombinedMetricsArtifact(
            schemaVersion: currentSchemaVersion, artifactType: artifactType,
            set: CombinedSetMetadata(code: setCode, name: setName, cardCount: cards.count),
            generatedAt: generatedAt, predictive: predictiveSection, observed: observedSection, cards: cards,
            readiness: CombinedReadiness(
                predictive: predictiveSection == nil ? "unavailable" : "available",
                observed: observedSection == nil ? "unavailable" : (observedMetricCount == 0 ? "empty" : "available"),
                notes: notes
            ),
            limitations: notes
        )
    }

    public static func validate(_ artifact: CombinedMetricsArtifact) throws {
        guard artifact.schemaVersion == currentSchemaVersion else {
            throw CombinedMetricsError.unsupportedSchema(artifact.schemaVersion)
        }
        guard artifact.artifactType == artifactType else {
            throw CombinedMetricsError.malformed("Unexpected artifactType.")
        }
        let setCode = artifact.set.code.uppercased()
        guard !setCode.isEmpty else { throw CombinedMetricsError.malformed("Set code must not be empty.") }
        var seen = Set<String>()
        for card in artifact.cards {
            guard card.printingID.isEmpty == false, seen.insert(card.printingID).inserted else {
                throw CombinedMetricsError.duplicatePrintingID(card.printingID)
            }
            if let predictive = card.predictive {
                guard predictive.setCode.uppercased() == setCode else {
                    throw CombinedMetricsError.setMismatch(expected: setCode, actual: predictive.setCode)
                }
                try validate(score: predictive)
            }
            if let observed = card.observed?.objectValue { try validateObservedMetric(observed, name: card.name) }
        }
        guard artifact.set.cardCount == artifact.cards.count else {
            throw CombinedMetricsError.malformed("Set cardCount does not match canonical card records.")
        }
    }

    public static func encodeCanonical(_ artifact: CombinedMetricsArtifact) throws -> Data {
        try validate(artifact)
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        return try encoder.encode(artifact)
    }

    public static func sha256(_ data: Data) -> String {
        SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }

    private static func decodeJSONValue(_ data: Data) throws -> JSONValue {
        do { return try JSONDecoder().decode(JSONValue.self, from: data) }
        catch { throw CombinedMetricsError.malformed("Invalid JSON: \(error)") }
    }

    private static func validate(score: PredictiveCardScore) throws {
        let dimensions = [
            ("baselinePower", score.baselinePower.value), ("roleValue", score.roleValue.value),
            ("synergyPotential", score.synergyPotential.value), ("contextSensitivity", score.contextSensitivity.value)
        ]
        for (name, value) in dimensions where !(1...5).contains(value) {
            throw CombinedMetricsError.invalidMetric("\(score.id).\(name) must be an integer from 1 through 5.")
        }
        for fit in score.archetypeFits where !(1...5).contains(fit.value) {
            throw CombinedMetricsError.invalidMetric("\(score.id).archetypeFits[\(fit.archetypeID)] must be from 1 through 5.")
        }
    }

    private static func validateObservedMetric(_ fields: [String: JSONValue], name: String) throws {
        for (key, value) in fields {
            if let number = value.numberValue {
                guard number.isFinite else { throw CombinedMetricsError.invalidMetric("\(name).\(key) is not finite.") }
                if key.lowercased().hasSuffix("rate"), !(0...1).contains(number) {
                    throw CombinedMetricsError.invalidMetric("\(name).\(key) must be a fraction from 0 through 1.")
                }
                if key.lowercased().contains("count"), number < 0 {
                    throw CombinedMetricsError.invalidMetric("\(name).\(key) cannot be negative.")
                }
            }
        }
    }
}

private extension JSONValue {
    var numberValue: Double? { if case .number(let value) = self { return value }; return nil }
}
