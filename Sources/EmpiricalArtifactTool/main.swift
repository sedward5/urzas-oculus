import Foundation
import UrzasOculusCore

private enum ExportError: Error, CustomStringConvertible {
    case usage
    case invalid(String)
    var description: String {
        switch self {
        case .usage:
            return "Usage: EmpiricalArtifactTool --database DB --set SET --event EVENT --snapshot ID --archive-sha256 SHA256 --archive-name FILE --prior-weight N --output FILE [--user-group all] [--color-filter WU] [--source-updated-at ISO8601] [--imported-at ISO8601] [--date-start YYYY-MM-DD] [--date-end YYYY-MM-DD]"
        case .invalid(let message): return message
        }
    }
}

private func value(_ flag: String, _ args: [String]) -> String? {
    guard let index = args.firstIndex(of: flag), args.indices.contains(index + 1) else { return nil }
    return args[index + 1]
}
private func parseDate(_ text: String?) throws -> Date? {
    guard let text else { return nil }
    let formatter = ISO8601DateFormatter()
    guard let date = formatter.date(from: text) else { throw ExportError.invalid("Invalid ISO-8601 date: \(text)") }
    return date
}

private struct Scope: Codable {
    let setCode: String
    let format: String
    let eventType: String
    let userGroup: String
    let colorFilter: String?
    let dateStart: String?
    let dateEnd: String?
}
private struct ArchiveProvenance: Codable {
    let fileName: String
    let sha256: String
    let sourceUpdatedAt: Date?
    let importedAt: Date
}
private struct Baseline: Codable {
    let gameCount: Int
    let gameWins: Int
    let winRate: Double?
}
private struct Metric: Codable {
    let scryfallID: String?
    let cardName: String
    let color: String?
    let rarity: String?
    let rawGIHWinRate: Double?
    let regularizedGIHWinRate: Double?
    let gamesInHandCount: Int?
    let gamesPlayedCount: Int?
    let gamesPlayedWinRate: Double?
    let openingHandCount: Int?
    let openingHandWinRate: Double?
    let drawnCount: Int?
    let drawnWinRate: Double?
    let gamesNotSeenCount: Int?
    let gamesNotSeenWinRate: Double?
    let improvementInHand: Double?
    let playRate: Double?
    let seenCount: Int?
    let averageLastSeen: Double?
    let pickCount: Int?
    let averageTakenAt: Double?
}
private struct Artifact: Codable {
    let schemaVersion: Int
    let artifactType: String
    let source: String
    let generatedAt: Date
    let snapshotID: String
    let scope: Scope
    let archive: ArchiveProvenance
    let baseline: Baseline
    let regularization: [String: Double]
    let metrics: [Metric]
    let limitations: [String]
}

do {
    let args = Array(CommandLine.arguments.dropFirst())
    guard let db = value("--database", args), let set = value("--set", args),
          let event = value("--event", args), let snapshot = value("--snapshot", args),
          let archiveHash = value("--archive-sha256", args),
          let archiveName = value("--archive-name", args),
          let priorText = value("--prior-weight", args), let prior = Double(priorText), prior.isFinite, prior >= 0,
          let output = value("--output", args) else { throw ExportError.usage }
    guard archiveHash.range(of: "^[0-9a-fA-F]{64}$", options: .regularExpression) != nil else {
        throw ExportError.invalid("--archive-sha256 must be a 64-character hexadecimal SHA-256.")
    }
    let userGroup = value("--user-group", args) ?? "all"
    let colorFilter = value("--color-filter", args)
    let dateStart = value("--date-start", args)
    let dateEnd = value("--date-end", args)
    let format = value("--format", args) ?? "Limited"
    guard (dateStart == nil) == (dateEnd == nil) else { throw ExportError.invalid("Provide both --date-start and --date-end, or neither.") }
    let sourceUpdatedAt = try parseDate(value("--source-updated-at", args))
    let importedAt = try parseDate(value("--imported-at", args)) ?? .now
    let setCode = set.uppercased()
    let datasetKey = "\(setCode):\(event):\(userGroup):\(colorFilter ?? "all")"
    let storeURL = URL(fileURLWithPath: db)
    guard FileManager.default.fileExists(atPath: storeURL.path) else { throw ExportError.invalid("Database does not exist: \(db)") }
    let store = try LocalDataStore(url: storeURL)
    defer { try? store.close() }
    guard let baselineRecord = try store.baseline(datasetKey: datasetKey, snapshotID: snapshot),
          baselineRecord.gameCount > 0, let baselineRate = baselineRecord.winRate else {
        throw ExportError.invalid("No valid game baseline found for \(datasetKey), snapshot \(snapshot).")
    }
    let components = try store.components(datasetKey: datasetKey).filter { $0.snapshotID == snapshot }
    let componentKinds = Set(components.map { $0.kind.rawValue })
    guard componentKinds.contains("game"), componentKinds.contains("draft") else {
        throw ExportError.invalid("The requested snapshot must contain both game and draft components; found: \(componentKinds.sorted().joined(separator: ", ")).")
    }
    let records = try store.performances(snapshotID: snapshot).filter {
        $0.setCode == setCode && $0.eventType == event && $0.userGroup == userGroup && $0.colorFilter == colorFilter
    }
    guard !records.isEmpty else { throw ExportError.invalid("No empirical card metrics found for the requested snapshot and scope.") }
    guard records.allSatisfy({ $0.snapshotID == snapshot }) else { throw ExportError.invalid("Mixed snapshot records are not exportable.") }
    let metrics = records.map { record -> Metric in
        let raw = record.winRate
        let count = record.gamesInHandCount
        let adjusted = if let raw, let count {
            ScoringEngine.regularizedGIHRate(
                observedRate: raw, sampleCount: count,
                baselineRate: baselineRate, priorWeight: prior
            )
        } else { nil }
        return Metric(
            scryfallID: record.cardScryfallID, cardName: record.cardName,
            color: record.color, rarity: record.rarity,
            rawGIHWinRate: raw, regularizedGIHWinRate: adjusted,
            gamesInHandCount: count, gamesPlayedCount: record.gamesPlayedCount,
            gamesPlayedWinRate: record.gamesPlayedWinRate,
            openingHandCount: record.openingHandCount, openingHandWinRate: record.openingHandWinRate,
            drawnCount: record.drawnCount, drawnWinRate: record.drawnWinRate,
            gamesNotSeenCount: record.gamesNotSeenCount, gamesNotSeenWinRate: record.gamesNotSeenWinRate,
            improvementInHand: record.drawnImprovementWinRate, playRate: record.playRate,
            seenCount: record.seenCount, averageLastSeen: record.averageLastSeen,
            pickCount: record.pickCount, averageTakenAt: record.averageTakenAt
        )
    }
    let artifact = Artifact(
        schemaVersion: 1, artifactType: "observed-17lands", source: "17lands-public-datasets",
        generatedAt: .now, snapshotID: snapshot,
        scope: Scope(setCode: setCode, format: format, eventType: event, userGroup: userGroup,
                     colorFilter: colorFilter, dateStart: dateStart, dateEnd: dateEnd),
        archive: ArchiveProvenance(fileName: archiveName, sha256: archiveHash.lowercased(),
                                   sourceUpdatedAt: sourceUpdatedAt, importedAt: importedAt),
        baseline: Baseline(gameCount: baselineRecord.gameCount, gameWins: baselineRecord.gameWins,
                           winRate: baselineRate),
        regularization: ["priorWeight": prior], metrics: metrics,
        limitations: [
            "GIH and related card rates are copy-weighted observations, not independent game samples.",
            "Oculus has not established exact 17Lands whole-game eligibility parity; use these metrics with that caveat.",
            "The regularized GIH value uses the stored same-scope game baseline and declared prior weight.",
            "Missing observations remain null; no empirical metrics are synthesized for unsupported sets or scopes."
        ]
    )
    let encoder = JSONEncoder()
    encoder.outputFormatting = [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]
    encoder.dateEncodingStrategy = .iso8601
    try encoder.encode(artifact).write(to: URL(fileURLWithPath: output), options: .atomic)
} catch {
    FileHandle.standardError.write(Data("EmpiricalArtifactTool: \(error)\n".utf8))
    exit(EXIT_FAILURE)
}
