import Foundation
import UrzasOculusCore

enum PredictiveArtifactToolError: Error, CustomStringConvertible {
    case usage
    case invalidInput(String)

    var description: String {
        switch self {
        case .usage:
            return "Usage: PredictiveArtifactTool --cards normalized-cards.json --adapter-manifest adapter-manifest.json --source-manifest set-manifest.json --relationships reviewed_cards.json --set TRK --cutoff ISO8601 --output predictions.json --manifest run-manifest.json"
        case .invalidInput(let message):
            return message
        }
    }
}

func value(_ flag: String, in arguments: [String]) -> String? {
    guard let index = arguments.firstIndex(of: flag), arguments.indices.contains(index + 1) else { return nil }
    return arguments[index + 1]
}

do {
    let arguments = Array(CommandLine.arguments.dropFirst())
    guard let cardsPath = value("--cards", in: arguments),
          let adapterManifestPath = value("--adapter-manifest", in: arguments),
          let sourceManifestPath = value("--source-manifest", in: arguments),
          let relationshipsPath = value("--relationships", in: arguments),
          let setCode = value("--set", in: arguments),
          let cutoff = value("--cutoff", in: arguments),
          let outputPath = value("--output", in: arguments),
          let manifestPath = value("--manifest", in: arguments) else {
        throw PredictiveArtifactToolError.usage
    }

    let decoder = JSONDecoder()
    let cards = try decoder.decode([CardRecord].self, from: Data(contentsOf: URL(fileURLWithPath: cardsPath)))
    let adapterManifest = try decoder.decode(
        ScryfallNormalizedInputManifest.self,
        from: Data(contentsOf: URL(fileURLWithPath: adapterManifestPath))
    )
    let roleDetectionPath = value("--role-detections", in: arguments) ?? "website/data/global-synergy-detections.json"
    let artifact = try PredictiveArtifactGenerator.generate(
        cards: cards,
        adapterManifest: adapterManifest,
        sourceManifestData: Data(contentsOf: URL(fileURLWithPath: sourceManifestPath)),
        relationshipCatalogData: Data(contentsOf: URL(fileURLWithPath: relationshipsPath)),
        roleDetectionRegistryData: Data(contentsOf: URL(fileURLWithPath: roleDetectionPath)),
        setCode: setCode,
        cutoff: cutoff
    )
    let predictionsData = try PredictiveArtifactGenerator.encodePredictions(artifact.predictions)
    let manifestData = try PredictiveArtifactGenerator.encodeManifest(artifact.manifest)

    for path in [outputPath, manifestPath] {
        try FileManager.default.createDirectory(
            at: URL(fileURLWithPath: path).deletingLastPathComponent(),
            withIntermediateDirectories: true
        )
    }
    try predictionsData.write(to: URL(fileURLWithPath: outputPath), options: .atomic)
    try manifestData.write(to: URL(fileURLWithPath: manifestPath), options: .atomic)
    FileHandle.standardError.write(Data(
        "Generated \(artifact.manifest.predictionCount) \(artifact.manifest.setCode) predictions; run \(artifact.manifest.runID); payload SHA-256 \(artifact.manifest.predictionPayloadSHA256)\n".utf8
    ))
} catch {
    FileHandle.standardError.write(Data("PredictiveArtifactTool: \(error)\n".utf8))
    exit(EXIT_FAILURE)
}
