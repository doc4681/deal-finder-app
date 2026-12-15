import SwiftUI
import PhotosUI

/// Photo -> product: 1) barcode on device, 2) otherwise Google Lens via the
/// backend, 3) the user confirms/edits the product name, 4) price comparison.
struct PhotoSearchView: View {
    @State private var pickerItem: PhotosPickerItem?
    @State private var image: UIImage?
    @State private var showCamera = false
    @State private var working = false
    @State private var error: String?
    @State private var lens: LensResponse?
    @State private var query = ""
    @State private var path: [String] = []
    @FocusState private var nameFocused: Bool

    var body: some View {
        NavigationStack(path: $path) {
            ScrollView {
                VStack(spacing: 16) {
                    if let image {
                        Image(uiImage: image).resizable().scaledToFit()
                            .frame(maxHeight: 260).clipShape(RoundedRectangle(cornerRadius: 12))
                    }
                    HStack {
                        Button { showCamera = true } label: {
                            Label("Scatta foto", systemImage: "camera").frame(maxWidth: .infinity)
                        }
                        .buttonStyle(.borderedProminent)
                        .disabled(!UIImagePickerController.isSourceTypeAvailable(.camera))
                        PhotosPicker(selection: $pickerItem, matching: .images) {
                            Label("Libreria", systemImage: "photo").frame(maxWidth: .infinity)
                        }
                        .buttonStyle(.bordered)
                    }
                    if working { ProgressView("Riconosco il prodotto…") }
                    if let error { Text(error).foregroundStyle(.red).font(.footnote) }
                    if let lens { lensSection(lens) }
                }
                .padding()
            }
            .keyboardDismissable()
            .onTapGesture { UIApplication.hideKeyboard() }
            .navigationTitle("Cerca con foto")
            .navigationDestination(for: String.self) { ResultsLoaderView(query: $0) }
            .sheet(isPresented: $showCamera) {
                CameraPicker { img in showCamera = false; Task { await handle(img) } }
                    .ignoresSafeArea()
            }
            .onChange(of: pickerItem) { _, item in
                Task {
                    if let data = try? await item?.loadTransferable(type: Data.self),
                       let img = UIImage(data: data) { await handle(img) }
                }
            }
        }
    }

    @ViewBuilder
    private func lensSection(_ lens: LensResponse) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("Prodotto riconosciuto (puoi correggerlo)").font(.headline)
            TextField("Nome prodotto", text: $query).textFieldStyle(.roundedBorder)
                .submitLabel(.search)
                .onSubmit { if !query.trimmingCharacters(in: .whitespaces).isEmpty { path.append(query) } }
            if let s = lens.suggestions, s.count > 1 {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack {
                        ForEach(s, id: \.self) { sug in
                            Button(sug) { query = sug }.buttonStyle(.bordered).font(.footnote)
                        }
                    }
                }
            }
            Button("Trova il miglior prezzo") { path.append(query) }
                .buttonStyle(.borderedProminent)
                .disabled(query.trimmingCharacters(in: .whitespaces).isEmpty)
            Text("Risultati simili").font(.subheadline.bold()).padding(.top, 8)
            ForEach(lens.matches) { m in
                Button { query = m.title ?? query; nameFocused = false } label: {
                    HStack {
                        AsyncImage(url: URL(string: m.thumbnail ?? "")) { $0.resizable().scaledToFit() }
                            placeholder: { Color.gray.opacity(0.1) }
                            .frame(width: 48, height: 48)
                        VStack(alignment: .leading) {
                            Text(m.title ?? "").font(.caption).lineLimit(2)
                            HStack {
                                Text(m.source ?? "").font(.caption2).foregroundStyle(.secondary)
                                if m.exactMatch { Tag("identico", .green) }
                            }
                        }
                        Spacer()
                    }
                }
                .buttonStyle(.plain)
            }
            Text("Fonte: \(lens.source). Tocca un risultato per usarne il nome.")
                .font(.caption2).foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
    }

    private func handle(_ img: UIImage) async {
        UIApplication.hideKeyboard()
        image = img; error = nil; lens = nil; working = true
        defer { working = false }
        if let ean = await BarcodeDetector.detect(in: img) {
            path.append(ean)          // exact variant via EAN, no upload needed
            return
        }
        do {
            let r = try await APIClient().lens(img)
            lens = r
            query = r.suggestedQuery ?? ""
            if r.matches.isEmpty { error = "Nessun prodotto riconosciuto. Prova una foto più vicina o scrivi il nome." }
        } catch { self.error = error.localizedDescription }
    }
}

struct CameraPicker: UIViewControllerRepresentable {
    let onImage: (UIImage) -> Void
    func makeUIViewController(context: Context) -> UIImagePickerController {
        let p = UIImagePickerController()
        p.sourceType = .camera
        p.delegate = context.coordinator
        return p
    }
    func updateUIViewController(_ vc: UIImagePickerController, context: Context) {}
    func makeCoordinator() -> Coordinator { Coordinator(onImage: onImage) }

    final class Coordinator: NSObject, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
        let onImage: (UIImage) -> Void
        init(onImage: @escaping (UIImage) -> Void) { self.onImage = onImage }
        func imagePickerController(_ picker: UIImagePickerController,
                                   didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]) {
            if let img = info[.originalImage] as? UIImage { onImage(img) }
        }
        func imagePickerControllerDidCancel(_ picker: UIImagePickerController) {
            picker.dismiss(animated: true)
        }
    }
}
