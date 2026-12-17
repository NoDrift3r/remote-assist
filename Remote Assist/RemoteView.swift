import SwiftUI




enum RemoteCommand: String, Codable {
    case power, up, down, left, right, select
    case back, home, menu
    case playPause, rewind, fastForward
    case volumeUp, volumeDown, mute
}

enum StreamingApp: String, CaseIterable, Identifiable {
    case netflix, youtube, prime, disney

    var id: String { rawValue }

    var title: String {
        switch self {
        case .netflix: "Netflix"
        case .youtube: "YouTube"
        case .prime:   "Prime Video"
        case .disney:  "Disney+"
        }
    }
}



@MainActor
@Observable
final class RemoteViewModel {
    enum Connection { case connecting, online, bridgeOffline, tvOffline }

    var connection: Connection = .connecting
    struct FireTV: Equatable {
        let id: String     // must match the name used with --tv in the bridge command
        let name: String
        
        
    }
    
    
    
    
    static let allTVs = [
        
        FireTV(id: "mom", name: "living Room"),
        FireTV(id: "Mirna",name: "bedroom" ),
    ]
    
    var selectedTV = RemoteViewModel.allTVs[0]
    var deviceName: String{selectedTV.name}
    
    
    
   
    private let relayURL = URL(string: "ws://192.168.1.14:8765")!
    // Must match the --token you pass to bridge.py
    private let token = "change-me"

    private var socket: URLSessionWebSocketTask?

    // Keeps the connection alive and reconnects every 3 seconds if it drops.
    func run() async {
        while !Task.isCancelled {
            connection = .connecting
            let task = URLSession.shared.webSocketTask(with: relayURL)
            socket = task
            task.resume()
            do {
                let hello = json(["type": "hello", "role": "phone", "token": token])
                try await task.send(.string(hello))
                try await task.send(.string(selectMessage()))
                while true {
                    let message = try await task.receive()
                    if case .string(let text) = message { handle(text) }
                }
            } catch {
                connection = .bridgeOffline
            }
            task.cancel(with: .goingAway, reason: nil)
            socket = nil
            try? await Task.sleep(for: .seconds(3))
        }
    }

    func send(_ command: RemoteCommand) {
        guard let socket else { return }
        let text = json(["type": "key", "key": command.rawValue])
        Task { try? await socket.send(.string(text)) }
    }

    func switchTV() {
        
        
        let tvs = RemoteViewModel.allTVs
        selectedTV = (selectedTV == tvs[0]) ? tvs[1]: tvs[0]
        guard let socket else{ return }
        
        let text = selectMessage()
        Task { try? await socket.send(.string(text))}
        
        
        
    }
    
    private func selectMessage() -> String{
        
        json(["type": "select","tv": selectedTV.id])
    }
    
    
    
    
    
    
    
    func launch(_ app: StreamingApp) {
        guard let socket else { return }
        let text = json(["type": "launch", "app": app.rawValue])
        Task { try? await socket.send(.string(text)) }
    
    }

    private func handle(_ text: String) {
        guard let data = text.data(using: .utf8),
              let object = try? JSONSerialization.jsonObject(with: data) as? [String: Any]
        else { return }

        switch object["type"] as? String {
        case "status":
            if let bridgeOnline = object["bridge_online"] as? Bool {
                connection = bridgeOnline ? .online : .bridgeOffline
            }
            if object["tv_online"] as? Bool == false {
                connection = .tvOffline
            }
        case "ack":
            connection = .online
        case "error":
            connection = .bridgeOffline
        default:
            break
        }
    }

    private func json(_ dict: [String: String]) -> String {
        guard let data = try? JSONSerialization.data(withJSONObject: dict),
              let text = String(data: data, encoding: .utf8) else { return "{}" }
        return text
    }
}




struct RemoteView: View {
    @State private var model = RemoteViewModel()

    var body: some View {
        ZStack {
            Color(.systemGroupedBackground).ignoresSafeArea()

            VStack(spacing: 26) {
                header
                DPadView(send: model.send)
                navRow
                playbackRow
                volumeAndApps
                Spacer(minLength: 0)
            }
            .padding(.horizontal, 24)
            .padding(.top, 8)
        }
        .task{await model.run()}
    
    
    }
    
    

    private var header: some View {
        HStack {
            VStack(alignment: .leading, spacing: 8) {
                Text(model.deviceName).font(.headline)
                StatusPill(state: model.connection)

                Button {
                    UIImpactFeedbackGenerator(style: .light).impactOccurred()
                    model.switchTV()
                } label: {
                    Label("Switch TV", systemImage: "arrow.left.arrow.right")
                        .font(.footnote.weight(.semibold))
                }
                .accessibilityLabel("Switch TV. Currently \(model.deviceName)")
            }
            Spacer()
            RemoteButton(symbol: "power", command: .power, size: 48, tint: .red, send: model.send)
        }
    }

    private var navRow: some View {
        HStack {
            RemoteButton(symbol: "arrow.uturn.backward", command: .back, send: model.send)
            Spacer()
            RemoteButton(symbol: "house.fill", command: .home, send: model.send)
            Spacer()
            RemoteButton(symbol: "line.3.horizontal", command: .menu, send: model.send)
        }
        .padding(.horizontal, 12)
    }

    private var playbackRow: some View {
        HStack {
            RemoteButton(symbol: "backward.fill", command: .rewind, send: model.send)
            Spacer()
            RemoteButton(symbol: "playpause.fill", command: .playPause, size: 72, send: model.send)
            Spacer()
            RemoteButton(symbol: "forward.fill", command: .fastForward, send: model.send)
        }
        .padding(.horizontal, 12)
    }

    private var volumeAndApps: some View {
        HStack(alignment: .center, spacing: 20) {
            VolumePill(send: model.send)

            LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 12) {
                ForEach(StreamingApp.allCases) { app in
                    Button {
                        UIImpactFeedbackGenerator(style: .light).impactOccurred()
                        model.launch(app)
                    } label: {
                        Text(app.title)
                            .font(.footnote.weight(.semibold))
                            .foregroundStyle(.primary)
                            .frame(maxWidth: .infinity, minHeight: 48)
                            .background(Capsule().fill(.blue))
                    }
                    .buttonStyle(PressScaleStyle())
                }
            }
        }
    }
}

// MARK: - D-pad

struct DPadView: View {
    let send: (RemoteCommand) -> Void
    private let diameter: CGFloat = 250

    var body: some View {
        ZStack {
            Circle()
                .fill(.blue)
                .shadow(color: .black.opacity(0.08), radius: 12, y: 6)

            arrow("chevron.up", .up, dx: 0, dy: -1)
            arrow("chevron.down", .down, dx: 0, dy: 1)
            arrow("chevron.left", .left, dx: -1, dy: 0)
            arrow("chevron.right", .right, dx: 1, dy: 0)

            Button {
                UIImpactFeedbackGenerator(style: .medium).impactOccurred()
                send(.select)
            } label: {
                Text("OK")
                    .font(.headline)
                    .foregroundStyle(.primary)
                    .frame(width: 100, height: 100)
                    .background(Circle().fill(Color(.blue)))
                    .overlay(Circle().strokeBorder(Color.black, lineWidth: 6))
            }
            .buttonStyle(PressScaleStyle())
            .accessibilityLabel("Select")
        }
        .frame(width: diameter, height: diameter)
    }

    private func arrow(_ symbol: String, _ command: RemoteCommand, dx: CGFloat, dy: CGFloat) -> some View {
        Button {
            UIImpactFeedbackGenerator(style: .light).impactOccurred()
            send(command)
        } label: {
            Image(systemName: symbol)
                .font(.title2.weight(.semibold))
                .foregroundStyle(.primary)
                .frame(width: 64, height: 64)
                .contentShape(Rectangle())
        }
        .buttonStyle(PressScaleStyle())
        .offset(x: dx * 88, y: dy * 88)
        .accessibilityLabel(command.rawValue.capitalized)
    }
}

// MARK: - Reusable pieces

struct RemoteButton: View {
    let symbol: String
    let command: RemoteCommand
    var size: CGFloat = 60
    var tint: Color = .primary
    let send: (RemoteCommand) -> Void

    var body: some View {
        Button {
            UIImpactFeedbackGenerator(style: .light).impactOccurred()
            send(command)
        } label: {
            Image(systemName: symbol)
                .font(.system(size: size * 0.4, weight: .semibold))
                .foregroundStyle(tint)
                .frame(width: size, height: size)
                .background(Circle().fill(.blue))
        }
        .buttonStyle(PressScaleStyle())
        .accessibilityLabel(command.rawValue)
    }
}

struct VolumePill: View {
    let send: (RemoteCommand) -> Void

    var body: some View {
        VStack(spacing: 0) {
            pillButton("plus", .volumeUp)
            pillButton("speaker.slash.fill", .mute)
            pillButton("minus", .volumeDown)
        }
        .background(Capsule().fill(.blue))
    }

    private func pillButton(_ symbol: String, _ command: RemoteCommand) -> some View {
        Button {
            UIImpactFeedbackGenerator(style: .light).impactOccurred()
            send(command)
        } label: {
            Image(systemName: symbol)
                .font(.title3.weight(.semibold))
                .foregroundStyle(.primary)
                .frame(width:60, height:60)
                .contentShape(Rectangle())
        }
        .buttonStyle(PressScaleStyle())
        .accessibilityLabel(command.rawValue)
    }
}

struct StatusPill: View {
    let state: RemoteViewModel.Connection

    var body: some View {
        HStack(spacing: 6) {
            Circle().fill(color).frame(width: 8, height: 8)
            Text(text).font(.caption).foregroundStyle(.secondary)
        }
    }

    private var color: Color {
        switch state {
        case .online: .green
        case .connecting: .orange
        case .bridgeOffline: .red
        case .tvOffline: .red
        
        }
    }

    private var text: String {
        switch state {
        case .online: "Connected"
        case .connecting: "Connecting…"
        case .bridgeOffline: "Home bridge offline"
        case .tvOffline: "TV is not responding"
        }
    }
}

struct PressScaleStyle: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .scaleEffect(configuration.isPressed ? 0.92 : 1)
            .opacity(configuration.isPressed ? 0.8 : 1)
            .animation(.easeOut(duration: 0.1), value: configuration.isPressed)
    }
}



struct Polygon: Shape {
    var sides: Int = 6

    func path(in rect: CGRect) -> Path {
        guard sides >= 3 else { return Path() }
        let center = CGPoint(x: rect.midX, y: rect.midY)
        let radius = min(rect.width, rect.height) / 2
        var path = Path()

        for i in 0..<sides {
            let angle = (Double(i) / Double(sides)) * 2 * .pi - .pi / 2
            let point = CGPoint(
                x: center.x + radius * CGFloat(cos(angle)),
                y: center.y + radius * CGFloat(sin(angle))
            )
            if i == 0 { path.move(to: point) } else { path.addLine(to: point) }
        }
        path.closeSubpath()
        return path
    }
}




















#Preview {
    RemoteView()
}
