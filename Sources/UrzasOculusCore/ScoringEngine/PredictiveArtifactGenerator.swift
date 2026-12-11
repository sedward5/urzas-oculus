import CryptoKit
import Foundation

public struct PredictiveRunManifest: Codable, Equatable, Sendable {
    public let schemaVersion: Int
    public let artifactType: String
    public let runID: String
    public let setCode: String
    public let modelVersion: String
    public let adapterVersion: String
    public let sourceCardSHA256: String
    public let scryfallSnapshotDescriptorSHA256: String
    public let sourceSnapshotGeneratedAt: String
    public let effectiveReviewedRelationshipsSHA256: String
    public let roleDetectionRegistrySHA256: String
    public let relationshipCatalogSchemaVersion: Int
    public let cutoff: String
    public let generatedAt: String
    public let inputCardCount: Int
    public let predictionCount: Int
    public let reviewedRelationshipCount: Int
    public let cardsWithReviewedRelationships: Int
    public let predictionPayloadSHA256: String
    public let dimensions: [String]
    public let limitations: [String]
}

public struct PredictiveRunArtifact: Codable, Equatable, Sendable {
    public let manifest: PredictiveRunManifest
    public let predictions: [PredictiveCardScore]
}

public enum PredictiveArtifactError: Error, Equatable {
    case invalidSetCode
    case mismatchedSet(String)
    case invalidAdapterManifest
    case invalidSourceManifest(String)
    case invalidCutoff
    case sourceSnapshotAfterCutoff
    case invalidRelationshipCatalog(String)
    case duplicateReviewedCard(String)
    case duplicateRelationship(String)
    case relationshipReferencesUnknownCard(String)
    case invalidRelationship(String)
    case duplicateInputCard(String)
}

public enum PredictiveArtifactGenerator {
    private struct SetSourceManifest: Decodable {
        let schemaVersion: Int
        let setCode: String
        let generatedAt: String
        let files: [SourceFile]
        enum CodingKeys: String, CodingKey {
            case schemaVersion = "schema_version"
            case setCode = "set_code"
            case generatedAt = "generated_at"
            case files
        }
    }

    private struct SourceFile: Decodable {
        let path: String
        let sha256: String?
        let records: Int?
    }

    private struct ScryfallSnapshotDescriptor: Encodable {
        let schemaVersion: Int
        let setCode: String
        let generatedAt: String
        let cardCatalogPath: String
        let cardCatalogSHA256: String
        let cardCount: Int
    }

    private struct ReviewedRelationshipCatalog: Decodable {
        let schemaVersion: Int
        let sets: [String: ReviewedSet]
        enum CodingKeys: String, CodingKey {
            case schemaVersion = "schema_version"
            case sets
        }
    }

    private struct ReviewedSet: Decodable {
        let cards: [ReviewedCard]
    }

    private struct ReviewedCard: Decodable {
        let scryfallID: String
        let setCode: String?
        let relationships: [ReviewedRelationship]?
        enum CodingKeys: String, CodingKey {
            case scryfallID = "scryfall_id"
            case setCode = "set_code"
            case relationships
        }
    }

    private struct ReviewedRelationship: Decodable {
        let archetypeID: String
        let role: String
        let reviewStatus: String
        let evidence: String?
        enum CodingKeys: String, CodingKey {
            case archetypeID = "archetype_id"
            case role
            case reviewStatus = "review_status"
            case evidence
        }
    }

    private struct EffectiveRelationship: Encodable {
        let archetypeID: String
        let role: String
        let evidence: String?
    }

    private struct EffectiveReviewedCard: Encodable {
        let scryfallID: String
        let relationships: [EffectiveRelationship]
    }

    private struct EffectiveReviewedCatalog: Encodable {
        let schemaVersion: Int
        let setCode: String
        let cards: [EffectiveReviewedCard]
    }

    public static func generate(
        cards: [CardRecord],
        adapterManifest: ScryfallNormalizedInputManifest,
        sourceManifestData: Data,
        relationshipCatalogData: Data,
        roleDetectionRegistryData: Data,
        setCode requestedSetCode: String,
        cutoff: String,
        generatedAt: Date = Date()
    ) throws -> PredictiveRunArtifact {
        let setCode = requestedSetCode.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
        guard !setCode.isEmpty else { throw PredictiveArtifactError.invalidSetCode }
        guard adapterManifest.schemaVersion == 1,
              adapterManifest.setCode == setCode,
              adapterManifest.cardCount == cards.count,
              isSHA256(adapterManifest.sourceSHA256) else {
            throw PredictiveArtifactError.invalidAdapterManifest
        }

        let sourceManifest: SetSourceManifest
        do {
            sourceManifest = try JSONDecoder().decode(SetSourceManifest.self, from: sourceManifestData)
        } catch {
            throw PredictiveArtifactError.invalidSourceManifest(String(describing: error))
        }
        guard sourceManifest.schemaVersion == 1, sourceManifest.setCode.uppercased() == setCode else {
            throw PredictiveArtifactError.invalidSourceManifest("Set identity or schema version does not match \(setCode).")
        }
        guard let sourceDate = parseISO8601(sourceManifest.generatedAt),
              let cutoffDate = parseISO8601(cutoff) else {
            throw PredictiveArtifactError.invalidCutoff
        }
        guard sourceDate <= cutoffDate else {
            throw PredictiveArtifactError.sourceSnapshotAfterCutoff
        }
        let scryfallFiles = sourceManifest.files.filter { $0.path.lowercased().contains("scryfall") }
        guard scryfallFiles.count == 1,
              let scryfallFileHash = scryfallFiles[0].sha256,
              scryfallFileHash == adapterManifest.sourceSHA256,
              scryfallFiles[0].records == cards.count else {
            throw PredictiveArtifactError.invalidSourceManifest(
                "Scryfall source file hash or record count does not match the normalized adapter input."
            )
        }
        let snapshotDescriptor = ScryfallSnapshotDescriptor(
            schemaVersion: sourceManifest.schemaVersion,
            setCode: setCode,
            generatedAt: sourceManifest.generatedAt,
            cardCatalogPath: scryfallFiles[0].path,
            cardCatalogSHA256: scryfallFileHash,
            cardCount: cards.count
        )
        let descriptorEncoder = JSONEncoder()
        descriptorEncoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        let snapshotDescriptorHash = sha256(try descriptorEncoder.encode(snapshotDescriptor))

        var cardsByID: [String: CardRecord] = [:]
        for card in cards {
            guard card.setCode == setCode else { throw PredictiveArtifactError.mismatchedSet(card.id) }
            guard cardsByID.updateValue(card, forKey: card.id) == nil else {
                throw PredictiveArtifactError.duplicateInputCard(card.id)
            }
        }
        guard !cards.isEmpty else { throw PredictiveArtifactError.invalidAdapterManifest }

        let catalog: ReviewedRelationshipCatalog
        do {
            catalog = try JSONDecoder().decode(ReviewedRelationshipCatalog.self, from: relationshipCatalogData)
        } catch {
            throw PredictiveArtifactError.invalidRelationshipCatalog(String(describing: error))
        }
        guard catalog.schemaVersion == 1 else {
            throw PredictiveArtifactError.invalidRelationshipCatalog("Unsupported reviewed relationship catalog schema.")
        }

        let roleRegistryHash = sha256(roleDetectionRegistryData)
        let reviewedCards = catalog.sets[setCode]?.cards ?? []
        var seenReviewedCards = Set<String>()
        var relationshipsByID: [String: [PredictiveArchetypeRelationship]] = [:]
        var seenRelationships = Set<String>()
        var reviewedRelationshipCount = 0
        var effectiveReviewedCards: [EffectiveReviewedCard] = []

        for reviewedCard in reviewedCards {
            guard seenReviewedCards.insert(reviewedCard.scryfallID).inserted else {
                throw PredictiveArtifactError.duplicateReviewedCard(reviewedCard.scryfallID)
            }
            if let reviewedSetCode = reviewedCard.setCode, reviewedSetCode.uppercased() != setCode {
                throw PredictiveArtifactError.mismatchedSet(reviewedCard.scryfallID)
            }
            let relationships = (reviewedCard.relationships ?? []).filter { $0.reviewStatus == "reviewed" }
            guard !relationships.isEmpty else { continue }
            guard cardsByID[reviewedCard.scryfallID] != nil else {
                throw PredictiveArtifactError.relationshipReferencesUnknownCard(reviewedCard.scryfallID)
            }
            var effectiveRelationships: [EffectiveRelationship] = []
            for relationship in relationships {
                let archetypeID = relationship.archetypeID.trimmingCharacters(in: .whitespacesAndNewlines)
                let role = relationship.role.trimmingCharacters(in: .whitespacesAndNewlines)
                guard !archetypeID.isEmpty, !role.isEmpty else {
                    throw PredictiveArtifactError.invalidRelationship(reviewedCard.scryfallID)
                }
                let key = "\(reviewedCard.scryfallID)|\(archetypeID)|\(role)"
                guard seenRelationships.insert(key).inserted else {
                    throw PredictiveArtifactError.duplicateRelationship(key)
                }
                relationshipsByID[reviewedCard.scryfallID, default: []].append(
                    PredictiveArchetypeRelationship(
                        archetypeID: archetypeID,
                        role: role,
                        reviewStatus: "reviewed",
                        evidence: relationship.evidence
                    )
                )
                effectiveRelationships.append(EffectiveRelationship(
                    archetypeID: archetypeID, role: role, evidence: relationship.evidence
                ))
                reviewedRelationshipCount += 1
            }
            if !effectiveRelationships.isEmpty {
                effectiveReviewedCards.append(EffectiveReviewedCard(
                    scryfallID: reviewedCard.scryfallID,
                    relationships: effectiveRelationships.sorted {
                        if $0.archetypeID != $1.archetypeID { return $0.archetypeID < $1.archetypeID }
                        if $0.role != $1.role { return $0.role < $1.role }
                        return ($0.evidence ?? "") < ($1.evidence ?? "")
                    }
                ))
            }
        }

        let sortedCards = cards.sorted { $0.id < $1.id }
        let predictions = try sortedCards.map { card in
            let relationships = (relationshipsByID[card.id] ?? []).sorted {
                if $0.archetypeID != $1.archetypeID { return $0.archetypeID < $1.archetypeID }
                return $0.role < $1.role
            }
            let roleMatches = try RoleDetectionEngine.evaluate(card: card, registryData: roleDetectionRegistryData)
            let detectionMatches = try RoleDetectionEngine.evaluateAll(card: card, registryData: roleDetectionRegistryData)
            return PredictiveScoringEngine.evaluate(
                card: card,
                relationships: relationships,
                roleDetections: roleMatches,
                detectionMatches: detectionMatches
            )
        }
        let predictionData = try encodePredictions(predictions)
        let payloadHash = sha256(predictionData)
        let effectiveCatalog = EffectiveReviewedCatalog(
            schemaVersion: catalog.schemaVersion,
            setCode: setCode,
            cards: effectiveReviewedCards.sorted { $0.scryfallID < $1.scryfallID }
        )
        let relationshipEncoder = JSONEncoder()
        relationshipEncoder.outputFormatting = [.sortedKeys, .withoutEscapingSlashes]
        let relationshipHash = sha256(try relationshipEncoder.encode(effectiveCatalog))
        let runIdentity = [
            setCode, PredictiveScoringEngine.modelVersion, adapterManifest.adapterVersion,
            adapterManifest.sourceSHA256, snapshotDescriptorHash, relationshipHash, roleRegistryHash, cutoff
        ].joined(separator: "|")
        let runID = sha256(Data(runIdentity.utf8))
        let manifest = PredictiveRunManifest(
            schemaVersion: 1,
            artifactType: "urzas-oculus-predictive-run",
            runID: runID,
            setCode: setCode,
            modelVersion: PredictiveScoringEngine.modelVersion,
            adapterVersion: adapterManifest.adapterVersion,
            sourceCardSHA256: adapterManifest.sourceSHA256,
            scryfallSnapshotDescriptorSHA256: snapshotDescriptorHash,
            sourceSnapshotGeneratedAt: sourceManifest.generatedAt,
            effectiveReviewedRelationshipsSHA256: relationshipHash,
            roleDetectionRegistrySHA256: roleRegistryHash,
            relationshipCatalogSchemaVersion: catalog.schemaVersion,
            cutoff: cutoff,
            generatedAt: formatISO8601(generatedAt),
            inputCardCount: cards.count,
            predictionCount: predictions.count,
            reviewedRelationshipCount: reviewedRelationshipCount,
            cardsWithReviewedRelationships: relationshipsByID.keys.count,
            predictionPayloadSHA256: payloadHash,
            dimensions: ["baselinePower", "roleValue", "synergyPotential", "archetypeFits", "contextSensitivity"],
            limitations: [
                "Experimental deterministic rule model; ordinal dimensions are not a pick score or probability.",
                "Predictive inputs contain normalized Scryfall card data, the versioned global role/synergy/downside detection registry, and explicitly reviewed archetype relationships; no 17Lands observations, rarity, picks, or win rates are used.",
                "The declared cutoff bounds the pinned set-catalog acquisition snapshot. It is not a reconstruction of every fact publicly knowable at that historical instant; the separately hashed relationship catalog has its own provenance.",
                "Set speed, curve demand, deck composition, and draft state are not modeled."
            ]
        )
        return PredictiveRunArtifact(manifest: manifest, predictions: predictions)
    }

    public static func encodePredictions(_ predictions: [PredictiveCardScore]) throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        return try encoder.encode(predictions)
    }

    public static func encodeManifest(_ manifest: PredictiveRunManifest) throws -> Data {
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
        return try encoder.encode(manifest)
    }

    private static func parseISO8601(_ value: String) -> Date? {
        let fractional = ISO8601DateFormatter()
        fractional.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = fractional.date(from: value) { return date }
        let standard = ISO8601DateFormatter()
        standard.formatOptions = [.withInternetDateTime]
        return standard.date(from: value)
    }

    private static func formatISO8601(_ date: Date) -> String {
        let formatter = ISO8601DateFormatter()
        formatter.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return formatter.string(from: date)
    }

    private static func sha256(_ data: Data) -> String {
        SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }

    private static func isSHA256(_ value: String) -> Bool {
        value.count == 64 && value.allSatisfy { $0.isHexDigit }
    }
}
