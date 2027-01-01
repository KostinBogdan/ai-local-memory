import Foundation

/// Typed text (or opt-in system keyboard dictation) only. No microphone or shell.
public enum VoiceCommand: Equatable, Sendable {
    case find(String)
    case newNote
    case context
    case projects
    case unsupported

    public static func parse(_ raw: String) -> VoiceCommand {
        let text = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        let lower = text.lowercased()
        switch lower {
        case "new note", "новая заметка": return .newNote
        case "context", "контекст": return .context
        case "projects", "проекты": return .projects
        default: break
        }
        let parts = text.split(maxSplits: 1, whereSeparator: { $0.isWhitespace })
        guard parts.count == 2,
              ["find", "search", "найди", "поиск"].contains(parts[0].lowercased()) else {
            return .unsupported
        }
        let query = String(parts[1]).trimmingCharacters(in: .whitespacesAndNewlines)
        guard !query.isEmpty, query.count <= 200 else { return .unsupported }
        return .find(query)
    }
}
