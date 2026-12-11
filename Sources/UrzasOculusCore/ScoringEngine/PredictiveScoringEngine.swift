import Foundation

/// A source-backed relationship between a card and a named set archetype.
/// Only reviewed relationships are accepted as archetype-fit evidence.
public struct PredictiveArchetypeRelationship: Codable, Equatable, Sendable {
    public let archetypeID: String
    public let role: String
    public let reviewStatus: String
    public let evidence: String?

    public init(archetypeID: String, role: String, reviewStatus: String = "reviewed", evidence: String? = nil) {
        self.archetypeID = archetypeID
        self.role = role
        self.reviewStatus = reviewStatus
        self.evidence = evidence
    }
}

public struct PredictiveDimensionScore: Codable, Equatable, Sendable {
    public let value: Int
    public let confidence: EvaluationConfidence
    public let rationale: String
    public let featureIDs: [String]

    public init(value: Int, confidence: EvaluationConfidence, rationale: String, featureIDs: [String]) {
        self.value = value
        self.confidence = confidence
        self.rationale = rationale
        self.featureIDs = featureIDs
    }
}

public struct PredictiveArchetypeFit: Codable, Equatable, Sendable {
    public let archetypeID: String
    public let value: Int
    public let confidence: EvaluationConfidence
    public let evidence: String

    public init(archetypeID: String, value: Int, confidence: EvaluationConfidence, evidence: String) {
        self.archetypeID = archetypeID
        self.value = value
        self.confidence = confidence
        self.evidence = evidence
    }
}

/// Intrinsic, pre-17Lands card assessment. There is deliberately no aggregate grade:
/// the dimensions describe different properties and have no validated exchange rate.
public struct PredictiveCardScore: Codable, Equatable, Sendable, Identifiable {
    public let id: String
    public let oracleID: String?
    public let cardName: String
    public let setCode: String
    public let modelVersion: String
    public let baselinePower: PredictiveDimensionScore
    public let roleValue: PredictiveDimensionScore
    public let synergyPotential: PredictiveDimensionScore
    public let archetypeFits: [PredictiveArchetypeFit]
    public let contextSensitivity: PredictiveDimensionScore
    public let roles: [CardRole]
    public let roleDetections: [RoleDetectionMatch]
    public let detectionMatches: [CardDetectionMatch]
    public let limitations: [String]

    public init(id: String, oracleID: String?, cardName: String, setCode: String, modelVersion: String,
                baselinePower: PredictiveDimensionScore, roleValue: PredictiveDimensionScore,
                synergyPotential: PredictiveDimensionScore, archetypeFits: [PredictiveArchetypeFit],
                contextSensitivity: PredictiveDimensionScore, roles: [CardRole], roleDetections: [RoleDetectionMatch] = [],
                detectionMatches: [CardDetectionMatch] = [], limitations: [String]) {
        self.id = id
        self.oracleID = oracleID
        self.cardName = cardName
        self.setCode = setCode
        self.modelVersion = modelVersion
        self.baselinePower = baselinePower
        self.roleValue = roleValue
        self.synergyPotential = synergyPotential
        self.archetypeFits = archetypeFits
        self.contextSensitivity = contextSensitivity
        self.roles = roles
        self.roleDetections = roleDetections
        self.detectionMatches = detectionMatches
        self.limitations = limitations
    }

    private enum CodingKeys: String, CodingKey {
        case id, oracleID, cardName, setCode, modelVersion, baselinePower, roleValue
        case synergyPotential, archetypeFits, contextSensitivity, roles, roleDetections, detectionMatches, limitations
    }

    /// Older 0.1.x artifacts predate roleDetections and detectionMatches; decode them with empty evidence lists.
    public init(from decoder: Decoder) throws {
        let container = try decoder.container(keyedBy: CodingKeys.self)
        id = try container.decode(String.self, forKey: .id)
        oracleID = try container.decodeIfPresent(String.self, forKey: .oracleID)
        cardName = try container.decode(String.self, forKey: .cardName)
        setCode = try container.decode(String.self, forKey: .setCode)
        modelVersion = try container.decode(String.self, forKey: .modelVersion)
        baselinePower = try container.decode(PredictiveDimensionScore.self, forKey: .baselinePower)
        roleValue = try container.decode(PredictiveDimensionScore.self, forKey: .roleValue)
        synergyPotential = try container.decode(PredictiveDimensionScore.self, forKey: .synergyPotential)
        archetypeFits = try container.decode([PredictiveArchetypeFit].self, forKey: .archetypeFits)
        contextSensitivity = try container.decode(PredictiveDimensionScore.self, forKey: .contextSensitivity)
        roles = try container.decode([CardRole].self, forKey: .roles)
        roleDetections = try container.decodeIfPresent([RoleDetectionMatch].self, forKey: .roleDetections) ?? []
        detectionMatches = try container.decodeIfPresent([CardDetectionMatch].self, forKey: .detectionMatches) ?? []
        limitations = try container.decode([String].self, forKey: .limitations)
    }
}

/// First deterministic feature-rule model. It uses normalized Scryfall facts, the
/// versioned global role-detection registry, and explicitly reviewed archetype relationships.
/// It never reads 17Lands data,
/// rarity, pick behavior, or game outcomes.
public enum PredictiveScoringEngine {
    public static let modelVersion = "predictive-rules-0.2.0"

    public static func evaluate(
        card: CardRecord,
        relationships: [PredictiveArchetypeRelationship] = [],
        roleDetections: [RoleDetectionMatch],
        detectionMatches: [CardDetectionMatch] = []
    ) -> PredictiveCardScore {
        let text = ([card.oracleText] + card.cardFaces.map(\.oracleText))
            .compactMap { $0 }.joined(separator: "\n").lowercased()
        let typeLine = ([card.typeLine] + card.cardFaces.map(\.typeLine))
            .compactMap { $0 }.joined(separator: "\n").lowercased()
        let functionalRoleCategories: Set<CardRole> = [.removal, .interaction, .cardAdvantage, .ramp, .fixing, .evasion, .finisher, .sweeper, .recursion]
        // Structural suggestions remain available to the review tool, but these eight
        // scoring roles are sourced exclusively from the typed global detection registry.
        let structuralRoles = CardEvaluationEngine.evaluate(card: card).suggestions.map(\.role).filter { !functionalRoleCategories.contains($0) }
        let detectedRoles = Set(roleDetections.map(\.role))
        let roles = Array(Set(structuralRoles).union(detectedRoles)).sorted { $0.rawValue < $1.rawValue }
        let roleSet = Set(roles)
        let manaValue = card.manaValue
        let creature = typeLine.contains("creature")
        let body = bestCreatureBody(card: card)
        let synergyDetections = detectionMatches.filter { $0.detectionType == "synergy" }
        let downsideDetections = detectionMatches.filter { $0.detectionType == "downside" }
        let reviewed = relationships.filter { $0.reviewStatus == "reviewed" && !$0.archetypeID.isEmpty }
        let archetypeFits = Dictionary(grouping: reviewed, by: \.archetypeID).map { id, items in
            let roleNames = Set(items.map { $0.role.lowercased() })
            let strong = roleNames.contains("payoff") || roleNames.contains("signpost")
            let value = strong ? 4 : 3
            let evidence = items.compactMap(\.evidence).filter { !$0.isEmpty }.joined(separator: " ")
            return PredictiveArchetypeFit(
                archetypeID: id,
                value: value,
                confidence: .medium,
                evidence: evidence.isEmpty ? "Reviewed card-to-archetype relationship." : evidence
            )
        }.sorted { $0.archetypeID < $1.archetypeID }

        var power = 3
        var powerFeatures = ["baseline.neutral"]
        var powerNotes = ["Starts at the functional Limited baseline."]
        if creature, let manaValue, let body {
            // Use a wider neutral band. The previous 2x-MV threshold penalized
            // serviceable bodies (for example, a 4/4 for five) as below-rate by default.
            if body >= manaValue * 2 + 2 {
                power = 4; powerFeatures.append("creature.body-clearly-above-cost")
                powerNotes.append("Printed body is materially above the broad mana-value benchmark.")
            } else if body <= manaValue * 2 - 2 {
                power = 2; powerFeatures.append("creature.body-clearly-below-cost")
                powerNotes.append("Printed body is materially below the broad mana-value benchmark; text may compensate.")
            } else {
                powerFeatures.append("creature.body-neutral-band")
                powerNotes.append("Printed body is within the broad neutral band for its mana value.")
            }
        } else if roleSet.contains(.removal), (manaValue ?? 99) <= 3 {
            power = 4; powerFeatures.append("spell.cheap-removal")
            powerNotes.append("Low-cost interaction is a meaningful standalone contribution.")
        } else if roleSet.contains(.cardAdvantage) || roleSet.contains(.sweeper) || roleSet.contains(.finisher) {
            power = 4; powerFeatures.append("spell.high-impact-effect")
            powerNotes.append("Rules text contains a high-impact Limited effect.")
        } else if (manaValue ?? 0) >= 6 && !roleSet.contains(.finisher) {
            power = 2; powerFeatures.append("cost.high-mana-value")
            powerNotes.append("High mana value without a detected closing role raises the opportunity cost.")
        }
        if card.keywords.contains(where: { ["flying", "menace", "deathtouch", "ward", "hexproof"].contains($0.lowercased()) }) {
            power = min(5, power + 1)
            powerFeatures.append("keyword.relevant-combat-or-resilience")
            powerNotes.append("A recognized evasion or resilience keyword improves the card's baseline contribution.")
        }

        let usefulRoleCount = detectedRoles.count
        // Distinct roles provide breadth, but a long modal text box must not turn into
        // an automatic 5. Downside detections reduce the value of those roles.
        let rawRoleValue = min(4, 2 + min(2, usefulRoleCount))
        let roleValue = max(1, rawRoleValue - (downsideDetections.isEmpty ? 0 : 1))
        var roleFeatures = roleDetections.map { "detection.\($0.detectionID)" }.sorted()
        let downsideFeatures = downsideDetections.map { "detection.downside.\($0.detectionID)" }.sorted()
        roleFeatures += downsideFeatures
        roleFeatures.sort()
        let roleRationale = usefulRoleCount == 0 && downsideDetections.isEmpty
            ? "No global functional-role or downside detection matched this card."
            : "Global detections establish \(usefulRoleCount) distinct functional role(s); downside evidence is applied as a bounded quality adjustment. Multiple detectors for one role count once."

        // Synergy is now driven by explicit mechanic detectors and coherent reviewed
        // archetype relationships. Generic mechanic words alone no longer earn points.
        let relationshipGroups = Dictionary(grouping: reviewed, by: \.archetypeID)
        let hasCoherentRelationship = relationshipGroups.values.contains { items in
            let roles = Set(items.map { $0.role.lowercased() })
            return roles.contains("payoff") && (roles.contains("enabler") || roles.contains("supporting") || roles.contains("bridge"))
        }
        let distinctSynergyDetections = Set(synergyDetections.map(\.detectionID))
        let synergyValue = min(5, 2 + min(2, distinctSynergyDetections.count) + (hasCoherentRelationship ? 1 : 0))
        var synergyFeatures = distinctSynergyDetections.sorted().map { "detection.synergy.\($0)" }
        if hasCoherentRelationship { synergyFeatures.append("relationship.coherent-enabler-payoff") }
        let synergyRationale = synergyFeatures.isEmpty
            ? "No explicit synergy detector or coherent reviewed enabler/payoff relationship matched."
            : "Synergy is supported by explicit mechanic detections and/or a reviewed enabler-to-payoff relationship; actual deck density is not known."

        let conditionalTerms = ["if you", "whenever", "when you", "for each", "as long as", "unless", "choose one", "you may", "among"]
        let conditions = conditionalTerms.filter { text.contains($0) }
        let contextValue = min(5, 2 + min(3, conditions.count + (downsideDetections.isEmpty ? 0 : 1)))
        let contextFeatures = conditions.map { "context.\($0.replacingOccurrences(of: " ", with: "-"))" } + downsideFeatures
        let contextRationale = conditions.isEmpty && downsideDetections.isEmpty
            ? "Few explicit conditional or downside signals were detected; actual matchup and deck context can still matter."
            : "Rules text contains conditional or downside signals, so realized value is more context-sensitive."

        return PredictiveCardScore(
            id: card.id,
            oracleID: card.oracleID,
            cardName: card.name,
            setCode: card.setCode,
            modelVersion: modelVersion,
            baselinePower: PredictiveDimensionScore(value: power, confidence: .low, rationale: powerNotes.joined(separator: " "), featureIDs: powerFeatures),
            roleValue: PredictiveDimensionScore(value: roleValue, confidence: .low, rationale: roleRationale, featureIDs: roleFeatures),
            synergyPotential: PredictiveDimensionScore(value: synergyValue, confidence: .low, rationale: synergyRationale, featureIDs: synergyFeatures),
            archetypeFits: archetypeFits,
            contextSensitivity: PredictiveDimensionScore(value: contextValue, confidence: .low, rationale: contextRationale, featureIDs: contextFeatures),
            roles: roles,
            roleDetections: roleDetections,
            detectionMatches: detectionMatches,
            limitations: [
                "Experimental rule model; ordinal dimensions are not a pick score or probability.",
                "Creature body benchmark is intentionally simple and does not understand combat math or format-specific removal.",
                "Archetype fit is absent unless reviewed relationships are explicitly supplied.",
                "Set speed, curve demand, deck composition, and draft state are not modeled yet."
            ]
        )
    }

    private static func bestCreatureBody(card: CardRecord) -> Double? {
        if let powerText = card.power, let toughnessText = card.toughness,
           let power = Double(powerText), let toughness = Double(toughnessText) {
            return power + toughness
        }
        guard let frontFace = card.cardFaces.first,
              let power = frontFace.power.flatMap(Double.init),
              let toughness = frontFace.toughness.flatMap(Double.init) else {
            return nil
        }
        return power + toughness
    }
}
