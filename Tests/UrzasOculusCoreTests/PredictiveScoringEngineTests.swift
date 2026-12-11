import XCTest
@testable import UrzasOculusCore

final class PredictiveScoringEngineTests: XCTestCase {
    func testPredictiveScoreIsDeterministicAndIndependentOfRarity() {
        let common = CardRecord(
            id: "card-1", name: "Cheap Removal", setCode: "TRK",
            rarity: "common", manaValue: 2, typeLine: "Instant",
            oracleText: "Destroy target creature."
        )
        let mythic = CardRecord(
            id: "card-1", name: "Cheap Removal", setCode: "TRK",
            rarity: "mythic", manaValue: 2, typeLine: "Instant",
            oracleText: "Destroy target creature."
        )
        XCTAssertEqual(PredictiveScoringEngine.evaluate(card: common, roleDetections: []), PredictiveScoringEngine.evaluate(card: mythic, roleDetections: []))
        XCTAssertEqual(PredictiveScoringEngine.evaluate(card: common, roleDetections: []), PredictiveScoringEngine.evaluate(card: common, roleDetections: []))
    }

    func testReviewedArchetypeRelationshipsAreExplicitAndScoped() {
        let card = CardRecord(id: "card-2", name: "Engine", setCode: "HOB", oracleText: "Create a token.")
        let reviewed = PredictiveArchetypeRelationship(archetypeID: "goblins", role: "payoff", evidence: "Official guide relationship.")
        let unreviewed = PredictiveArchetypeRelationship(archetypeID: "elves", role: "payoff", reviewStatus: "candidate")
        let score = PredictiveScoringEngine.evaluate(card: card, relationships: [reviewed, unreviewed], roleDetections: [])
        XCTAssertEqual(score.archetypeFits.map(\.archetypeID), ["goblins"])
        XCTAssertEqual(score.archetypeFits.first?.value, 4)
        XCTAssertEqual(score.synergyPotential.value, 2)
    }

    func testNormalCreatureStatsContributeToBaselinePower() {
        let card = CardRecord(
            id: "card-4", name: "Above-Curve Bear", setCode: "TRK",
            manaValue: 2, power: "3", toughness: "3", typeLine: "Creature — Bear"
        )
        XCTAssertEqual(PredictiveScoringEngine.evaluate(card: card, roleDetections: []).baselinePower.value, 4)
    }

    func testDoubleFacedCreatureUsesFrontFaceBodyForCostBenchmark() {
        let card = CardRecord(
            id: "card-5", name: "Front/Back Bear", setCode: "TRK",
            manaValue: 2, typeLine: "Creature",
            cardFaces: [
                CardFaceRecord(name: "Front", typeLine: "Creature", power: "2", toughness: "2"),
                CardFaceRecord(name: "Back", typeLine: "Creature", power: "8", toughness: "8")
            ]
        )
        XCTAssertEqual(PredictiveScoringEngine.evaluate(card: card, roleDetections: []).baselinePower.value, 3)
    }

    func testMultipleDetectionsEstablishOneDistinctRoleAndExposeEvidence() throws {
        let card = CardRecord(id: "role-1", name: "Removal Suite", setCode: "TRK",
                              oracleText: "Destroy target creature. Exile target artifact.")
        let registry = Data(#"""
        {"schema_version":2,"detections":{
          "remove-creature":{"detection_type":"role.removal","description":"Creature removal","selector":{"field":"oracle_text","op":"contains","value":"destroy target creature"}},
          "remove-artifact":{"detection_type":"role.removal","description":"Artifact removal","selector":{"field":"oracle_text","op":"contains","value":"exile target artifact"}},
          "draw-cards":{"detection_type":"role.card_advantage","description":"Card draw","selector":{"field":"oracle_text","op":"contains","value":"draw two cards"}}
        }}
        """#.utf8)
        let matches = try RoleDetectionEngine.evaluate(card: card, registryData: registry)
        let score = PredictiveScoringEngine.evaluate(card: card, roleDetections: matches)
        XCTAssertEqual(matches.count, 2)
        XCTAssertEqual(Set(matches.map(\.role)), [.removal])
        XCTAssertEqual(score.roleValue.value, 3)
        XCTAssertEqual(score.roleValue.featureIDs, ["detection.remove-artifact", "detection.remove-creature"])
        XCTAssertEqual(score.roleDetections.count, 2)
    }

    func testDistinctRoleCategoriesIncreaseRoleValueIndependently() throws {
        let card = CardRecord(id: "role-2", name: "Removal and Draw", setCode: "TRK",
                              oracleText: "Destroy target creature. Draw two cards.")
        let registry = Data(#"""
        {"schema_version":2,"detections":{
          "remove":{"detection_type":"role.removal","selector":{"field":"oracle_text","op":"contains","value":"destroy target creature"}},
          "draw":{"detection_type":"role.card_advantage","selector":{"field":"oracle_text","op":"contains","value":"draw two cards"}}
        }}
        """#.utf8)
        let matches = try RoleDetectionEngine.evaluate(card: card, registryData: registry)
        let score = PredictiveScoringEngine.evaluate(card: card, roleDetections: matches)
        XCTAssertEqual(score.roleValue.value, 4)
        XCTAssertEqual(Set(score.roles), [.removal, .cardAdvantage])
    }

    func testStructuralRoleHeuristicsDoNotContributeToPredictiveRoleValue() {
        let card = CardRecord(id: "heuristic-1", name: "Mana Rock", setCode: "TRK",
                              oracleText: "{T}: Add {G}.")
        let score = PredictiveScoringEngine.evaluate(card: card, roleDetections: [])
        XCTAssertEqual(score.roleValue.value, 2)
        XCTAssertFalse(score.roles.contains(.ramp))
        XCTAssertTrue(score.roleDetections.isEmpty)
    }

    func testDownsideDetectionsAreNotFunctionalScoringRoles() throws {
        let card = CardRecord(
            id: "downside-1", name: "Targ Wrangler", setCode: "TRK",
            manaValue: 3, typeLine: "Creature — Human Warrior",
            oracleText: "As an additional cost to cast this spell, sacrifice a creature."
        )
        let registry = Data(#"""
        {"schema_version":2,"detections":{
          "downside-sacrifice":{"detection_type":"downside","description":"Additional sacrifice cost","selector":{"field":"oracle_text","op":"contains","value":"as an additional cost to cast this spell, sacrifice"}}
        }}
        """#.utf8)
        let matches = try RoleDetectionEngine.evaluate(card: card, registryData: registry)
        let score = PredictiveScoringEngine.evaluate(card: card, roleDetections: matches)
        XCTAssertTrue(matches.isEmpty)
        XCTAssertEqual(score.roleValue.value, 2)
        XCTAssertTrue(score.roleDetections.isEmpty)
    }

    func testLegacyPredictiveScoreDecodesWithoutRoleDetectionEvidence() throws {
        let card = CardRecord(id: "legacy-1", name: "Old Artifact", setCode: "TRK")
        let encoded = try JSONEncoder().encode(PredictiveScoringEngine.evaluate(card: card, roleDetections: []))
        var object = try XCTUnwrap(JSONSerialization.jsonObject(with: encoded) as? [String: Any])
        object.removeValue(forKey: "roleDetections")
        object.removeValue(forKey: "detectionMatches")
        let legacyData = try JSONSerialization.data(withJSONObject: object)
        let decoded = try JSONDecoder().decode(PredictiveCardScore.self, from: legacyData)
        XCTAssertTrue(decoded.roleDetections.isEmpty)
    }

    func testNoAggregateGradeOr17LandsInputExists() {
        let card = CardRecord(id: "card-3", name: "Plain Bear", setCode: "TRK", manaValue: 2, typeLine: "Creature — Bear")
        let score = PredictiveScoringEngine.evaluate(card: card, roleDetections: [])
        XCTAssertEqual(score.modelVersion, "predictive-rules-0.2.0")
        XCTAssertEqual(score.baselinePower.value, 3)
        XCTAssertTrue(score.archetypeFits.isEmpty)
        XCTAssertEqual(score.limitations.count, 4)
    }
    func testSynergyDetectionsReplaceGenericMechanicWordCounting() {
        let card = CardRecord(
            id: "synergy-1", name: "Artifact Counter Engine", setCode: "TRK",
            oracleText: "Whenever you sacrifice an artifact, put a counter on this creature."
        )
        let matches = [
            CardDetectionMatch(detectionID: "det-artifact-sacrifice", detectionType: "synergy", description: "Artifact sacrifice"),
            CardDetectionMatch(detectionID: "det-counter-payoff", detectionType: "synergy", description: "Counter payoff")
        ]
        let score = PredictiveScoringEngine.evaluate(card: card, roleDetections: [], detectionMatches: matches)
        XCTAssertEqual(score.synergyPotential.value, 4)
        XCTAssertTrue(score.synergyPotential.featureIDs.contains("detection.synergy.det-artifact-sacrifice"))
        XCTAssertTrue(score.synergyPotential.featureIDs.contains("detection.synergy.det-counter-payoff"))
    }

    func testDownsideDetectionModeratesRoleValueAndRaisesContextSensitivity() {
        let card = CardRecord(id: "downside-2", name: "Costly Answer", setCode: "TRK",
                              manaValue: 2, oracleText: "Destroy target creature. As an additional cost to cast this spell, discard a card.")
        let roles = [RoleDetectionMatch(detectionID: "remove", detectionType: "role.removal", role: .removal, description: "Removal")]
        let downside = [CardDetectionMatch(detectionID: "discard-cost", detectionType: "downside", description: "Additional discard cost")]
        let score = PredictiveScoringEngine.evaluate(card: card, roleDetections: roles, detectionMatches: downside)
        XCTAssertEqual(score.roleValue.value, 2)
        XCTAssertEqual(score.contextSensitivity.value, 3)
        XCTAssertTrue(score.roleValue.featureIDs.contains("detection.downside.discard-cost"))
    }

    func testCreatureBodyUsesNeutralBandInsteadOfBinaryBelowCurvePenalty() {
        let card = CardRecord(id: "body-neutral", name: "Four-Four", setCode: "TRK",
                              manaValue: 5, power: "4", toughness: "4", typeLine: "Creature — Giant")
        let score = PredictiveScoringEngine.evaluate(card: card, roleDetections: [])
        XCTAssertEqual(score.baselinePower.value, 3)
        XCTAssertTrue(score.baselinePower.featureIDs.contains("creature.body-neutral-band"))
    }

    func testEvaluateAllReturnsRoleSynergyAndDownsideEvidence() throws {
        let card = CardRecord(
            id: "all-detections", name: "Detection Fixture", setCode: "TRK",
            oracleText: "Destroy target creature. Create a token. As an additional cost to cast this spell, discard a card."
        )
        let registry = Data(#"""
        {"schema_version":2,"detections":{
          "role-removal":{"detection_type":"role.removal","selector":{"field":"oracle_text","op":"contains","value":"destroy target creature"}},
          "synergy-token":{"detection_type":"synergy","origin_examples":["TRK/tokens/token-enabler"],"selector":{"field":"oracle_text","op":"contains","value":"create a token"}},
          "downside-discard":{"detection_type":"downside","selector":{"field":"oracle_text","op":"contains","value":"as an additional cost to cast this spell, discard"}}
        }}
        """#.utf8)
        let all = try RoleDetectionEngine.evaluateAll(card: card, registryData: registry)
        XCTAssertEqual(Set(all.map(\.detectionType)), ["role.removal", "synergy", "downside"])
        let roles = try RoleDetectionEngine.evaluate(card: card, registryData: registry)
        let score = PredictiveScoringEngine.evaluate(card: card, roleDetections: roles, detectionMatches: all)
        XCTAssertEqual(score.detectionMatches, all)
        XCTAssertEqual(score.synergyPotential.value, 3)
        XCTAssertEqual(score.roleValue.value, 2)
    }

    func testAddedGlobalRoleDetectionsRecognizeDebuffsAndBasicLandcycling() throws {
        let debuff = CardRecord(
            id: "debuff", name: "Gloom Ripper", setCode: "ECL",
            oracleText: "Target creature gets -2/-2 until end of turn."
        )
        let landcycler = CardRecord(
            id: "landcycler", name: "Basic Landcycler", setCode: "TDM",
            oracleText: "Basic landcycling {2}"
        )
        let registry = Data(#"""
        {"schema_version":2,"detections":{
          "role-removal-conditional-debuff":{"detection_type":"role.removal","selector":{"field":"oracle_text","op":"matches","value":"\\b(?:up to one )?target creature gets -[0-9x]+/-[0-9x]+(?: until end of turn)?\\b"}},
          "role-fixing-basic-landcycling":{"detection_type":"role.fixing","selector":{"field":"oracle_text","op":"matches","value":"\\bbasic landcycling\\b"}}
        }}
        """#.utf8)
        let debuffRoles = try RoleDetectionEngine.evaluate(card: debuff, registryData: registry)
        let landcyclingRoles = try RoleDetectionEngine.evaluate(card: landcycler, registryData: registry)
        XCTAssertEqual(debuffRoles.map(\.role), [.removal])
        XCTAssertEqual(landcyclingRoles.map(\.role), [.fixing])
    }

    func testSynergyDetectionsAreScopedToTheirOriginatingSet() throws {
        let card = CardRecord(id: "set-scope", name: "Token Maker", setCode: "SOS",
                              oracleText: "Create a token.")
        let registry = Data(#"""
        {"schema_version":2,"detections":{
          "foreign-token":{"detection_type":"synergy","origin_examples":["TLA/airbending/token-enabler"],"selector":{"field":"oracle_text","op":"contains","value":"create a token"}},
          "local-token":{"detection_type":"synergy","origin_examples":["SOS/otters/token-enabler"],"selector":{"field":"oracle_text","op":"contains","value":"create a token"}}
        }}
        """#.utf8)
        let matches = try RoleDetectionEngine.evaluateAll(card: card, registryData: registry)
        XCTAssertEqual(matches.map(\.detectionID), ["local-token"])
    }

}
