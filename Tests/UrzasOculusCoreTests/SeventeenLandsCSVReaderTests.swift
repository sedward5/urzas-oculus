import Foundation
import XCTest
@testable import UrzasOculusCore

final class SeventeenLandsCSVReaderTests: XCTestCase {
    func testStreamsGzipCSVWithDynamicColumnsAndQuotedFields() throws {
        let compressed = Data(base64Encoded:
            "H4sIAAAAAAAC/8tLzE3VyS9IzcvMS4/PSMxL0UkpSizP41JyTixK0VHwA0or6RjpGHIphZTnKygpBZbml6QWKylxBacm5+elKORk5gEVGOgYcwEAhdNtZkoAAAA="
        )!
        let file = FileManager.default.temporaryDirectory
            .appendingPathComponent(UUID().uuidString).appendingPathExtension("csv.gz")
        try compressed.write(to: file)
        defer { try? FileManager.default.removeItem(at: file) }

        var capturedHeader: SeventeenLandsCSVHeader?
        var rows: [[String]] = []
        var progress: [Int] = []
        let count = try SeventeenLandsCSVReader.readTable(
            from: file,
            chunkSize: 7,
            onHeader: { capturedHeader = $0 },
            onRow: { rows.append($0) },
            progressInterval: 1,
            onProgress: { progress.append($0) }
        )

        XCTAssertEqual(count, 2)
        XCTAssertEqual(progress, [1, 2])
        XCTAssertEqual(capturedHeader?.columns, ["name", "opening_hand", "drawn"])
        XCTAssertEqual(capturedHeader?.value(for: "drawn", in: rows[0]), "1")
        XCTAssertEqual(rows[0], ["Card, Name", "2", "1"])
        XCTAssertEqual(rows[1], ["Two \"Quotes\"\nSecond line", "0", "3"])
    }

    func testReadsCSVAcrossConcatenatedGzipMembers() throws {
        // The member boundary deliberately splits a CSV field across streams.
        let first = Data(base64Encoded:
            "H4sIAAAAAAAC/8tLzE3VKUvMKU3lck4sStEBACs4yM0QAAAA"
        )!
        let second = Data(base64Encoded:
            "H4sIAAAAAAAC/zPkAgBT/FFnAgAAAA=="
        )!
        let file = FileManager.default.temporaryDirectory
            .appendingPathComponent(UUID().uuidString).appendingPathExtension("csv.gz")
        try (first + second).write(to: file)
        defer { try? FileManager.default.removeItem(at: file) }

        var rows: [[String]] = []
        let count = try SeventeenLandsCSVReader.readTable(
            from: file,
            chunkSize: 7,
            onHeader: { _ in },
            onRow: { rows.append($0) }
        )

        XCTAssertEqual(count, 1)
        XCTAssertEqual(rows, [["Card", "1"]])
    }

    func testRejectsTruncatedTrailingGzipMember() throws {
        let complete = Data(base64Encoded:
            "H4sIAAAAAAAC/8tLzE3VKUvMKU3lck4sStEBACs4yM0QAAAA"
        )!
        let truncated = Data(base64Encoded:
            "H4sIAAAAAAAC/zPkAgBT/FFnAgAAAA=="
        )!.dropLast(5)
        let file = FileManager.default.temporaryDirectory
            .appendingPathComponent(UUID().uuidString).appendingPathExtension("csv.gz")
        try (complete + truncated).write(to: file)
        defer { try? FileManager.default.removeItem(at: file) }

        XCTAssertThrowsError(try SeventeenLandsCSVReader.readTable(
            from: file,
            chunkSize: 7,
            onHeader: { _ in },
            onRow: { _ in }
        ))
    }

    func testRejectsRowsWithDifferentColumnCounts() throws {
        let compressed = Data(base64Encoded:
            "H4sIAAAAAAAC/0vUSeIy1DHiMuYCANihyAcKAAAA"
        )!
        let file = FileManager.default.temporaryDirectory
            .appendingPathComponent(UUID().uuidString).appendingPathExtension("csv.gz")
        try compressed.write(to: file)
        defer { try? FileManager.default.removeItem(at: file) }

        XCTAssertThrowsError(try SeventeenLandsCSVReader.readTable(
            from: file,
            onHeader: { _ in },
            onRow: { _ in }
        ))
    }
}
