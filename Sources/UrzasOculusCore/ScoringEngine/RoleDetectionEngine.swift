import Foundation

/// One matched global detector. Multiple matches may establish the same functional role.
public struct RoleDetectionMatch: Codable, Equatable, Sendable {
    public let detectionID: String
    public let detectionType: String
    public let role: CardRole
    public let description: String

    public init(detectionID: String, detectionType: String, role: CardRole, description: String) {
        self.detectionID = detectionID
        self.detectionType = detectionType
        self.role = role
        self.description = description
    }
}


/// One matched global detector, regardless of whether it describes a role, synergy, or downside.
public struct CardDetectionMatch: Codable, Equatable, Sendable {
    public let detectionID: String
    public let detectionType: String
    public let description: String
    public let originExamples: [String]

    public init(detectionID: String, detectionType: String, description: String, originExamples: [String] = []) {
        self.detectionID = detectionID
        self.detectionType = detectionType
        self.description = description
        self.originExamples = originExamples
    }

    private enum CodingKeys: String, CodingKey {
        case detectionID, detectionType, description, originExamples
    }

    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        detectionID = try container.decode(String.self, forKey: .detectionID)
        detectionType = try container.decode(String.self, forKey: .detectionType)
        description = try container.decode(String.self, forKey: .description)
        originExamples = try container.decodeIfPresent([String].self, forKey: .originExamples) ?? []
    }
}

/// Executes the shared global detection registry against normalized Scryfall facts.
/// Only registry entries with a role.* detection_type contribute to functional roles.
public enum RoleDetectionEngine {
    public static let supportedDetectionTypes: Set<String> = [
        "role.removal", "role.interaction", "role.card_advantage", "role.ramp", "role.fixing",
        "role.evasion", "role.finisher", "role.sweeper", "role.recursion", "role.token_maker"
    ]

    /// Returns every supported scoring detector, not only functional roles.
    /// Synergy and downside detections are evidence inputs to the predictive dimensions.
    public static func evaluateAll(card: CardRecord, registryData: Data) throws -> [CardDetectionMatch] {
        let payload: Any
        do { payload = try JSONSerialization.jsonObject(with: registryData) }
        catch { throw RoleDetectionError.invalidRegistry("Registry is not valid JSON: \(error)") }
        guard let root = payload as? [String: Any],
              root["schema_version"] as? Int == 2,
              let detections = root["detections"] as? [String: Any] else {
            throw RoleDetectionError.invalidRegistry("Registry must use schema_version 2 and contain a detections object.")
        }
        return detections.keys.sorted().compactMap { identifier in
            guard let definition = detections[identifier] as? [String: Any],
                  let type = definition["detection_type"] as? String,
                  supportedDetectionTypes.contains(type) || type == "synergy" || type == "downside" else { return nil }
            // Synergy detectors originate in set-specific archetype policies.
            // Keep only this set's origins, then preserve their archetype/role paths as evidence.
            let allOriginExamples = definition["origin_examples"] as? [String] ?? []
            let currentSet = card.setCode.uppercased()
            let applicableOrigins = type == "synergy"
                ? allOriginExamples.filter { example in
                    example.split(separator: "/", omittingEmptySubsequences: true).first.map(String.init)?.uppercased() == currentSet
                }
                : []
            if type == "synergy" && applicableOrigins.isEmpty { return nil }
            guard let selector = definition["selector"],
                  matches(selector: selector, card: card) else { return nil }
            let originLabels = applicableOrigins.compactMap { $0.split(separator: "/", omittingEmptySubsequences: true).last.map(String.init) }
            let description = definition["description"] as? String
                ?? (originLabels.isEmpty ? type : originLabels.joined(separator: ", "))
            return CardDetectionMatch(
                detectionID: identifier,
                detectionType: type,
                description: description,
                originExamples: applicableOrigins
            )
        }
    }

    public static func evaluate(card: CardRecord, registryData: Data) throws -> [RoleDetectionMatch] {
        try evaluateAll(card: card, registryData: registryData).compactMap { match in
            guard let role = role(for: match.detectionType) else { return nil }
            return RoleDetectionMatch(
                detectionID: match.detectionID,
                detectionType: match.detectionType,
                role: role,
                description: match.description
            )
        }
    }

    private static func role(for type: String) -> CardRole? {
        switch type {
        case "role.removal": return .removal
        case "role.interaction": return .interaction
        case "role.card_advantage": return .cardAdvantage
        case "role.ramp": return .ramp
        case "role.fixing": return .fixing
        case "role.evasion": return .evasion
        case "role.finisher": return .finisher
        case "role.sweeper": return .sweeper
        case "role.recursion": return .recursion
        case "role.token_maker": return .tokenMaker
        default: return nil
        }
    }

    private static func matches(selector: Any, card: CardRecord) -> Bool {
        guard let object = selector as? [String: Any] else { return false }
        if let children = object["all"] as? [Any] {
            return !children.isEmpty && children.allSatisfy { matches(selector: $0, card: card) }
        }
        if let children = object["any"] as? [Any] {
            return !children.isEmpty && children.contains { matches(selector: $0, card: card) }
        }
        guard let field = object["field"] as? String, let op = object["op"] as? String,
              let expected = object["value"] else { return false }
        let values = fieldValues(field, card)
        guard !values.isEmpty else { return false }
        switch op {
        case "contains":
            if field == "keywords" {
                return values.contains { $0.caseInsensitiveCompare(String(describing: expected)) == .orderedSame }
            }
            return values.contains { $0.localizedCaseInsensitiveContains(String(describing: expected)) }
        case "equals":
            return values.contains { $0.caseInsensitiveCompare(String(describing: expected)) == .orderedSame }
        case "matches":
            guard let pattern = expected as? String,
                  let regex = try? NSRegularExpression(pattern: pattern, options: [.caseInsensitive, .dotMatchesLineSeparators]) else {
                return false
            }
            return values.contains { regex.firstMatch(in: $0, range: NSRange($0.startIndex..., in: $0)) != nil }
        case "gte", "lte":
            guard let target = Double(String(describing: expected)) else { return false }
            return values.compactMap(Double.init).contains { op == "gte" ? $0 >= target : $0 <= target }
        default:
            return false
        }
    }

    private static func fieldValues(_ field: String, _ card: CardRecord) -> [String] {
        let faces = card.cardFaces
        switch field {
        case "oracle_text":
            return ([card.oracleText] + faces.map(\.oracleText)).compactMap { $0 }.map(stripReminderText)
        case "type_line": return ([card.typeLine] + faces.map(\.typeLine)).compactMap { $0 }
        case "keywords": return card.keywords
        case "mana_value": return card.manaValue.map { [String($0)] } ?? []
        case "power": return ([card.power] + faces.map(\.power)).compactMap { $0 }
        case "toughness": return ([card.toughness] + faces.map(\.toughness)).compactMap { $0 }
        default: return []
        }
    }

    private static func stripReminderText(_ value: String) -> String {
        var result = value
        while true {
            let next = result.replacingOccurrences(of: #"\([^()]*\)"#, with: " ", options: .regularExpression)
            if next == result { return result }
            result = next
        }
    }
}

public enum RoleDetectionError: Error, Equatable {
    case invalidRegistry(String)
}
