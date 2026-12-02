import Foundation
import XCTest
@testable import UrzasOculusCore

final class CombinedMetricsValidatorTests: XCTestCase {
    private func dimension(_ value: Int) -> PredictiveDimensionScore {
        PredictiveDimensionScore(value: value, confidence: .low, rationale: "fixture", featureIDs: [])
    }

    private func score(id: String = "printing-1", set: String = "HOB", value: Int = 3) -> PredictiveCardScore {
        PredictiveCardScore(
            id: id, oracleID: "oracle-1", cardName: "Fixture Card", setCode: set,
            modelVersion: PredictiveScoringEngine.modelVersion,
            baselinePower: dimension(value), roleValue: dimension(value),
            synergyPotential: dimension(value), archetypeFits: [],
            contextSensitivity: dimension(value), roles: [], limitations: []
        )
    }

    private func predictiveInputs(_ cards: [PredictiveCardScore]) throws -> (Data, Data) {
        let predictions = try JSONEncoder().encode(cards)
        let manifest: [String: Any] = [
            "schemaVersion": 1, "artifactType": "urzas-oculus-predictive-run",
            "runID": "predictive-run-abc", "setCode": "HOB",
            "modelVersion": PredictiveScoringEngine.modelVersion,
            "cutoff": "2026-11-24T12:00:00Z", "generatedAt": "2026-11-24T12:01:00Z",
            "predictionCount": cards.count
        ]
        return (try JSONSerialization.data(withJSONObject: manifest), predictions)
    }

    private func observed(_ metrics: [[String: Any]], set: String = "HOB") throws -> Data {
        try JSONSerialization.data(withJSONObject: [
            "schemaVersion": 1, "artifactType": "observed-17lands",
            "source": "17lands-public-datasets", "generatedAt": "2026-11-24T12:02:00Z",
            "snapshotID": "snapshot-123",
            "scope": ["setCode": set, "format": "Limited", "eventType": "PremierDraft", "userGroup": "all"],
            "metrics": metrics
        ])
    }

    private func metric(id: String = "printing-1", rate: Double? = 0.57) -> [String: Any] {
        var result: [String: Any] = ["scryfallID": id, "cardName": "Fixture Card", "gamesInHandCount": 100]
        result["rawGIHWinRate"] = rate ?? NSNull()
        return result
    }

    func testPredictiveOnlyArtifactAndDeterministicCanonicalEncoding() throws {
        let inputs = try predictiveInputs([score()])
        let artifact = try CombinedMetricsValidator.build(
            setCode: "hob", predictiveManifestData: inputs.0, predictiveCardsData: inputs.1,
            generatedAt: "2026-11-24T12:03:00Z"
        )
        XCTAssertEqual(artifact.readiness.predictive, "available")
        XCTAssertEqual(artifact.readiness.observed, "unavailable")
        XCTAssertEqual(artifact.cards.count, 1)
        XCTAssertNotNil(artifact.cards[0].predictive)
        XCTAssertNil(artifact.cards[0].observed)
        XCTAssertEqual(try CombinedMetricsValidator.encodeCanonical(artifact), try CombinedMetricsValidator.encodeCanonical(artifact))
    }

    func testObservedOnlyPreservesMissingValues() throws {
        let data = try observed([metric(rate: nil)])
        let artifact = try CombinedMetricsValidator.build(
            setCode: "HOB", observedArtifactData: data, generatedAt: "2026-11-24T12:03:00Z"
        )
        XCTAssertEqual(artifact.readiness.predictive, "unavailable")
        XCTAssertEqual(artifact.readiness.observed, "available")
        XCTAssertNil(artifact.cards[0].predictive)
        XCTAssertNotNil(artifact.cards[0].observed)
    }

    func testCombinedArtifactJoinsByPrintingIDAndKeepsProvenanceSeparate() throws {
        let inputs = try predictiveInputs([score()])
        let data = try observed([metric()])
        let artifact = try CombinedMetricsValidator.build(
            setCode: "HOB", predictiveManifestData: inputs.0, predictiveCardsData: inputs.1,
            observedArtifactData: data, generatedAt: "2026-11-24T12:03:00Z"
        )
        XCTAssertEqual(artifact.cards.count, 1)
        XCTAssertEqual(artifact.cards[0].printingID, "printing-1")
        XCTAssertEqual(artifact.predictive?.runID, "predictive-run-abc")
        XCTAssertEqual(artifact.observed?.snapshotID, "snapshot-123")
        XCTAssertEqual(artifact.predictive?.runID, "predictive-run-abc")
    }

    func testObservedOnlyCardsAndPredictiveOnlyCardsRemainDistinct() throws {
        let inputs = try predictiveInputs([score()])
        let data = try observed([metric(id: "other-printing")])
        let artifact = try CombinedMetricsValidator.build(
            setCode: "HOB", predictiveManifestData: inputs.0, predictiveCardsData: inputs.1,
            observedArtifactData: data, generatedAt: "2026-11-24T12:03:00Z"
        )
        XCTAssertEqual(artifact.cards.map(\.printingID), ["other-printing", "printing-1"])
        XCTAssertEqual(artifact.cards.filter { $0.predictive != nil }.count, 1)
        XCTAssertEqual(artifact.cards.filter { $0.observed != nil }.count, 1)
    }

    func testRejectsDuplicatePredictivePrintingIDs() throws {
        let inputs = try predictiveInputs([score(), score()])
        XCTAssertThrowsError(try CombinedMetricsValidator.build(
            setCode: "HOB", predictiveManifestData: inputs.0, predictiveCardsData: inputs.1,
            generatedAt: "2026-11-24T12:03:00Z"
        ))
    }

    func testRejectsSetMismatchInPredictiveAndObservedInputs() throws {
        let inputs = try predictiveInputs([score(set: "TRK")])
        XCTAssertThrowsError(try CombinedMetricsValidator.build(
            setCode: "HOB", predictiveManifestData: inputs.0, predictiveCardsData: inputs.1,
            generatedAt: "2026-11-24T12:03:00Z"
        ))
        let data = try observed([metric()], set: "TRK")
        XCTAssertThrowsError(try CombinedMetricsValidator.build(
            setCode: "HOB", observedArtifactData: data, generatedAt: "2026-11-24T12:03:00Z"
        ))
    }

    func testRejectsInvalidPredictiveScale() throws {
        let inputs = try predictiveInputs([score(value: 6)])
        XCTAssertThrowsError(try CombinedMetricsValidator.build(
            setCode: "HOB", predictiveManifestData: inputs.0, predictiveCardsData: inputs.1,
            generatedAt: "2026-11-24T12:03:00Z"
        ))
    }

    func testRejectsInvalidObservedRateAndNegativeCount() throws {
        let invalidRate = try observed([["scryfallID": "p1", "cardName": "Bad", "rawGIHWinRate": 1.2]])
        XCTAssertThrowsError(try CombinedMetricsValidator.build(
            setCode: "HOB", observedArtifactData: invalidRate, generatedAt: "2026-11-24T12:03:00Z"
        ))
        let invalidCount = try observed([["scryfallID": "p1", "cardName": "Bad", "gamesInHandCount": -1]])
        XCTAssertThrowsError(try CombinedMetricsValidator.build(
            setCode: "HOB", observedArtifactData: invalidCount, generatedAt: "2026-11-24T12:03:00Z"
        ))
    }

    func testRejectsDuplicateObservedPrintingIDs() throws {
        let data = try observed([metric(), metric()])
        XCTAssertThrowsError(try CombinedMetricsValidator.build(
            setCode: "HOB", observedArtifactData: data, generatedAt: "2026-11-24T12:03:00Z"
        ))
    }

    func testRejectsUnsupportedSchemaVersion() throws {
        let artifact = CombinedMetricsArtifact(
            schemaVersion: 99, artifactType: CombinedMetricsValidator.artifactType,
            set: CombinedSetMetadata(code: "HOB", name: nil, cardCount: 0),
            generatedAt: "2026-11-24T12:03:00Z", predictive: nil, observed: nil, cards: [],
            readiness: CombinedReadiness(predictive: "unavailable", observed: "unavailable", notes: []),
            limitations: []
        )
        XCTAssertThrowsError(try CombinedMetricsValidator.validate(artifact)) { error in
            XCTAssertEqual(error as? CombinedMetricsError, .unsupportedSchema(99))
        }
    }

    func testRequiresPredictiveManifestAndPayloadTogether() throws {
        let inputs = try predictiveInputs([score()])
        XCTAssertThrowsError(try CombinedMetricsValidator.build(
            setCode: "HOB", predictiveManifestData: inputs.0,
            generatedAt: "2026-11-24T12:03:00Z"
        ))
    }
}
