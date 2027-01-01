import Foundation

/// A small, single-app-process JSON store; not the desktop SQLite/MCP core.
public struct LocalRepository {
    public static let maxStoreBytes = 20 * 1024 * 1024
    private let file: URL

    public init(file: URL) { self.file = file }

    public func load() throws -> Workspace {
        // Only a missing file creates an empty workspace. Corruption or read
        // failure is surfaced, and a caller must not replace the old file.
        let handle: FileHandle
        do {
            handle = try FileHandle(forReadingFrom: file)
        } catch {
            if (error as NSError).domain == NSCocoaErrorDomain,
               [NSFileNoSuchFileError, NSFileReadNoSuchFileError].contains((error as NSError).code) {
                return Workspace()
            }
            throw error
        }
        defer { try? handle.close() }
        let data = try handle.read(upToCount: Self.maxStoreBytes + 1) ?? Data()
        guard data.count <= Self.maxStoreBytes else { throw WorkspaceError.limitReached }
        do {
            let state = try JSONDecoder().decode(Workspace.self, from: data)
            try state.validate()
            return state
        } catch {
            throw WorkspaceError.corruptStore
        }
    }

    public func save(_ state: Workspace) throws {
        try state.validate()
        let encoder = JSONEncoder()
        encoder.outputFormatting = [.sortedKeys]
        let payload = try encoder.encode(state)
        guard payload.count <= Self.maxStoreBytes else { throw WorkspaceError.limitReached }
        try FileManager.default.createDirectory(at: file.deletingLastPathComponent(),
                                                withIntermediateDirectories: true)
        try payload.write(to: file, options: [.atomic])
    }
}
