import SwiftUI
import UniformTypeIdentifiers
import Foundation

@main
@MainActor
struct KostcoreApp: App {
    @StateObject private var model = WorkspaceModel()
    var body: some Scene {
        WindowGroup {
            WorkspaceView(model: model)
        }
    }
}

private struct PendingImport: Identifiable {
    let id = UUID()
    let projectID: UUID
    let preview: ImportPreview
}

private enum SheetRoute: Identifiable {
    case project
    case note(UUID)
    case imported(PendingImport)
    case context(LocalContext)
    case command

    var id: String {
        switch self {
        case .project: return "project"
        case .note(let id): return "note-\(id.uuidString)"
        case .imported(let item): return "import-\(item.id.uuidString)"
        case .context(let item): return "context-\(item.noteID.uuidString)-\(item.version)"
        case .command: return "command"
        }
    }
}

@MainActor
struct WorkspaceView: View {
    @ObservedObject var model: WorkspaceModel
    @State private var projectID: UUID?
    @State private var noteID: UUID?
    @State private var query = ""
    @State private var columns: NavigationSplitViewVisibility = .all
    @State private var sheet: SheetRoute?
    @State private var importer = false
    @State private var importTarget: UUID?
    @State private var importingDesktopContext = false
    @State private var readingFile = false
    @State private var errorText: String?
    @State private var pendingCommand: VoiceCommand?

    private var activeProject: LocalProject? {
        guard let projectID else { return nil }
        return model.workspace.project(projectID)
    }

    private var selectedNote: LocalNote? {
        guard let projectID, let noteID else { return nil }
        return model.workspace.note(noteID, in: projectID)
    }

    var body: some View {
        NavigationSplitView(columnVisibility: $columns) {
            List(selection: $projectID) {
                Section("Your projects") {
                    ForEach(model.workspace.projects) { project in
                        NavigationLink(value: project.id) {
                            Label(project.name, systemImage: "folder")
                        }
                    }
                    if model.workspace.projects.isEmpty {
                        Text("Create a project to begin.").foregroundStyle(.secondary)
                    }
                }
                Section("Local workspace") {
                    Label("Offline • no network service", systemImage: "lock")
                        .font(.footnote)
                    Text("No microphone, PC or glasses connection.")
                        .font(.caption).foregroundStyle(.secondary)
                }
            }
            .navigationTitle("IKNOW KOSTCORE")
            .toolbar {
                ToolbarItem(placement: .primaryAction) {
                    Button { sheet = .project } label: { Label("New project", systemImage: "plus") }
                }
                ToolbarItem(placement: .automatic) {
                    Button { sheet = .command } label: { Label("Text commands", systemImage: "text.bubble") }
                }
            }
        } content: {
            if let project = activeProject {
                List(selection: $noteID) {
                    let results = model.workspace.search(projectID: project.id, query: query)
                    let numbers = model.workspace.snapshotNumbers(in: project.id)
                    if results.isEmpty {
                        Text(query.isEmpty ? "No notes yet." : "No matching notes.")
                            .foregroundStyle(.secondary)
                    }
                    ForEach(results) { note in
                        NavigationLink(value: note.id) {
                            VStack(alignment: .leading, spacing: 4) {
                                Text(note.title).font(.headline)
                                Text(note.body).lineLimit(2).font(.subheadline)
                                    .foregroundStyle(.secondary)
                                if let origin = note.source?.desktopOrigin {
                                    SnapshotCaption(origin: origin, number: numbers[origin.snapshotID])
                                }
                                Text(note.source?.filename ?? "Local note")
                                    .font(.caption)
                            }
                        }
                    }
                }
                .searchable(text: $query, prompt: "Search project notes")
                .navigationTitle(project.name)
                .toolbar {
                    ToolbarItemGroup(placement: .primaryAction) {
                        Button { sheet = .note(project.id) } label: {
                            Label("New note", systemImage: "square.and.pencil")
                        }
                        Button {
                            importTarget = project.id
                            importingDesktopContext = false
                            importer = true
                        } label: {
                            Label("Select file", systemImage: "doc.badge.plus")
                        }
                        .disabled(readingFile)
                        Button {
                            importTarget = project.id
                            importingDesktopContext = true
                            importer = true
                        } label: {
                            Label("Import desktop context", systemImage: "doc.text")
                        }
                        .disabled(readingFile)
                        Button { sheet = .command } label: {
                            Label("Text commands", systemImage: "text.bubble")
                        }
                    }
                }
            } else {
                ContentUnavailableView("Choose a project", systemImage: "folder",
                                       description: Text("Use the sidebar to select a project."))
            }
        } detail: {
            if let note = selectedNote {
                NoteDetail(note: note, model: model) {
                    showContext(note)
                }.id(note.id)
            } else {
                ContentUnavailableView("Choose a note", systemImage: "document",
                                       description: Text("View, edit or export a local note."))
            }
        }
        .onChange(of: projectID) { oldValue, newValue in
            if oldValue != newValue {
                noteID = nil
                query = ""
            }
        }
        .fileImporter(isPresented: $importer, allowedContentTypes: importingDesktopContext ? [.json] : [.data],
                      allowsMultipleSelection: false, onCompletion: handleSelection)
        .sheet(item: $sheet, onDismiss: runPendingCommand) { route in
            switch route {
            case .project:
                ProjectSheet { name in
                    let item = try model.addProject(name)
                    projectID = item.id
                }
            case .note(let target):
                if let p = model.workspace.project(target) {
                    AddNoteSheet(projectName: p.name) { title, body in
                        let item = try model.addNote(projectID: target, title: title, body: body)
                        if projectID == target { noteID = item.id; query = "" }
                    }
                }
            case .imported(let item):
                if let p = model.workspace.project(item.projectID) {
                    ImportSheet(projectName: p.name, preview: item.preview,
                                numbers: model.workspace.snapshotNumbers(in: p.id)) {
                        let note = try model.acceptImport(projectID: p.id, preview: item.preview)
                        if projectID == p.id { noteID = note.id; query = "" }
                    }
                }
            case .context(let context):
                ContextSheet(context: context)
            case .command:
                CommandSheet { command in
                    pendingCommand = command
                }
            }
        }
        .alert("Local operation", isPresented: Binding(
            get: { errorText != nil }, set: { if !$0 { errorText = nil } })) {
                Button("OK", role: .cancel) { errorText = nil }
            } message: { Text(errorText ?? "") }
        .overlay {
            if readingFile {
                ProgressView("Reading selected file…")
                    .padding(24)
                    .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 12))
                    .accessibilityLabel("Reading selected file")
            }
        }
        .disabled(readingFile || model.startupError != nil)
        .overlay {
            if let startupError = model.startupError {
                ContentUnavailableView("Workspace could not open",
                    systemImage: "exclamationmark.triangle",
                    description: Text(startupError + " Existing local data remains untouched."))
                    .padding()
                    .background(.regularMaterial)
            }
        }
    }

    private func showContext(_ note: LocalNote) {
        do {
            let context = try model.workspace.context(projectID: note.projectID, noteID: note.id)
            sheet = .context(context)
        } catch { errorText = WorkspaceModel.display(error) }
    }

    private func handleSelection(_ result: Result<[URL], Error>) {
        guard let target = importTarget else { return }
        importTarget = nil
        let desktop = importingDesktopContext
        importingDesktopContext = false
        switch result {
        case .failure(let error):
            if (error as NSError).code != NSUserCancelledError {
                errorText = WorkspaceModel.display(error)
            }
        case .success(let urls):
            guard urls.count == 1, let url = urls.first else { return }
            readingFile = true
            Task {
                // The user selected this one URL. No folder scan, bookmark or
                // automatic background permission. Release scope after preview.
                defer { readingFile = false }
                do {
                    let preview = try await Task.detached(priority: .userInitiated) {
                        let granted = url.startAccessingSecurityScopedResource()
                        defer { if granted { url.stopAccessingSecurityScopedResource() } }
                        return try desktop ? DesktopContextImport.preview(file: url) : DocumentImport.preview(file: url)
                    }.value
                    sheet = .imported(PendingImport(projectID: target, preview: preview))
                } catch {
                    errorText = WorkspaceModel.display(error)
                }
            }
        }
    }

    private func runPendingCommand() {
        guard let command = pendingCommand else { return }
        pendingCommand = nil
        switch command {
        case .projects:
            projectID = nil
            noteID = nil
            columns = .all
        case .find(let text):
            guard activeProject != nil else { errorText = "Choose a project first."; return }
            noteID = nil
            query = text
        case .newNote:
            guard let project = activeProject else { errorText = "Choose a project first."; return }
            sheet = .note(project.id)
        case .context:
            guard let note = selectedNote else { errorText = "Choose a note first."; return }
            showContext(note)
        case .unsupported:
            errorText = "Unsupported command; nothing was executed."
        }
    }
}

@MainActor
private struct ProjectSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var name = ""
    @State private var error: String?
    let save: (String) throws -> Void
    var body: some View {
        NavigationStack {
            Form {
                TextField("Project name", text: $name)
                Text("Local on this device. No account or synchronization.")
                    .font(.caption).foregroundStyle(.secondary)
                if let error { Text(error).foregroundStyle(.red) }
            }
            .navigationTitle("New project")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Create") {
                        do { try save(name); dismiss() }
                        catch { self.error = WorkspaceModel.display(error) }
                    }.disabled(name.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty)
                }
            }
        }
        .frame(minWidth: 300, minHeight: 240)
    }
}

@MainActor
private struct AddNoteSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var title = ""
    @State private var bodyText = ""
    @State private var error: String?
    let projectName: String
    let save: (String, String) throws -> Void
    var body: some View {
        NavigationStack {
            Form {
                Section("Project") { Text(projectName) }
                Section("New note") {
                    TextField("Title", text: $title)
                    TextEditor(text: $bodyText)
                        .frame(minHeight: 140).accessibilityLabel("Note text")
                }
                if let error { Text(error).foregroundStyle(.red) }
            }
            .navigationTitle("New note")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Save") {
                        do { try save(title, bodyText); dismiss() }
                        catch { self.error = WorkspaceModel.display(error) }
                    }
                }
            }
        }
        .frame(minWidth: 300, minHeight: 360)
    }
}

@MainActor
private struct NoteDetail: View {
    let model: WorkspaceModel
    let openContext: () -> Void
    @State private var draftTitle: String
    @State private var draftBody: String
    @State private var saved: LocalNote
    @State private var showingSources = false
    @State private var error: String?

    init(note: LocalNote, model: WorkspaceModel, openContext: @escaping () -> Void) {
        self.model = model
        self.openContext = openContext
        _draftTitle = State(initialValue: note.title)
        _draftBody = State(initialValue: note.body)
        _saved = State(initialValue: note)
    }
    private var dirty: Bool { draftTitle != saved.title || draftBody != saved.body }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            TextField("Title", text: $draftTitle).font(.title2.bold())
            HStack {
                Text("Version \(saved.version)").font(.caption)
                if dirty { Text("Unsaved draft").font(.caption).foregroundStyle(.orange) }
                Spacer()
            }
            if let source = saved.source {
                Label("\(source.filename) · \(source.byteCount) bytes · \(source.kind == .desktopContext ? "desktop snapshot" : (source.kind == .textSnapshot ? "text snapshot" : "metadata only"))",
                      systemImage: "doc").font(.caption)
                if let origin = source.desktopOrigin {
                    Text("Untrusted desktop snapshot — freshness and permissions are not verified.")
                        .font(.caption).foregroundStyle(.orange)
                    let number = model.workspace.snapshotNumbers(in: saved.projectID)[origin.snapshotID]
                    SnapshotCaption(origin: origin, number: number)
                    Button("View record and sources") { showingSources = true }
                        .sheet(isPresented: $showingSources) {
                            NavigationStack {
                                Form { SnapshotDetails(origin: origin, number: number) }
                                    .navigationTitle("Snapshot details")
                                    .toolbar {
                                        ToolbarItem(placement: .confirmationAction) {
                                            Button("Done") { showingSources = false }
                                        }
                                    }
                            }
                            .frame(minWidth: 300, minHeight: 400)
                        }
                }
                Text("Original file is not synchronized. Edits change this local note only.")
                    .font(.caption).foregroundStyle(.secondary)
            }
            Divider()
            TextEditor(text: $draftBody).accessibilityLabel("Note text")
                .frame(minHeight: 160)
            if let error { Text(error).foregroundStyle(.red).font(.caption) }
        }
        .padding()
        .navigationTitle("Note")
        .toolbar {
            ToolbarItemGroup(placement: .primaryAction) {
                Button {
                    do {
                        saved = try model.updateNote(saved, title: draftTitle, body: draftBody)
                        draftTitle = saved.title; draftBody = saved.body; error = nil
                    } catch { self.error = WorkspaceModel.display(error) }
                } label: { Label("Save note", systemImage: "checkmark") }
                .disabled(!dirty)
                Button { openContext() } label: { Label("Context", systemImage: "doc.text.magnifyingglass") }
                    .disabled(dirty)
            }
        }
    }
}

private struct SnapshotCaption: View {
    let origin: DesktopOrigin
    let number: Int?

    var body: some View {
        VStack(alignment: .leading, spacing: 2) {
            Text(verbatim: number.map { "Project snapshot #\($0)" } ?? "New project snapshot")
                .bold()
            Text(verbatim: origin.snapshotSummary)
                .lineLimit(nil).fixedSize(horizontal: false, vertical: true)
        }
        .font(.caption)
    }
}

private struct SnapshotDetails: View {
    let origin: DesktopOrigin
    let number: Int?

    var body: some View {
        Section("Untrusted desktop snapshot") {
            SnapshotCaption(origin: origin, number: number)
            Label("May be stale. Original access rights cannot be verified.", systemImage: "exclamationmark.triangle")
                .foregroundStyle(.orange)
            Text(verbatim: "Original project: \(origin.project)")
            Text(verbatim: "Record: \(origin.recordID) • \(origin.kind)")
            Text(verbatim: "Version: \(origin.version) • Updated: \(origin.updated)")
            Text(verbatim: origin.notice).font(.caption)
            Text("Only the visible source metadata can be compared. Links remain inactive.")
                .font(.caption).foregroundStyle(.secondary)
            ForEach(origin.sources.indices, id: \.self) { i in
                let ref = origin.sources[i]
                VStack(alignment: .leading, spacing: 3) {
                    Text(verbatim: "\(i + 1). \(ref.relativePath ?? "(redacted or unavailable)")").bold()
                    if let label = ref.label { Text(verbatim: "Label: \(label)") }
                    if let source = ref.source { Text(verbatim: "Source: \(source)") }
                    Text(verbatim: "Chunk \(ref.chunk) • Source version \(ref.sourceVersion.map { String($0) } ?? "unknown") • Status \(ref.status)")
                }.font(.caption)
            }
            if origin.sourcesTruncated { Text("Original reference list was truncated.") }
        }
    }
}

@MainActor
private struct ImportSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var error: String?
    let projectName: String
    let preview: ImportPreview
    let numbers: [DesktopOrigin.SnapshotID: Int]
    let save: () throws -> Void
    var body: some View {
        NavigationStack {
            Form {
                Section("Destination project") { Text(projectName) }
                Section("Selected file") {
                    Text(preview.metadata.filename)
                    Text("\(preview.metadata.byteCount) bytes")
                    Text(preview.metadata.kind == .desktopContext ? "Desktop context snapshot" :
                        (preview.metadata.kind == .textSnapshot ? "UTF-8 text snapshot" : "Metadata only; binary file is not retained"))
                }
                if let origin = preview.metadata.desktopOrigin {
                    let number = numbers[origin.snapshotID]
                    SnapshotDetails(origin: origin, number: number)
                    if number != nil {
                        Text("These record and source details already appear in this project. Adding again creates an independent copy.")
                    }
                }
                Section("Preview") {
                    Text(verbatim: preview.title).font(.headline)
                    Text(verbatim: preview.body).textSelection(.enabled)
                }
                Text(preview.metadata.desktopOrigin == nil ? "Only this preview will be added to the local project. No file is sent." :
                    "Add a new local copy with a new ID/version, not a live desktop record. Nothing is uploaded or merged.")
                    .font(.caption).foregroundStyle(.secondary)
                if let error { Text(error).foregroundStyle(.red) }
            }
            .navigationTitle("Review import")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Add locally") {
                        do { try save(); dismiss() }
                        catch { self.error = WorkspaceModel.display(error) }
                    }
                }
            }
        }
        .frame(minWidth: 300, minHeight: 400)
    }
}

private struct ContextFile: FileDocument, Sendable {
    static var readableContentTypes: [UTType] { [.plainText] }
    var text: String
    init(text: String) { self.text = text }
    init(configuration: ReadConfiguration) throws {
        guard let bytes = configuration.file.regularFileContents,
              let value = String(data: bytes, encoding: .utf8) else { throw WorkspaceError.invalidUTF8 }
        text = value
    }
    func fileWrapper(configuration: WriteConfiguration) throws -> FileWrapper {
        FileWrapper(regularFileWithContents: Data(text.utf8))
    }
}

@MainActor
private struct ContextSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var exporting = false
    @State private var outcome: String?
    let context: LocalContext
    var body: some View {
        NavigationStack {
            VStack(alignment: .leading, spacing: 12) {
                Text("Review the exact export. It is not sent to any chat.").font(.subheadline)
                if context.truncated {
                    Label("Excerpt limited to 2,000 characters", systemImage: "info.circle")
                        .font(.caption).foregroundStyle(.secondary)
                }
                ScrollView {
                    Text(context.text).font(.system(.body, design: .monospaced))
                        .frame(maxWidth: .infinity, alignment: .leading)
                        .textSelection(.enabled)
                }
                if let outcome { Text(outcome).font(.caption) }
            }
            .padding()
            .navigationTitle("Local context")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Close") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Export text…") { exporting = true }
                }
            }
        }
        .frame(minWidth: 300, minHeight: 400)
        .fileExporter(isPresented: $exporting, document: ContextFile(text: context.text),
                      contentType: .plainText,
                      defaultFilename: "kostcore-context-\(context.noteID.uuidString)") { result in
            switch result {
            case .success: outcome = "Saved to the destination you selected."
            case .failure(let error): outcome = WorkspaceModel.display(error)
            }
        }
    }
}

@MainActor
private struct CommandSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var typed = ""
    let run: (VoiceCommand) -> Void
    private var parsed: VoiceCommand { VoiceCommand.parse(typed) }
    private var description: String {
        switch parsed {
        case .find(let query): return "Search active project: \(query)"
        case .newNote: return "Open a new note draft."
        case .context: return "Open context preview for selected note."
        case .projects: return "Return to project selection."
        case .unsupported: return "Unsupported command. Nothing will execute."
        }
    }
    var body: some View {
        NavigationStack {
            Form {
                Section("Type a command") {
                    TextField("find / найди …", text: $typed)
                    Text("Optional system keyboard dictation is your choice. KOSTCORE has no app microphone or speech-recognition permission.")
                        .font(.caption)
                }
                Section("Supported commands") {
                    Text("find <query> / найди <запрос>")
                    Text("new note / новая заметка")
                    Text("context / контекст")
                    Text("projects / проекты")
                }
                Section("Proposed action") { Text(description) }
            }
            .navigationTitle("Text commands")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancel") { dismiss() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Run") { run(parsed); dismiss() }.disabled(parsed == .unsupported)
                }
            }
        }
        .frame(minWidth: 300, minHeight: 360)
    }
}
