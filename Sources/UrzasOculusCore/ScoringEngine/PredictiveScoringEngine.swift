import Foundation

/// A source-backed relationship between a card and a named set archetype.
/// Reviewed relationships and set-scoped detector origins can both establish fit evidence.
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

private struct ArchetypeEvidence {
    var detectionIDs: Set<String> = []
    var roleNames: Set<String> = []
    var evidence: Set<String> = []
    var detectionRoles: [String: Set<String>] = [:]
    var reviewedRoleNames: Set<String> = []
    var hasReviewedRelationships = false
}

/// First deterministic feature-rule model. It uses normalized Scryfall facts, the
/// versioned global role-detection registry, set-scoped archetype detector origins, and reviewed relationships.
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
        let functionalRoleCategories: Set<CardRole> = [.removal, .interaction, .cardAdvantage, .ramp, .fixing, .evasion, .finisher, .sweeper, .recursion, .tokenMaker]
        // Structural suggestions remain available to the review tool, but scoring roles
        // are sourced exclusively from the typed global detection registry.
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
        var detectorEvidenceByArchetype: [String: ArchetypeEvidence] = [:]
        var allEvidenceByArchetype: [String: ArchetypeEvidence] = [:]
        for match in synergyDetections {
            for origin in match.originExamples {
                let parts = origin.split(separator: "/", omittingEmptySubsequences: true)
                guard parts.count >= 3, String(parts[0]).uppercased() == card.setCode.uppercased() else { continue }
                let archetypeID = String(parts[1])
                let roleName = parts.dropFirst(2).joined(separator: "-").lowercased()
                var detectorEvidence = detectorEvidenceByArchetype[archetypeID] ?? ArchetypeEvidence()
                detectorEvidence.detectionIDs.insert(match.detectionID)
                detectorEvidence.roleNames.insert(roleName)
                detectorEvidence.detectionRoles[match.detectionID, default: []].insert(roleName)
                detectorEvidence.evidence.insert("\(roleName) (\(match.detectionID))")
                detectorEvidenceByArchetype[archetypeID] = detectorEvidence
                var combinedEvidence = allEvidenceByArchetype[archetypeID] ?? ArchetypeEvidence()
                combinedEvidence.detectionIDs.insert(match.detectionID)
                combinedEvidence.roleNames.insert(roleName)
                combinedEvidence.detectionRoles[match.detectionID, default: []].insert(roleName)
                combinedEvidence.evidence.insert("\(roleName) (\(match.detectionID))")
                allEvidenceByArchetype[archetypeID] = combinedEvidence
            }
        }
        for relationship in reviewed {
            var evidence = allEvidenceByArchetype[relationship.archetypeID] ?? ArchetypeEvidence()
            evidence.roleNames.insert(relationship.role.lowercased())
            evidence.reviewedRoleNames.insert(relationship.role.lowercased())
            evidence.hasReviewedRelationships = true
            if let text = relationship.evidence, !text.isEmpty { evidence.evidence.insert(text) }
            allEvidenceByArchetype[relationship.archetypeID] = evidence
        }
        let archetypeFits = allEvidenceByArchetype.map { id, evidence in
            let value = archetypeFitValue(evidence)
            let detail = evidence.evidence.sorted().joined(separator: "; ")
            let source = evidence.hasReviewedRelationships ? "Reviewed relationships and " : ""
            return PredictiveArchetypeFit(
                archetypeID: id,
                value: value,
                confidence: evidence.hasReviewedRelationships ? .medium : .low,
                evidence: "\(source)matched set-scoped signal roles: \(detail)."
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
            } else if body < manaValue * 2 - 2 {
                power = 2; powerFeatures.append("creature.body-clearly-below-cost")
                powerNotes.append("Printed body is materially below the broad mana-value benchmark; text may compensate.")
            } else {
                powerFeatures.append("creature.body-neutral-band")
                powerNotes.append("Printed body is within the broad neutral band for its mana value.")
            }
        } else if roleSet.contains(.removal), (manaValue ?? 99) <= 3 {
            power = 4; powerFeatures.append("spell.cheap-removal")
            powerNotes.append("Low-cost interaction is a meaningful standalone contribution.")
        } else if roleSet.contains(.cardAdvantage) || roleSet.contains(.sweeper)
                    || roleSet.contains(.finisher) || roleSet.contains(.recursion) {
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

        // Score the strongest single archetype fit rather than adding unrelated archetypes together.
        // A coherent enabler/support plus payoff in the same archetype earns the highest synergy value.
        let reviewedGroups = Dictionary(grouping: reviewed, by: \.archetypeID)
        let hasReviewedPair = reviewedGroups.values.contains { items in
            let roles = Set(items.map { Self.archetypeRoleClass($0.role) }.compactMap { $0 })
            return roles.contains("payoff") && (roles.contains("enabler") || roles.contains("support"))
        }
        let detectorFitValues = detectorEvidenceByArchetype.values.map(archetypeFitValue)
        let unscopedSynergyCount = synergyDetections.filter { $0.originExamples.isEmpty }.count
        let detectorSynergyValue = detectorFitValues.max()
            ?? (unscopedSynergyCount > 0 ? min(5, 2 + min(2, unscopedSynergyCount)) : 2)
        let hasCoherentArchetypePair = allEvidenceByArchetype.values.contains(where: Self.hasCoherentRolePair)
        let synergyValue = hasCoherentArchetypePair
            ? min(5, max(3, detectorSynergyValue + 1))
            : detectorSynergyValue
        let distinctSynergyDetections = Set(synergyDetections.map(\.detectionID))
        let hasCoherentRelationship = hasCoherentArchetypePair
        var synergyFeatures = distinctSynergyDetections.sorted().map { "detection.synergy.\($0)" }
        synergyFeatures += archetypeFits.map { "archetype-fit.\($0.archetypeID)" }
        if hasCoherentRelationship { synergyFeatures.append("relationship.coherent-enabler-payoff") }
        let synergyRationale: String
        if detectorEvidenceByArchetype.isEmpty && !hasReviewedPair {
            synergyRationale = archetypeFits.isEmpty
                ? "No set-scoped synergy detector or coherent reviewed enabler/payoff relationship matched."
                : "Reviewed archetype fits are shown separately; no set-scoped detector role pair increases the synergy-potential dimension."
        } else {
            synergyRationale = "Synergy reflects the strongest individual archetype fit. Set-scoped detector roles prevent unrelated archetypes from accumulating into an inflated score; actual deck density is not known."
        }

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
                "Archetype fit uses set-scoped detector origins and reviewed relationships, but does not model deck density or actual draft composition.",
                "Set speed, curve demand, deck composition, and draft state are not modeled yet."
            ]
        )
    }

    private static func archetypeRoleClass(_ role: String) -> String? {
        let normalized = role.lowercased().replacingOccurrences(of: "_", with: "-")
        if normalized.contains("payoff") || normalized.contains("signpost") { return "payoff" }
        if normalized.contains("enabler") || normalized.contains("outlet")
            || normalized.contains("fodder") || normalized.contains("maker") { return "enabler" }
        if normalized.contains("support") || normalized.contains("bridge")
            || normalized.contains("conversion") || normalized.contains("action") { return "support" }
        return nil
    }

    private static func hasCoherentRolePair(_ evidence: ArchetypeEvidence) -> Bool {
        let detectionClasses = evidence.detectionRoles.mapValues { Set($0.compactMap(archetypeRoleClass)) }
        let enablerIDs = Set(detectionClasses.compactMap { id, classes in
            classes.contains("enabler") || classes.contains("support") ? id : nil
        })
        let payoffIDs = Set(detectionClasses.compactMap { id, classes in
            classes.contains("payoff") ? id : nil
        })
        let detectedPair = enablerIDs.contains { enablerID in
            payoffIDs.contains { payoffID in payoffID != enablerID }
        }
        let reviewedClasses = Set(evidence.reviewedRoleNames.compactMap(archetypeRoleClass))
        let reviewedPair = reviewedClasses.contains("payoff")
            && (reviewedClasses.contains("enabler") || reviewedClasses.contains("support"))
        let allDetectedClasses = Set(detectionClasses.values.flatMap { $0 })
        let mixedPair = (reviewedClasses.contains("payoff")
                            && (allDetectedClasses.contains("enabler") || allDetectedClasses.contains("support")))
            || ((reviewedClasses.contains("enabler") || reviewedClasses.contains("support"))
                            && allDetectedClasses.contains("payoff"))
        return detectedPair || reviewedPair || mixedPair
    }

    private static func archetypeFitValue(_ evidence: ArchetypeEvidence) -> Int {
        let roleClasses = Set(evidence.roleNames.compactMap(archetypeRoleClass))
        if hasCoherentRolePair(evidence) { return 5 }
        if roleClasses.contains("payoff") || evidence.detectionIDs.count >= 2 { return 4 }
        return 3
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
