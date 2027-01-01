import Foundation
import Combine

@MainActor
final class WorkspaceModel: ObservableObject {
    @Published private(set) var workspace = Workspace()
    @Published private(set) var startupError: String?
    private var repository: LocalRepository?

    init() {
        do {
            let base = try FileManager.default.url(for: .applicationSupportDirectory,
                                                   in: .userDomainMask,
                                                   appropriateFor: nil, create: true)
            let file = base.appendingPathComponent("IKNOW-KOSTCORE", isDirectory: true)
                .appendingPathComponent("workspace-v1.json")
            let repo = LocalRepository(file: file)
            workspace = try repo.load()
            repository = repo
        } catch {
            // Do not silently overwrite an unreadable or damaged workspace.
            startupError = Self.display(error)
        }
    }

    static func display(_ error: Error) -> String {
        if let known = error as? WorkspaceError {
            return known.errorDescription ?? "The operation could not be completed."
        }
        return "Local file operation failed. Existing data was not replaced."
    }

    private func transact<T>(_ operation: (inout Workspace) throws -> T) throws -> T {
        guard let repository, startupError == nil else { throw WorkspaceError.corruptStore }
        var copy = workspace
        let result = try operation(&copy)
        try repository.save(copy)
        workspace = copy
        return result
    }

    func addProject(_ name: String) throws -> LocalProject {
        try transact { try $0.addProject(name: name) }
    }

    func addNote(projectID: UUID, title: String, body: String) throws -> LocalNote {
        try transact { try $0.addNote(projectID: projectID, title: title, body: body) }
    }

    func updateNote(_ item: LocalNote, title: String, body: String) throws -> LocalNote {
        try transact { try $0.updateNote(projectID: item.projectID, noteID: item.id,
                                         expectedVersion: item.version, title: title, body: body) }
    }

    func acceptImport(projectID: UUID, preview: ImportPreview) throws -> LocalNote {
        try transact { try $0.addNote(projectID: projectID, title: preview.title,
                                     body: preview.body, source: preview.metadata) }
    }
}
