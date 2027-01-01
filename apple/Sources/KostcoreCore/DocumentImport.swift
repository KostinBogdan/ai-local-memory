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
