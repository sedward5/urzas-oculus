import Foundation
import UrzasOculusCore

private enum ToolError: Error, CustomStringConvertible {
    case usage
    case invalid(String)
    var description: String {
        switch self {
        case .usage:
            return "Usage: CombinedMetricsTool --set SET --generated-at ISO8601 --output FILE [--set-name NAME] [--predictive-manifest FILE --predictions FILE] [--observed FILE]"
        case .invalid(let message): return message
        }
    }
}

private func value(_ flag: String, _ args: [String]) -> String? {
    guard let index = args.firstIndex(of: flag), args.indices.contains(index + 1) else { return nil }
    return args[index + 1]
}

do {
    let args = Array(CommandLine.arguments.dropFirst())
    guard let set = value("--set", args),
          let generatedAt = value("--generated-at", args),
          let output = value("--output", args) else { throw ToolError.usage }
    let manifestPath = value("--predictive-manifest", args)
    let predictionsPath = value("--predictions", args)
    let observedPath = value("--observed", args)
    guard (manifestPath == nil) == (predictionsPath == nil) else {
        throw ToolError.invalid("Provide both --predictive-manifest and --predictions.")
    }
    func data(_ path: String?) throws -> Data? {
        guard let path else { return nil }
        return try Data(contentsOf: URL(fileURLWithPath: path))
    }
    let artifact = try CombinedMetricsValidator.build(
        setCode: set,
        setName: value("--set-name", args),
        predictiveManifestData: data(manifestPath),
        predictiveCardsData: data(predictionsPath),
        observedArtifactData: data(observedPath),
        generatedAt: generatedAt
    )
    let encoded = try CombinedMetricsValidator.encodeCanonical(artifact)
    let outputURL = URL(fileURLWithPath: output)
    try FileManager.default.createDirectory(at: outputURL.deletingLastPathComponent(), withIntermediateDirectories: true)
    try encoded.write(to: outputURL, options: .atomic)
    FileHandle.standardError.write(Data(
        "Validated schema v\(artifact.schemaVersion) for \(artifact.set.code): \(artifact.cards.count) printings; SHA-256 \(CombinedMetricsValidator.sha256(encoded))\n".utf8
    ))
} catch {
    FileHandle.standardError.write(Data("CombinedMetricsTool: \(error)\n".utf8))
    exit(EXIT_FAILURE)
}
