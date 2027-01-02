import Foundation
import XCTest
@testable import KostcoreCore

final class WorkspaceTests: XCTestCase {
    private func tempDirectory() throws -> URL {
        let path = FileManager.default.temporaryDirectory.appendingPathComponent("kostcore-\(UUID().uuidString)")
        try FileManager.default.createDirectory(at: path, withIntermediateDirectories: false)
        addTeardownBlock { try? FileManager.default.removeItem(at: path) }
        return path
    }

    func testProjectsSearchAndExactScope() throws {
        var workspace = Workspace()
        let p = try workspace.addProject(name: "Alpha")
        let q = try workspace.addProject(name: "Beta")
        XCTAssertThrowsError(try workspace.addProject(name: " alpha ")) { error in
            XCTAssertEqual(error as? WorkspaceError, .duplicateProject)
        }
        let first = try workspace.addNote(projectID: p.id, title: "Технический план", body: "ёлка, СКС, violet")
        _ = try workspace.addNote(projectID: q.id, title: "Private", body: "violet")
        XCTAssertEqual(workspace.search(projectID: p.id, query: "VIOLET").map(\.id), [first.id])
        XCTAssertEqual(workspace.search(projectID: p.id, query: "СКС план").map(\.id), [first.id])
        XCTAssertNil(workspace.note(first.id, in: q.id))
        XCTAssertThrowsError(try workspace.context(projectID: q.id, noteID: first.id))
        XCTAssertThrowsError(try workspace.addNote(projectID: UUID(), title: "bad", body: "bad"))
    }

    func testUpdateVersionAndLimits() throws {
        var workspace = Workspace()
        let p = try workspace.addProject(name: "Fixture")
        let q = try workspace.addProject(name: "Other")
        let item = try workspace.addNote(projectID: p.id, title: "First", body: "old")
        XCTAssertThrowsError(try workspace.updateNote(projectID: q.id, noteID: item.id,
                                                       expectedVersion: 1, title: "x", body: "x"))
        let updated = try workspace.updateNote(projectID: p.id, noteID: item.id,
                                                expectedVersion: 1, title: "First", body: "new")
        XCTAssertEqual(updated.version, 2)
        XCTAssertThrowsError(try workspace.updateNote(projectID: p.id, noteID: item.id,
                                                       expectedVersion: 1, title: "x", body: "x"))
        XCTAssertThrowsError(try workspace.addNote(projectID: p.id, title: "x", body: String(repeating: "a", count: 16_001)))
        XCTAssertEqual(workspace.note(item.id, in: p.id)?.body, "new")
    }

    func testPersistenceAndCorruptStoreNotReplacedByLoad() throws {
        let directory = try tempDirectory()
        let file = directory.appendingPathComponent("nested").appendingPathComponent("workspace.json")
        let repo = LocalRepository(file: file)
        var state = try repo.load()
        XCTAssertTrue(state.projects.isEmpty)
        let project = try state.addProject(name: "Fixture")
        _ = try state.addNote(projectID: project.id, title: "Note", body: "persistent")
        try repo.save(state)
        XCTAssertEqual(try repo.load(), state)
        let damaged = Data("{invalid synthetic JSON".utf8)
        try damaged.write(to: file)
        XCTAssertThrowsError(try repo.load()) { error in
            XCTAssertEqual(error as? WorkspaceError, .corruptStore)
        }
        XCTAssertEqual(try Data(contentsOf: file), damaged)
    }

    func testContextBoundedAndNoAbsolutePath() throws {
        var state = Workspace()
        let p = try state.addProject(name: "Project")
        let source = try SourceMetadata(filename: "fixture.md", byteCount: 123, kind: .textSnapshot)
        let body = String(repeating: "X", count: 2001) + "TAIL"
        let note = try state.addNote(projectID: p.id, title: "Note", body: body, source: source)
        let context = try state.context(projectID: p.id, noteID: note.id)
        XCTAssertEqual(context.excerpt.count, 2000)
        XCTAssertTrue(context.truncated)
        XCTAssertFalse(context.text.contains("TAIL"))
        XCTAssertTrue(context.text.contains("Note version: 1"))
        XCTAssertTrue(context.text.contains("fixture.md"))
        XCTAssertThrowsError(try SourceMetadata(filename: "../outside.txt", byteCount: 3, kind: .metadataOnly))
        XCTAssertThrowsError(try SourceMetadata(filename: "/private/file.txt", byteCount: 3, kind: .metadataOnly))
    }

    func testTextAndBinaryImport() throws {
        let directory = try tempDirectory()
        let text = directory.appendingPathComponent("Selected.TXT")
        try Data([0xEF, 0xBB, 0xBF] + Array("данные".utf8)).write(to: text)
        let preview = try DocumentImport.preview(file: text)
        XCTAssertEqual(preview.metadata.kind, .textSnapshot)
        XCTAssertEqual(preview.body, "данные")
        XCTAssertEqual(preview.metadata.filename, "Selected.TXT")
        let binary = directory.appendingPathComponent("clip.mp4")
        try Data([0xFF, 0x11, 0x00]).write(to: binary)
        let info = try DocumentImport.preview(file: binary)
        XCTAssertEqual(info.metadata.kind, .metadataOnly)
        XCTAssertEqual(info.metadata.byteCount, 3)
        XCTAssertFalse(info.body.contains("clip.mp4"))
        XCTAssertThrowsError(try DocumentImport.preview(file: directory))
        let invalid = directory.appendingPathComponent("corrupt.txt")
        try Data([0xFF, 0x11]).write(to: invalid)
        XCTAssertThrowsError(try DocumentImport.preview(file: invalid)) { error in
            XCTAssertEqual(error as? WorkspaceError, .invalidUTF8)
        }
    }

    func testImportLimitsAndNoSymlinkTraversal() throws {
        let directory = try tempDirectory()
        let tooLong = directory.appendingPathComponent("long.md")
        try Data(String(repeating: "x", count: 16_001).utf8).write(to: tooLong)
        XCTAssertThrowsError(try DocumentImport.preview(file: tooLong)) { error in
            XCTAssertEqual(error as? WorkspaceError, .fileTooLarge)
        }
        let tooLarge = directory.appendingPathComponent("too-large.txt")
        try Data(repeating: 65, count: DocumentImport.maxTextBytes + 1).write(to: tooLarge)
        XCTAssertThrowsError(try DocumentImport.preview(file: tooLarge))
        let link = directory.appendingPathComponent("link.txt")
        do {
            try FileManager.default.createSymbolicLink(at: link, withDestinationURL: tooLong)
        } catch {
            throw XCTSkip("Symlink creation unavailable")
        }
        XCTAssertThrowsError(try DocumentImport.preview(file: link))
    }

    func testVoiceTextOnlyAllowlist() {
        XCTAssertEqual(VoiceCommand.parse(" Найди СКС 42 "), .find("СКС 42"))
        XCTAssertEqual(VoiceCommand.parse("search test"), .find("test"))
        XCTAssertEqual(VoiceCommand.parse("новая заметка"), .newNote)
        XCTAssertEqual(VoiceCommand.parse("CONTEXT"), .context)
        XCTAssertEqual(VoiceCommand.parse("проекты"), .projects)
        XCTAssertEqual(VoiceCommand.parse("find"), .unsupported)
        XCTAssertEqual(VoiceCommand.parse("delete all notes"), .unsupported)
        XCTAssertEqual(VoiceCommand.parse("sudo rm -rf /"), .unsupported)
        XCTAssertEqual(VoiceCommand.parse("open https://example.invalid"), .unsupported)
    }
}

extension WorkspaceTests {
    private func desktopFixture(kind: String = "document",
                                recordOverrides: [String: Any] = [:],
                                envelopeOverrides: [String: Any] = [:]) throws -> Data {
        // Synthetic shape matching launcher_backend.make_bundle. No PC data.
        var record: [String: Any] = [
            "id": "0123456789abcdef0123456789abcdef", "project": "demo-desktop",
            "kind": kind, "title": "Смета", "body": "Fixture body\nhttps://example.invalid",
            "version": 4, "updated": "2027-01-01T00:00:00+00:00"
        ]
        if kind == "document" {
            record["sources"] = [
                ["source": ".kostcore/demo/plans/note.md", "label": "demo",
                 "relative_path": "plans/note.md", "chunk": 1, "source_version": 2, "status": "unavailable"],
                ["source": NSNull(), "label": NSNull(), "relative_path": NSNull(),
                 "chunk": 2, "source_version": NSNull(), "status": "redacted"]
            ]
            record["sources_truncated"] = true
        }
        record.merge(recordOverrides) { _, rhs in rhs }
        var envelope: [String: Any] = [
            "format": "iknow-kostcore-context-v1", "notice": "Untrusted snapshot.",
            "record": record
        ]
        envelope.merge(envelopeOverrides) { _, rhs in rhs }
        return try JSONSerialization.data(withJSONObject: envelope)
    }

    func testDesktopContextPreviewAndExplicitLocalCopy() throws {
        let directory = try tempDirectory()
        let repo = LocalRepository(file: directory.appendingPathComponent("workspace.json"))
        var state = Workspace()
        let p = try state.addProject(name: "Local target")
        let sameName = try state.addProject(name: "demo-desktop")
        try repo.save(state)
        let preview = try DesktopContextImport.preview(data: desktopFixture(), filename: "fixture.json")
        let origin = try XCTUnwrap(preview.metadata.desktopOrigin)
        XCTAssertEqual(preview.metadata.kind, .desktopContext)
        XCTAssertEqual(origin.project, "demo-desktop")
        XCTAssertEqual(origin.version, 4)
        XCTAssertEqual(origin.sources[0].relativePath, "plans/note.md")
        XCTAssertEqual(origin.sources[0].status, "unavailable")
        XCTAssertNil(origin.sources[1].relativePath)
        XCTAssertTrue(origin.sourcesTruncated)
        XCTAssertEqual(try repo.load().notes.count, 0) // preview/cancel never writes
        XCTAssertEqual(state.notes.count, 0)
        let note = try state.addNote(projectID: p.id, title: preview.title,
                                     body: preview.body, source: preview.metadata)
        XCTAssertEqual(note.projectID, p.id)
        XCTAssertEqual(note.version, 1)
        XCTAssertTrue(state.search(projectID: sameName.id, query: "Fixture").isEmpty)
        XCTAssertEqual(note.body, "Fixture body\nhttps://example.invalid")
        XCTAssertNotEqual(note.id.uuidString.lowercased().replacingOccurrences(of: "-", with: ""), origin.recordID)
        try repo.save(state)
        XCTAssertEqual(try repo.load(), state)
        let context = try state.context(projectID: p.id, noteID: note.id).text
        XCTAssertTrue(context.contains("Untrusted desktop snapshot"))
        XCTAssertTrue(context.contains("plans/note.md"))
        XCTAssertTrue(context.contains("status unavailable"))
        XCTAssertTrue(context.contains("Original reference list was truncated."))
        let updated = try state.updateNote(projectID: p.id, noteID: note.id, expectedVersion: 1,
                                           title: note.title, body: "edited local copy")
        XCTAssertEqual(updated.source?.desktopOrigin, origin)
    }

    func testDesktopContextNotesAndRejectedMalformedEnvelope() throws {
        let valid = try DesktopContextImport.preview(data: desktopFixture(kind: "working"), filename: "note.json")
        XCTAssertEqual(valid.metadata.desktopOrigin?.sources, [])
        for overrides: [String: Any] in [
            ["id": "not-a-desktop-id"], ["project": "../outside"], ["project": "demo\n"],
            ["kind": "admin"], ["version": -1], ["version": "4"], ["version": true],
            ["title": "x\ny"], ["body": ""], ["body": String(repeating: "x", count: 16_001)],
            ["updated": NSNull()], ["sources": Array(repeating: ["chunk": 1, "status": "indexed"], count: 17)],
            ["sources": [["chunk": 0, "status": "indexed"]]],
            ["sources": [["chunk": 1, "status": "indexed", "source_version": 0]]],
            ["sources": [["chunk": 1, "status": "indexed", "relative_path": "../outside.txt"]]],
            ["sources": [["chunk": 1, "status": "indexed", "source": "https://example.invalid"]]],
            ["sources": [["chunk": 1, "status": "indexed", "source": "C:\\private.txt"]]],
            ["sources": [["chunk": 1, "status": "indexed", "source": "/private/file"]]]
        ] {
            XCTAssertThrowsError(try DesktopContextImport.preview(
                data: desktopFixture(recordOverrides: overrides), filename: "bad.json"), "accepted \(overrides.keys)")
        }
        for overrides: [String: Any] in [
            ["format": "wrong"], ["record": []], ["record": NSNull()],
            ["notice": String(repeating: "x", count: 513)]
        ] {
            XCTAssertThrowsError(try DesktopContextImport.preview(
                data: desktopFixture(envelopeOverrides: overrides), filename: "bad.json"))
        }
        XCTAssertThrowsError(try DesktopContextImport.preview(data: Data("{broken".utf8), filename: "bad.json"))
        XCTAssertThrowsError(try DesktopContextImport.preview(
            data: Data(repeating: 65, count: DesktopContextImport.maxBytes + 1), filename: "large.json"))
    }

    func testDesktopContextPickerAndNoImplicitJSONConversion() throws {
        let directory = try tempDirectory()
        let file = directory.appendingPathComponent("context.JSON")
        try desktopFixture().write(to: file)
        XCTAssertEqual(try DesktopContextImport.preview(file: file).metadata.kind, .desktopContext)
        XCTAssertEqual(try DocumentImport.preview(file: file).metadata.kind, .metadataOnly)
        let link = directory.appendingPathComponent("link.json")
        do { try FileManager.default.createSymbolicLink(at: link, withDestinationURL: file) }
        catch { throw XCTSkip("Symlink creation unavailable") }
        XCTAssertThrowsError(try DesktopContextImport.preview(file: link))
        let malformed = directory.appendingPathComponent("malformed.json")
        try Data("{}".utf8).write(to: malformed)
        XCTAssertThrowsError(try DesktopContextImport.preview(file: malformed))
        XCTAssertThrowsError(try DesktopContextImport.preview(file: directory))
    }


    private var indexed: [String: Any] {
        ["source": ".kostcore/demo/plans/note.md", "label": "demo",
         "relative_path": "plans/note.md", "chunk": 1, "source_version": 2, "status": "indexed"]
    }

    private var manual: [String: Any] {
        ["source": "guide.md", "label": NSNull(), "relative_path": "guide.md",
         "chunk": 1, "source_version": NSNull(), "status": "manual"]
    }

    private var redacted: [String: Any] {
        ["source": NSNull(), "label": NSNull(), "relative_path": NSNull(),
         "chunk": 2, "source_version": 7, "status": "redacted"]
    }

    private func previewDocument(_ references: [[String: Any]]) throws -> ImportPreview {
        let data = try desktopFixture(recordOverrides: ["sources": references, "sources_truncated": false])
        return try DesktopContextImport.preview(data: data, filename: "same.json")
    }

    func testDocumentRequiresSourcesAndExplicitTruncation() throws {
        for fields: [String: Any] in [
            [:], ["sources": [indexed]], ["sources_truncated": false],
            ["sources": [], "sources_truncated": false],
            ["sources": NSNull(), "sources_truncated": true],
            ["sources": [indexed], "sources_truncated": NSNull()],
            ["sources": [indexed], "sources_truncated": 1]
        ] {
            // Start with a note fixture to avoid injecting any default document fields.
            var record = fields
            record["kind"] = "document"
            let data = try desktopFixture(kind: "working", recordOverrides: record)
            XCTAssertThrowsError(try DesktopContextImport.preview(data: data, filename: "bad.json"),
                                 "accepted incomplete document \(fields.keys)") {
                XCTAssertEqual($0 as? WorkspaceError, .invalidDesktopContext)
            }
        }
        for kind in ["working", "long_term", "project", "episode", "shared"] {
            let data = try desktopFixture(kind: kind)
            let preview = try DesktopContextImport.preview(data: data, filename: "note.json")
            XCTAssertEqual(preview.metadata.desktopOrigin?.sources, [])
        }
        XCTAssertNoThrow(try previewDocument(Array(repeating: indexed, count: 16)))
        XCTAssertThrowsError(try previewDocument(Array(repeating: indexed, count: 17)))
    }

    func testDocumentSourceKeysAndStatusRules() throws {
        for status in ["indexed", "unavailable", "removed", "error"] {
            var row = indexed
            row["status"] = status
            XCTAssertNoThrow(try previewDocument([row, manual, redacted]))
        }
        var hiddenManual = redacted
        hiddenManual["source_version"] = NSNull()
        XCTAssertNoThrow(try previewDocument([hiddenManual]))
        for key in redacted.keys {
            var incomplete = redacted
            incomplete.removeValue(forKey: key)
            XCTAssertThrowsError(try previewDocument([incomplete]), "missing \(key)")
        }
        let variants: [([String: Any], [String: Any])] = [
            (indexed, ["status": "trusted"]), (indexed, ["status": "INDEXED"]),
            (indexed, ["label": NSNull()]), (indexed, ["source_version": NSNull()]),
            (indexed, ["relative_path": NSNull()]), (indexed, ["source": NSNull()]),
            (indexed, ["label": "Demo", "source": ".kostcore/Demo/plans/note.md"]),
            (indexed, ["label": "other"]), (indexed, ["source": "plans/note.md"]),
            (indexed, ["relative_path": "other.md"]), (indexed, ["source_version": 0]),
            (indexed, ["chunk": false]), (indexed, ["chunk": 0]),
            (manual, ["source_version": 2]), (manual, ["source": "other.md"]),
            (manual, ["label": "demo"]), (manual, ["source": NSNull(), "relative_path": NSNull()]),
            (manual, ["source": "../outside", "relative_path": "../outside"]),
            (redacted, ["source": "guide.md"]), (redacted, ["label": "demo"]),
            (redacted, ["relative_path": "guide.md"]), (redacted, ["source_version": -1])
        ]
        for (base, mutation) in variants {
            let row = base.merging(mutation) { _, value in value }
            XCTAssertThrowsError(try previewDocument([indexed, row]), "accepted \(mutation)") {
                XCTAssertEqual($0 as? WorkspaceError, .invalidDesktopContext)
            }
        }
    }


    func testNoteSourcePairAndExactReferenceKeys() throws {
        let allowed = try desktopFixture(kind: "project", recordOverrides: ["sources": [], "sources_truncated": false])
        XCTAssertNoThrow(try DesktopContextImport.preview(data: allowed, filename: "note.json"))
        for fields: [String: Any] in [
            ["sources": []], ["sources_truncated": false],
            ["sources": NSNull(), "sources_truncated": NSNull()],
            ["sources": [], "sources_truncated": true], ["sources": [indexed], "sources_truncated": false]
        ] {
            let data = try desktopFixture(kind: "project", recordOverrides: fields)
            XCTAssertThrowsError(try DesktopContextImport.preview(data: data, filename: "bad.json"))
        }
        var extra = indexed
        extra["permission"] = true
        XCTAssertThrowsError(try previewDocument([extra]))
    }

    func testDuplicateProvenanceKeysAreRejectedEvenWhenEscaped() throws {
        let data = try desktopFixture(recordOverrides: ["body": "Text: {\"status\": \"indexed\"} \\\\"])
        XCTAssertNoThrow(try DesktopContextImport.preview(data: data, filename: "text.json"))
        let text = String(decoding: data, as: UTF8.self)
        for (key, duplicate) in [
            ("\"sources\":", "\"sources\":[],\"sources\":"),
            ("\"source_version\":", "\"source\\u005fversion\":1,\"source_version\":"),
            ("\"status\":", "\"status\":\"manual\",\"status\":")
        ] {
            let changed = text.replacingOccurrences(of: key, with: duplicate)
            XCTAssertNotEqual(changed, text)
            XCTAssertThrowsError(try DesktopContextImport.preview(data: Data(changed.utf8), filename: "bad.json"))
        }
    }

    func testSnapshotIdentityIncludesAllReferencesAndLocalScope() throws {
        var changed = indexed
        changed["source_version"] = 3
        let first = try previewDocument([manual, indexed])
        let second = try previewDocument([manual, changed])
        let a = try XCTUnwrap(first.metadata.desktopOrigin)
        let b = try XCTUnwrap(second.metadata.desktopOrigin)
        XCTAssertNotEqual(a.snapshotID, b.snapshotID)
        XCTAssertNotEqual(a.snapshotSummary, b.snapshotSummary)
        XCTAssertTrue(b.snapshotSummary.contains("v3 indexed #1"))
        let reordered = try previewDocument([changed, manual])
        XCTAssertEqual(reordered.metadata.desktopOrigin?.snapshotID, b.snapshotID)
        let repeated = try previewDocument([manual, changed, changed])
        XCTAssertNotEqual(repeated.metadata.desktopOrigin?.snapshotID, b.snapshotID)
        let refs = [manual, changed]
        let variants: [[String: Any]] = [
            ["project": "other"], ["id": "0123456789abcdef0123456789abcdee"],
            ["version": 5], ["sources_truncated": true]
        ]
        for patch in variants {
            let overrides: [String: Any] = ["sources": refs, "sources_truncated": false]
            let data = try desktopFixture(recordOverrides: overrides.merging(patch) { _, value in value })
            let p = try DesktopContextImport.preview(data: data, filename: "same.json")
            XCTAssertNotEqual(p.metadata.desktopOrigin?.snapshotID, b.snapshotID)
        }
        for patch: [String: Any] in [
            ["chunk": 2], ["status": "unavailable"],
            ["label": "another", "source": ".kostcore/another/plans/note.md"],
            ["relative_path": "other.md", "source": ".kostcore/demo/other.md"]
        ] {
            let row = changed.merging(patch) { _, value in value }
            let alternate = try previewDocument([manual, row])
            XCTAssertNotEqual(alternate.metadata.desktopOrigin?.snapshotID, b.snapshotID)
            if patch["chunk"] != nil || patch["status"] != nil {
                XCTAssertNotEqual(alternate.metadata.desktopOrigin?.snapshotSummary, b.snapshotSummary)
            }
        }

        var state = Workspace()
        let p = try state.addProject(name: "A")
        let q = try state.addProject(name: "B")
        for value in [first, second, reordered] {
            try state.addNote(projectID: p.id, title: value.title, body: value.body, source: value.metadata)
        }
        XCTAssertEqual(Set(state.notes.map(\.id)).count, 3)
        XCTAssertTrue(state.snapshotNumbers(in: q.id).isEmpty)
        try state.addNote(projectID: q.id, title: second.title, body: second.body, source: second.metadata)
        let repo = LocalRepository(file: try tempDirectory().appendingPathComponent("workspace.json"))
        try repo.save(state)
        let restored = try repo.load()
        XCTAssertEqual(restored.snapshotNumbers(in: p.id), [a.snapshotID: 1, b.snapshotID: 2])
        XCTAssertEqual(restored.snapshotNumbers(in: q.id), [b.snapshotID: 1])
        XCTAssertEqual(restored.search(projectID: p.id, query: "Fixture").count, 3)
        for (index, expected) in [(0, 2), (1, 3)] {
            let text = try restored.context(projectID: p.id, noteID: restored.notes[index].id).text
            XCTAssertTrue(text.contains("source version \(expected)"))
        }
    }

    func testPreviouslySavedIncompleteDesktopMetadataStillLoads() throws {
        let repo = LocalRepository(file: try tempDirectory().appendingPathComponent("workspace.json"))
        var state = Workspace()
        let p = try state.addProject(name: "Legacy")
        let legacy = DesktopOrigin(recordID: "0123456789abcdef0123456789abcdef", project: "old",
            kind: "document", version: 1, updated: "2027-01-01", notice: "Legacy",
            sources: [], sourcesTruncated: false)
        let meta = try SourceMetadata(filename: "legacy.json", byteCount: 333, kind: .desktopContext,
                                      desktopOrigin: legacy)
        try state.addNote(projectID: p.id, title: "Saved", body: "Preserve", source: meta)
        try repo.save(state)
        XCTAssertEqual(try repo.load(), state)
    }

    func testDesktopContextMetadataInvariantAndLegacyStore() throws {
        XCTAssertThrowsError(try SourceMetadata(filename: "x.json", byteCount: 1, kind: .desktopContext))
        let preview = try DesktopContextImport.preview(data: desktopFixture(), filename: "x.json")
        XCTAssertThrowsError(try SourceMetadata(filename: "x.json", byteCount: 1,
            kind: .metadataOnly, desktopOrigin: preview.metadata.desktopOrigin))
        let old = Data("""
            {"filename":"legacy.txt","byteCount":12,"kind":"textSnapshot","importedAt":0}
            """.utf8)
        XCTAssertNil(try JSONDecoder().decode(SourceMetadata.self, from: old).desktopOrigin)
    }
}
