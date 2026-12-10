import SwiftUI

/// Setup screen shared by the Mac and iPhone apps. The apps exist only to
/// deliver the Safari extension; this view tells people how to switch it on.
struct ContentView: View {
    #if os(macOS)
    @StateObject private var status = ExtensionStatus()
    #endif

    var body: some View {
        VStack(spacing: 20) {
            Image("Logo")
                .resizable()
                .frame(width: 96, height: 96)
                .clipShape(RoundedRectangle(cornerRadius: 22, style: .continuous))

            Text("ClearTube")
                .font(.largeTitle.bold())

            Text("Filters ads out of YouTube in Safari: video ads are stripped or skipped, and promoted videos and banners are hidden.")
                .multilineTextAlignment(.center)
                .foregroundStyle(.secondary)
                .frame(maxWidth: 420)

            #if os(macOS)
            macSetup
            #else
            iOSSetup
            #endif
        }
        .padding(32)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    #if os(macOS)
    private var macSetup: some View {
        VStack(spacing: 12) {
            Label(status.label, systemImage: status.isEnabled == true ? "checkmark.circle.fill" : "circle.dashed")
                .foregroundStyle(status.isEnabled == true ? .green : .secondary)
            Button("Open Safari Extension Settings") { status.openSafariSettings() }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
            Text("Turn on ClearTube, then allow it on youtube.com.")
                .font(.footnote)
                .foregroundStyle(.secondary)
        }
        .onAppear { status.refresh() }
    }
    #else
    private var iOSSetup: some View {
        VStack(alignment: .leading, spacing: 12) {
            step(1, "Open the **Settings** app.")
            step(2, "Go to **Apps → Safari → Extensions**.")
            step(3, "Tap **ClearTube** and turn it on.")
            step(4, "Under **Permissions**, set youtube.com to **Allow**.")
            step(5, "Open **m.youtube.com** in Safari. The YouTube app itself can't be filtered.")
        }
        .frame(maxWidth: 420, alignment: .leading)
    }

    private func step(_ n: Int, _ text: LocalizedStringKey) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 12) {
            Text("\(n)")
                .font(.headline)
                .frame(width: 26, height: 26)
                .background(Circle().fill(Color.red.opacity(0.15)))
            Text(text)
        }
    }
    #endif
}
