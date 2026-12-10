import SafariServices
import SwiftUI

/// Reads whether the Safari extension is turned on and opens Safari's
/// extension settings. macOS only — iOS offers no API for either.
@MainActor
final class ExtensionStatus: ObservableObject {
    static let extensionID = "com.aaryanbindage.cleartube.mac.extension"

    @Published var isEnabled: Bool?

    var label: String {
        switch isEnabled {
        case .some(true): return "ClearTube is on in Safari"
        case .some(false): return "ClearTube is off in Safari"
        case .none: return "Checking Safari…"
        }
    }

    func refresh() {
        SFSafariExtensionManager.getStateOfSafariExtension(withIdentifier: Self.extensionID) { state, _ in
            Task { @MainActor in self.isEnabled = state?.isEnabled ?? false }
        }
    }

    func openSafariSettings() {
        SFSafariApplication.showPreferencesForExtension(withIdentifier: Self.extensionID) { _ in
            Task { @MainActor in self.refresh() }
        }
    }
}
