import Foundation

/// Only called with a file the user selected. Never persists an absolute path or a bookmark.
public struct ImportPreview: Equatable, Sendable {
    public let metadata: SourceMetadata
    public let title: String
    public let body: String
}

public enum DocumentImport {
    public static let maxTextBytes = 1_048_576
    public static let textExtensions = Set(["txt", "md", "markdown", "csv"])

    public static func preview(file: URL) throws -> ImportPreview {
        guard file.isFileURL else { throw WorkspaceError.invalidFile }
        let values = try file.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey])
        guard values.isRegularFile == true, values.isSymbolicLink != true,
              let fileSize = values.fileSize, fileSize >= 0 else { throw WorkspaceError.invalidFile }
        let name = file.lastPathComponent
        if !textExtensions.contains(file.pathExtension.lowercased()) {
            let info = try SourceMetadata(filename: name, byteCount: Int64(fileSize), kind: .metadataOnly)
            return ImportPreview(metadata: info, title: name,
                body: "File metadata only. Binary bytes were not copied, indexed or sent.")
        }
        guard fileSize <= maxTextBytes else { throw WorkspaceError.fileTooLarge }
        let handle = try FileHandle(forReadingFrom: file)
        defer { try? handle.close() }
        let bytes = try handle.read(upToCount: maxTextBytes + 1) ?? Data()
        guard bytes.count <= maxTextBytes else { throw WorkspaceError.fileTooLarge }
        guard bytes.count == fileSize else { throw WorkspaceError.invalidFile }
        guard var text = String(data: bytes, encoding: .utf8) else { throw WorkspaceError.invalidUTF8 }
        if text.hasPrefix("\u{FEFF}") { text.removeFirst() }
        guard text.count <= Workspace.maxBodyCharacters, text.utf8.count <= 65_536 else {
            throw WorkspaceError.fileTooLarge
        }
        guard !text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
            throw WorkspaceError.invalidText
        }
        let info = try SourceMetadata(filename: name, byteCount: Int64(fileSize), kind: .textSnapshot)
        return ImportPreview(metadata: info, title: name, body: text)
    }
}

/// Provenance is inert imported text, not a local ID, path, permission, or freshness claim.
public struct DesktopOrigin: Codable, Equatable, Sendable {
    public struct Reference: Codable, Equatable, Sendable {
        public let source: String?
        public let label: String?
        public let relativePath: String?
        public let chunk: Int
        public let sourceVersion: Int?
        public let status: String

        enum CodingKeys: String, CodingKey {
            case source, label, chunk, status
            case relativePath = "relative_path"
            case sourceVersion = "source_version"
        }

        fileprivate func validate() throws {
            // Logical references are displayed only; no URL or filesystem access.
            guard chunk >= 1, sourceVersion.map({ $0 >= 1 }) ?? true,
                  DesktopOrigin.boundedLabel(status, characters: 64),
                  source.map({ DesktopOrigin.logicalPath($0) }) ?? true,
                  relativePath.map({ DesktopOrigin.logicalPath($0) }) ?? true,
                  label.map({ DesktopOrigin.boundedLabel($0, characters: 120) }) ?? true
            else { throw WorkspaceError.invalidDesktopContext }
        }
    }

    public let recordID: String
    public let project: String
    public let kind: String
    public let version: Int
    public let updated: String
    public let notice: String
    public let sources: [Reference]
    public let sourcesTruncated: Bool

    fileprivate static func boundedLabel(_ value: String, characters: Int) -> Bool {
        !value.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
            value.count <= characters && value.utf8.count <= characters * 4 &&
            !value.unicodeScalars.contains(where: CharacterSet.controlCharacters.contains)
    }

    fileprivate static func logicalPath(_ value: String) -> Bool {
        // Accept logical relative identifiers, including .kostcore/..., but
        // reject absolute/traversal/URI-looking references even though inert.
        boundedLabel(value, characters: 512) &&
            !value.hasPrefix("/") && !value.contains("\\") && !value.contains(":") &&
            !value.split(separator: "/", omittingEmptySubsequences: false).contains(where: {
                $0.isEmpty || $0 == "." || $0 == ".."
            })
    }

    public func validate() throws {
        guard recordID.utf8.count == 32,
              recordID.utf8.allSatisfy({ (48...57).contains($0) || (97...102).contains($0) }),
              Self.boundedLabel(project, characters: 64),
              project.range(of: "^[a-z0-9][a-z0-9_-]{0,63}$", options: .regularExpression) != nil,
              ["working", "long_term", "project", "episode", "shared", "document"].contains(kind),
              version >= 1, Self.boundedLabel(updated, characters: 128),
              Self.boundedLabel(notice, characters: 512), sources.count <= 16,
              kind == "document" || (sources.isEmpty && !sourcesTruncated)
        else { throw WorkspaceError.invalidDesktopContext }
        for reference in sources { try reference.validate() }
    }
}

public enum DesktopContextImport {
    public static let maxBytes = 1_048_576

    private struct Envelope: Decodable {
        let format: String
        let notice: String
        let record: Record
    }
    private struct Record: Decodable {
        let id, project, kind, title, body, updated: String
        let version: Int
        let sources: [DesktopOrigin.Reference]?
        let sourcesTruncated: Bool?
        enum CodingKeys: String, CodingKey {
            case id, project, kind, title, body, updated, version, sources
            case sourcesTruncated = "sources_truncated"
        }
    }

    public static func preview(data: Data, filename: String) throws -> ImportPreview {
        guard data.count <= maxBytes else { throw WorkspaceError.fileTooLarge }
        let envelope: Envelope
        do {
            // Decode typed fields; unknown fields are never retained or acted on.
            envelope = try JSONDecoder().decode(Envelope.self, from: data)
        } catch { throw WorkspaceError.invalidDesktopContext }
        let record = envelope.record
        guard envelope.format == "iknow-kostcore-context-v1",
              DesktopOrigin.boundedLabel(record.title, characters: 240),
              record.title.utf8.count <= 1024,
              record.body.count <= Workspace.maxBodyCharacters, record.body.utf8.count <= 65_536,
              !record.body.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        else { throw WorkspaceError.invalidDesktopContext }
        let origin = DesktopOrigin(recordID: record.id, project: record.project, kind: record.kind,
            version: record.version, updated: record.updated, notice: envelope.notice,
            sources: record.sources ?? [], sourcesTruncated: record.sourcesTruncated ?? false)
        try origin.validate()
        let metadata = try SourceMetadata(filename: filename, byteCount: Int64(data.count),
                                          kind: .desktopContext, desktopOrigin: origin)
        return ImportPreview(metadata: metadata,
            title: record.title.trimmingCharacters(in: .whitespacesAndNewlines), body: record.body)
    }

    public static func preview(file: URL) throws -> ImportPreview {
        guard file.isFileURL, file.pathExtension.lowercased() == "json" else {
            throw WorkspaceError.invalidDesktopContext
        }
        let values = try file.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey])
        guard values.isRegularFile == true, values.isSymbolicLink != true,
              let fileSize = values.fileSize, fileSize >= 0 else { throw WorkspaceError.invalidFile }
        guard fileSize <= maxBytes else { throw WorkspaceError.fileTooLarge }
        let handle = try FileHandle(forReadingFrom: file)
        defer { try? handle.close() }
        let bytes = try handle.read(upToCount: maxBytes + 1) ?? Data()
        guard bytes.count <= maxBytes else { throw WorkspaceError.fileTooLarge }
        guard bytes.count == fileSize else { throw WorkspaceError.invalidFile }
        return try preview(data: bytes, filename: file.lastPathComponent)
    }
}
