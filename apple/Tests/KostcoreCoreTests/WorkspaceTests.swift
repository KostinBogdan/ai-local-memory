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
