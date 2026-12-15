import SwiftUI

extension View {
    /// Lets the user hide the keyboard: drag the content down, tap the
    /// "Fine" button above the keyboard, or tap the background.
    func keyboardDismissable() -> some View {
        self
            .scrollDismissesKeyboard(.interactively)
            .toolbar {
                ToolbarItemGroup(placement: .keyboard) {
                    Spacer()
                    Button("Fine") { UIApplication.hideKeyboard() }
                }
            }
    }
}

extension UIApplication {
    static func hideKeyboard() {
        shared.sendAction(#selector(UIResponder.resignFirstResponder), to: nil, from: nil, for: nil)
    }
}
