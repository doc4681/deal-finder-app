import SwiftUI

struct SettingsView: View {
    @AppStorage("backendURL") private var backendURL = ""
    @AppStorage("appToken") private var appToken = ""
    @AppStorage("language") private var language = "de"

    var body: some View {
        NavigationStack {
            Form {
                Section("Server") {
                    TextField(APIClient.defaultBackend, text: $backendURL)
                        .keyboardType(.URL).textInputAutocapitalization(.never).autocorrectionDisabled()
                    SecureField("Token app (opzionale)", text: $appToken)
                }
                Section("Mercato") {
                    LabeledContent("Paese", value: "Svizzera (CHF)")
                    Picker("Lingua risultati", selection: $language) {
                        Text("Deutsch").tag("de"); Text("Français").tag("fr")
                        Text("Italiano").tag("it"); Text("English").tag("en")
                    }
                }
                Section("Come calcoliamo il prezzo finale") {
                    Text("Prezzo + spedizione. Per negozi esteri senza IVA svizzera: + IVA d'importazione 8,1% (non riscossa se ≤ CHF 5) + tassa di sdoganamento Posta (CHF 13 UE / 16 altri + 3% del valore). Nessun dazio sui prodotti industriali dal 1.1.2024. Regole verificate a dicembre 2026.")
                        .font(.footnote)
                }
            }
            .keyboardDismissable()
            .navigationTitle("Impostazioni")
        }
    }
}
