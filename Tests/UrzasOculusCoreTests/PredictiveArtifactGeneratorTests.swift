import Foundation
import XCTest
@testable import UrzasOculusCore

final class PredictiveArtifactGeneratorTests: XCTestCase {
    private let sourceHash = String(repeating: "a", count: 64)
    private let roleRegistry = Data(#"{"schema_version":2,"registry_version":"test","detections":{"test-removal":{"detection_type":"role.removal","description":"Fixture removal","selector":{"field":"oracle_text","op":"contains","value":"destroy target creature"}}}}"#.utf8)

    private func sourceManifest(set: String, generatedAt: String = "2026-11-24T12:00:00Z", sourceSHA256: String? = nil) -> Data {
        let sourceHashValue = sourceSHA256 ?? sourceHash
        return Data("""
        {
          "schema_version": 1,
          "set_code": "\(set)",
          "generated_at": "\(generatedAt)",
          "files": [
            {"path":"scryfall/test-cards.json","sha256":"\(sourceHashValue)","records":1}
          ]
        }
        """.utf8)
    }

    private func relationshipCatalog(_ cards: String) -> Data {
        Data("""
        {
          "schema_version": 1,
          "sets": {
            "HOB": {
              "cards": \(cards)
            }
          }
        }
        """.utf8)
    }

    private func generate(
        set: String = "HOB",
        cards: [CardRecord]? = nil,
        relationships: Data? = nil,
        source: Data? = nil,
        cutoff: String = "2026-11-24T12:00:00Z",
        generatedAt: Date = Date(timeIntervalSince1970: 1_795_520_000)
    ) throws -> PredictiveRunArtifact {
        let inputCards = cards ?? [
            CardRecord(id: "printing-1", oracleID: "oracle-1", name: "Reviewed Card",
                       setCode: set, manaValue: 2, typeLine: "Creature — Human",
                       oracleText: "Create a token.")
        ]
        let adapter = ScryfallNormalizedInputManifest(
            setCode: set, sourceSHA256: sourceHash, cardCount: inputCards.count
        )
        let catalog = relationships ?? relationshipCatalog("""
        [
          {
            "scryfall_id": "printing-1",
            "set_code": "HOB",
            "relationships": [
              {
                "archetype_id": "humans",
                "role": "payoff",
                "review_status": "reviewed",
                "evidence": "Explicitly named in the official guide."
              },
              {
                "archetype_id": "goblins",
                "role": "candidate",
                "review_status": "candidate",
                "evidence": "Not reviewed."
              }
            ]
          }
        ]
        """)
        return try PredictiveArtifactGenerator.generate(
            cards: inputCards,
            adapterManifest: adapter,
            sourceManifestData: source ?? sourceManifest(set: set),
            relationshipCatalogData: catalog,
            roleDetectionRegistryData: roleRegistry,
            setCode: set,
            cutoff: cutoff,
            generatedAt: generatedAt
        )
    }

    func testGeneratesOnlyExplicitlyReviewedRelationships() throws {
        let artifact = try generate()
        XCTAssertEqual(artifact.manifest.setCode, "HOB")
        XCTAssertEqual(artifact.manifest.inputCardCount, 1)
        XCTAssertEqual(artifact.manifest.predictionCount, 1)
        XCTAssertEqual(artifact.manifest.reviewedRelationshipCount, 1)
        XCTAssertEqual(artifact.manifest.cardsWithReviewedRelationships, 1)
        XCTAssertEqual(artifact.predictions.first?.archetypeFits.map(\.archetypeID), ["humans"])
        XCTAssertEqual(artifact.predictions.first?.archetypeFits.first?.value, 4)
        XCTAssertEqual(artifact.manifest.dimensions.count, 5)
        XCTAssertFalse(artifact.manifest.limitations.isEmpty)
    }

    func testPredictiveArtifactUsesGlobalRoleDetectionsAndFingerprintsRegistry() throws {
        let removal = CardRecord(id: "printing-1", name: "Removal Spell", setCode: "HOB",
                                 manaValue: 2, typeLine: "Instant",
                                 oracleText: "Destroy target creature.")
        let artifact = try generate(cards: [removal])
        let score = try XCTUnwrap(artifact.predictions.first)
        XCTAssertEqual(score.roleValue.value, 3)
        XCTAssertEqual(score.roleDetections.map(\.detectionID), ["test-removal"])
        XCTAssertEqual(score.detectionMatches.map(\.detectionID), ["test-removal"])
        XCTAssertEqual(artifact.manifest.roleDetectionRegistrySHA256.count, 64)
    }

    func testRunIdentityAndPredictionPayloadAreStableAcrossGenerationTimes() throws {
        let first = try generate(generatedAt: Date(timeIntervalSince1970: 1_795_520_000))
        let second = try generate(generatedAt: Date(timeIntervalSince1970: 1_795_530_000))
        XCTAssertEqual(first.manifest.runID, second.manifest.runID)
        XCTAssertEqual(first.manifest.predictionPayloadSHA256, second.manifest.predictionPayloadSHA256)
        XCTAssertEqual(
            try PredictiveArtifactGenerator.encodePredictions(first.predictions),
            try PredictiveArtifactGenerator.encodePredictions(second.predictions)
        )
        XCTAssertNotEqual(first.manifest.generatedAt, second.manifest.generatedAt)
    }

    func testUnreviewedCandidatesDoNotChangeRunIdentityOrPredictions() throws {
        let withCandidate = try generate()
        let reviewedOnly = relationshipCatalog("""
        [
          {
            "scryfall_id": "printing-1",
            "set_code": "HOB",
            "relationships": [
              {
                "archetype_id": "humans",
                "role": "payoff",
                "review_status": "reviewed",
                "evidence": "Explicitly named in the official guide."
              }
            ]
          }
        ]
        """)
        let withoutCandidate = try generate(relationships: reviewedOnly)
        XCTAssertEqual(withCandidate.manifest.runID, withoutCandidate.manifest.runID)
        XCTAssertEqual(withCandidate.manifest.predictionPayloadSHA256, withoutCandidate.manifest.predictionPayloadSHA256)
    }

    func testUnrelated17LandsManifestMetadataDoesNotChangePredictiveRun() throws {
        let sourceWithEmpiricalMetadata = Data("""
        {
          "schema_version": 1,
          "set_code": "HOB",
          "generated_at": "2026-11-24T12:00:00Z",
          "files": [
            {"path":"scryfall/test-cards.json","sha256":"\(sourceHash)","records":1}
          ],
          "17lands": {"catalog_status":"updated","archives":{"draft":{"sha256":"different"}}}
        }
        """.utf8)
        let baseline = try generate()
        let withEmpiricalMetadata = try generate(source: sourceWithEmpiricalMetadata)
        XCTAssertEqual(baseline.manifest.runID, withEmpiricalMetadata.manifest.runID)
        XCTAssertEqual(
            baseline.manifest.predictionPayloadSHA256,
            withEmpiricalMetadata.manifest.predictionPayloadSHA256
        )
    }

    func testSetWithoutReviewedRelationshipsStillProducesPredictions() throws {
        let card = CardRecord(id: "trk-printing", name: "TRK Card", setCode: "TRK", manaValue: 2)
        let artifact = try generate(
            set: "TRK",
            cards: [card],
            relationships: Data(#"{"schema_version":1,"sets":{"HOB":{"cards":[]}}}"#.utf8),
            source: sourceManifest(set: "TRK")
        )
        XCTAssertEqual(artifact.predictions.count, 1)
        XCTAssertTrue(artifact.predictions[0].archetypeFits.isEmpty)
        XCTAssertEqual(artifact.manifest.reviewedRelationshipCount, 0)
    }

    func testRejectsSourceSnapshotAfterDeclaredCutoff() throws {
        XCTAssertThrowsError(try generate(
            source: sourceManifest(set: "HOB", generatedAt: "2026-11-24T12:00:00Z"),
            cutoff: "2026-11-23T12:00:00Z"
        )) { error in
            XCTAssertEqual(error as? PredictiveArtifactError, .sourceSnapshotAfterCutoff)
        }
    }

    func testRejectsReviewedRelationshipForUnknownPrinting() throws {
        let catalog = relationshipCatalog("""
        [
          {
            "scryfall_id": "not-in-input",
            "set_code": "HOB",
            "relationships": [
              {"archetype_id":"humans","role":"payoff","review_status":"reviewed"}
            ]
          }
        ]
        """)
        XCTAssertThrowsError(try generate(relationships: catalog)) { error in
            XCTAssertEqual(error as? PredictiveArtifactError, .relationshipReferencesUnknownCard("not-in-input"))
        }
    }

    func testRejectsCardsFromAnotherSet() throws {
        let card = CardRecord(id: "wrong-set", name: "Wrong Set", setCode: "TRK")
        XCTAssertThrowsError(try generate(cards: [card])) { error in
            XCTAssertEqual(error as? PredictiveArtifactError, .mismatchedSet("wrong-set"))
        }
    }

    func testRejectsSourceManifestWhoseScryfallHashDoesNotMatchAdapterInput() throws {
        XCTAssertThrowsError(try generate(
            source: sourceManifest(set: "HOB", sourceSHA256: String(repeating: "b", count: 64))
        )) { error in
            guard let artifactError = error as? PredictiveArtifactError,
                  case .invalidSourceManifest = artifactError else {
                return XCTFail("Expected source manifest mismatch, got \(error)")
            }
        }
    }
}
