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
    public struct Reference: Codable, Hashable, Sendable {
        public let source: String?
        public let label: String?
        public let relativePath: String?
        public let chunk: Int
        public let sourceVersion: Int?
        public let status: String

        enum CodingKeys: String, CodingKey, CaseIterable {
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

    /// Local comparison of declared metadata. No implicit merge or proof of file identity.
    public struct SnapshotID: Hashable, Sendable {
        let project: String
        let recordID: String
        let kind: String
        let version: Int
        let references: [Reference: Int]
        let truncated: Bool
    }

    public var snapshotID: SnapshotID {
        // The order of the export can vary. Preserve repeated and redacted entries.
        let counts = sources.reduce(into: [Reference: Int]()) { $0[$1, default: 0] += 1 }
        return SnapshotID(project: project, recordID: recordID, kind: kind, version: version,
                          references: counts, truncated: sourcesTruncated)
    }

    public var snapshotSummary: String {
        var summary = "\(project) · \(recordID.prefix(8))… · record v\(version)"
        guard kind == "document" else { return summary }
        guard !sources.isEmpty else { return summary + "\nLegacy copy · no source information" }
        let versions = sources.map { ref in
            let revision = ref.sourceVersion.map { "v\($0) " } ?? ""
            return "\(revision)\(ref.status) #\(ref.chunk)"
        }
        summary += "\nSources · " + versions.joined(separator: " · ")
        if sourcesTruncated { summary += " · list truncated" }
        return summary
    }

    fileprivate static func validSlug(_ value: String) -> Bool {
        boundedLabel(value, characters: 64) &&
            value.range(of: "^[a-z0-9][a-z0-9_-]{0,63}$", options: .regularExpression) != nil
    }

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
              Self.validSlug(project),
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

    // Only the incoming v1 envelope uses these rules. Stored Codable references
    // can omit nil fields and older local copies can lack source information.
    private struct ImportedReference: Decodable {
        private struct Field: CodingKey {
            let stringValue: String
            var intValue: Int? { nil }
            init?(stringValue: String) { self.stringValue = stringValue }
            init?(intValue: Int) { return nil }
        }
        let value: DesktopOrigin.Reference

        init(from decoder: Decoder) throws {
            let keys = try decoder.container(keyedBy: Field.self).allKeys
            let expected = DesktopOrigin.Reference.CodingKeys.allCases.map(\.rawValue)
            guard Set(keys.map(\.stringValue)) == Set(expected) else {
                throw WorkspaceError.invalidDesktopContext
            }
            let ref = try DesktopOrigin.Reference(from: decoder)
            switch ref.status {
            case "manual":
                guard let path = ref.relativePath, ref.source == path, ref.label == nil,
                      ref.sourceVersion == nil else { throw WorkspaceError.invalidDesktopContext }
            case "redacted":
                // A redacted synced source can still carry its positive revision.
                guard ref.source == nil, ref.label == nil, ref.relativePath == nil else {
                    throw WorkspaceError.invalidDesktopContext
                }
            case "indexed", "unavailable", "removed", "error":
                guard let label = ref.label, DesktopOrigin.validSlug(label),
                      let path = ref.relativePath, ref.source == ".kostcore/\(label)/\(path)",
                      ref.sourceVersion != nil else { throw WorkspaceError.invalidDesktopContext }
            default:
                throw WorkspaceError.invalidDesktopContext
            }
            // Common bounds, logical paths and positive integers are checked by origin.validate().
            value = ref
        }
    }

    private struct Record: Decodable {
        let id, project, kind, title, body, updated: String
        let version: Int
        let sources: [DesktopOrigin.Reference]
        let sourcesTruncated: Bool
        enum CodingKeys: String, CodingKey {
            case id, project, kind, title, body, updated, version, sources
            case sourcesTruncated = "sources_truncated"
        }

        init(from decoder: Decoder) throws {
            let fields = try decoder.container(keyedBy: CodingKeys.self)
            id = try fields.decode(String.self, forKey: .id)
            project = try fields.decode(String.self, forKey: .project)
            kind = try fields.decode(String.self, forKey: .kind)
            title = try fields.decode(String.self, forKey: .title)
            body = try fields.decode(String.self, forKey: .body)
            updated = try fields.decode(String.self, forKey: .updated)
            version = try fields.decode(Int.self, forKey: .version)
            if kind == "document" || fields.contains(.sources) || fields.contains(.sourcesTruncated) {
                // decode (not decodeIfPresent) rejects nulls and partial pairs.
                sourcesTruncated = try fields.decode(Bool.self, forKey: .sourcesTruncated)
                sources = try fields.decode([ImportedReference].self, forKey: .sources).map(\.value)
                if kind == "document" && sources.isEmpty { throw WorkspaceError.invalidDesktopContext }
            } else {
                sources = []
                sourcesTruncated = false
            }
        }
    }

    /// JSONDecoder can silently coalesce duplicate member names. Walk the UTF-8
    /// string tokens once, decoding escaped keys with Foundation. JSONDecoder
    /// remains responsible for the grammar, types and the actual values.
    private static func checkMemberNames(_ data: Data) throws {
        guard !data.contains(0), String(data: data, encoding: .utf8) != nil else {
            throw WorkspaceError.invalidDesktopContext
        }
        let bytes = Array(data)
        var scopes = [Set<String>]()
        var i = 0
        let decoder = JSONDecoder()
        while i < bytes.count {
            let byte = bytes[i]
            i += 1
            switch byte {
            case 123: // {
                scopes.append([])
            case 125: // }
                guard scopes.popLast() != nil else { throw WorkspaceError.invalidDesktopContext }
            case 34: // quote
                let start = i - 1
                while i < bytes.count && bytes[i] != 34 {
                    i += bytes[i] == 92 ? 2 : 1 // skip escaped byte
                }
                guard i < bytes.count else { throw WorkspaceError.invalidDesktopContext }
                i += 1
                let end = i
                while i < bytes.count && [9, 10, 13, 32].contains(bytes[i]) { i += 1 }
                if i < bytes.count && bytes[i] == 58 { // colon
                    let key = try decoder.decode(String.self, from: Data(bytes[start..<end]))
                    guard !scopes.isEmpty, scopes[scopes.count - 1].insert(key).inserted else {
                        throw WorkspaceError.invalidDesktopContext
                    }
                }
            default: break
            }
        }
    }

    public static func preview(data: Data, filename: String) throws -> ImportPreview {
        guard data.count <= maxBytes else { throw WorkspaceError.fileTooLarge }
        let envelope: Envelope
        do {
            // Extra envelope/record fields are discarded. Each source has exactly six keys.
            try checkMemberNames(data)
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
            sources: record.sources, sourcesTruncated: record.sourcesTruncated)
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
