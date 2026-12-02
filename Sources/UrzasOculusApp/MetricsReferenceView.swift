import SwiftUI
import UrzasOculusCore

private enum MetricsArtifactLoader {
    static let supportedSets = ["TRK", "HOB", "ECL", "TDM"]

    static func load(_ setCode: String) -> CombinedMetricsArtifact? {
        guard let url = AppResources.bundle?.url(
            forResource: setCode, withExtension: "json", subdirectory: "Metrics"
        ), let data = try? Data(contentsOf: url) else { return nil }
        return try? JSONDecoder().decode(CombinedMetricsArtifact.self, from: data)
    }
}

struct MetricsReferenceView: View {
    @State private var selectedSet = "HOB"
    @State private var searchText = ""
    @State private var artifact = MetricsArtifactLoader.load("HOB")

    private var visibleCards: [CombinedCardMetrics] {
        let cards = artifact?.cards ?? []
        guard !searchText.isEmpty else { return cards }
        return cards.filter { $0.name.localizedCaseInsensitiveContains(searchText) }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                VStack(alignment: .leading, spacing: 4) {
                    Text("CARD METRICS").font(.caption.bold()).tracking(1.5).foregroundStyle(.secondary)
                    Text("Evidence Reference").font(.largeTitle.bold())
                }
                Spacer()
                Picker("Set", selection: $selectedSet) {
                    ForEach(MetricsArtifactLoader.supportedSets, id: \.self) { Text($0).tag($0) }
                }
                .frame(width: 130)
                .onChange(of: selectedSet) { _, value in artifact = MetricsArtifactLoader.load(value) }
            }

            if let artifact {
                provenance(artifact)
                TextField("Search cards", text: $searchText)
                    .textFieldStyle(.roundedBorder)
                List(visibleCards) { card in
                    cardRow(card)
                }
                .listStyle(.inset)
            } else {
                ContentUnavailableView(
                    "Metrics Not Published",
                    systemImage: "chart.bar.doc.horizontal",
                    description: Text("No canonical \(selectedSet) metrics artifact is bundled with this app build. Publish the set artifact and install an updated build to browse it offline.")
                )
            }
        }
        .padding(24)
    }

    private func provenance(_ artifact: CombinedMetricsArtifact) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Label("Predictive: \(artifact.readiness.predictive)", systemImage: "sparkles")
                Spacer()
                Label("Observed: \(artifact.readiness.observed)", systemImage: "chart.xyaxis.line")
            }
            .font(.subheadline.weight(.medium))
            if let predictive = artifact.predictive {
                Text("Rules model \(predictive.modelVersion) · cutoff \(predictive.cutoff)")
                    .font(.caption).foregroundStyle(.secondary)
            }
            if let observed = artifact.observed {
                Text("17Lands snapshot \(observed.snapshotID) · \(string(observed.scope, "eventType") ?? "event unavailable") · \(string(observed.scope, "userGroup") ?? "population unavailable")")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Text("Independent evidence sources. No aggregate grade. Missing values remain unavailable.")
                .font(.caption).foregroundStyle(.secondary)
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.quaternary.opacity(0.35), in: RoundedRectangle(cornerRadius: 10))
    }

    private func cardRow(_ card: CombinedCardMetrics) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text(card.name).font(.headline)
                Spacer()
                Text(card.printingID.prefix(8)).font(.caption.monospaced()).foregroundStyle(.tertiary)
            }
            if let score = card.predictive {
                VStack(alignment: .leading, spacing: 3) {
                    Text("PREDICTIVE · \(score.modelVersion)").font(.caption.bold()).foregroundStyle(.cyan)
                    dimension("Baseline power", score.baselinePower)
                    dimension("Role value", score.roleValue)
                    dimension("Synergy potential", score.synergyPotential)
                    dimension("Context sensitivity", score.contextSensitivity)
                }
            }
            if let observed = card.observed {
                VStack(alignment: .leading, spacing: 3) {
                    Text("17LANDS OBSERVED").font(.caption.bold()).foregroundStyle(.green)
                    HStack {
                        metric("Regularized GIH", percent(observed, "regularizedGIHWinRate"))
                        metric("Raw GIH", percent(observed, "rawGIHWinRate"))
                        metric("GIH copies", integer(observed, "gamesInHandCount"))
                    }
                    HStack {
                        metric("Draft picks", integer(observed, "pickCount"))
                        metric("Avg. taken", decimal(observed, "averageTakenAt"))
                    }
                }
            }
            if card.predictive == nil && card.observed == nil {
                Text("No metrics for this printing in the published sources.")
                    .font(.caption).foregroundStyle(.secondary)
            }
        }
        .padding(.vertical, 6)
    }

    private func dimension(_ title: String, _ score: PredictiveDimensionScore) -> some View {
        HStack {
            Text(title).font(.caption)
            Spacer()
            Text("\(score.value)/5 · \(score.confidence.rawValue)")
                .font(.caption.monospacedDigit()).foregroundStyle(.secondary)
        }
    }

    private func metric(_ title: String, _ value: String) -> some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(title).font(.caption2).foregroundStyle(.secondary)
            Text(value).font(.caption.monospacedDigit())
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func object(_ value: JSONValue?) -> [String: JSONValue]? {
        guard let value, case .object(let fields) = value else { return nil }
        return fields
    }
    private func string(_ value: JSONValue?, _ key: String) -> String? {
        guard let field = object(value)?[key], case .string(let result) = field else { return nil }
        return result
    }
    private func number(_ value: JSONValue?, _ key: String) -> Double? {
        guard let field = object(value)?[key], case .number(let result) = field else { return nil }
        return result
    }
    private func percent(_ value: JSONValue?, _ key: String) -> String {
        guard let value = number(value, key) else { return "Unavailable" }
        return String(format: "%.1f%%", value * 100)
    }
    private func integer(_ value: JSONValue?, _ key: String) -> String {
        guard let value = number(value, key) else { return "Unavailable" }
        return Int(value).formatted()
    }
    private func decimal(_ value: JSONValue?, _ key: String) -> String {
        guard let value = number(value, key) else { return "Unavailable" }
        return String(format: "%.2f", value)
    }
}
