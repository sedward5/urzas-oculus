import Foundation
import UrzasOculusCore

enum AdapterError: Error, CustomStringConvertible {
    case usage

    var description: String {
        switch self {
        case .usage:
            return "Usage: ScryfallCardAdapter --input set-cards.json --set TRK --output cards.json --manifest manifest.json"
        }
    }
}

func value(_ flag: String, in args: [String]) -> String? {
    guard let index = args.firstIndex(of: flag), args.indices.contains(index + 1) else { return nil }
    return args[index + 1]
}

do {
    let args = Array(CommandLine.arguments.dropFirst())
    guard let input = value("--input", in: args),
          let setCode = value("--set", in: args),
          let output = value("--output", in: args),
          let manifestOutput = value("--manifest", in: args) else {
        throw AdapterError.usage
    }

    let source = try Data(contentsOf: URL(fileURLWithPath: input))
    let normalized = try ScryfallCardAdapter.normalize(
        data: source, expectedSetCode: setCode,
        sourceUpdatedAt: value("--source-updated-at", in: args)
    )
    let cardsData = try ScryfallCardAdapter.encodeCards(normalized.cards)
    let manifestData = try ScryfallCardAdapter.encodeManifest(normalized.manifest)

    try FileManager.default.createDirectory(
        at: URL(fileURLWithPath: output).deletingLastPathComponent(),
        withIntermediateDirectories: true
    )
    try FileManager.default.createDirectory(
        at: URL(fileURLWithPath: manifestOutput).deletingLastPathComponent(),
        withIntermediateDirectories: true
    )
    try cardsData.write(to: URL(fileURLWithPath: output), options: .atomic)
    try manifestData.write(to: URL(fileURLWithPath: manifestOutput), options: .atomic)
    FileHandle.standardError.write(Data(
        "Normalized \(normalized.manifest.cardCount) \(normalized.manifest.setCode) cards; source SHA-256 \(normalized.manifest.sourceSHA256)\n".utf8
    ))
} catch {
    FileHandle.standardError.write(Data("ScryfallCardAdapter: \(error)\n".utf8))
    exit(EXIT_FAILURE)
}
