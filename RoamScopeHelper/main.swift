import Cocoa
import CoreLocation
import CoreWLAN
import Network
import Darwin

final class AppDelegate: NSObject, NSApplicationDelegate, CLLocationManagerDelegate {
    private let manager = CLLocationManager()
    private var window: NSWindow!
    private var output: NSTextView!
    private var listener: NWListener?
    private var parentTimer: Timer?
    private var port: UInt16 = 18763
    private var token: String?
    private var parentPID: Int32?

    private func readArguments() {
        let args = CommandLine.arguments
        func value(_ key: String) -> String? {
            guard let index = args.firstIndex(of: key), index + 1 < args.count else { return nil }
            return args[index + 1]
        }
        if let p = value("--port").flatMap(UInt16.init), p > 0,
           let t = value("--token"), !t.isEmpty,
           let pid = value("--parent").flatMap(Int32.init), pid > 1 {
            port = p; token = t; parentPID = pid
        }
    }

    func applicationDidFinishLaunching(_ notification: Notification) {
        readArguments()
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 660, height: 370), styleMask: [.titled, .closable, .miniaturizable], backing: .buffered, defer: false)
        window.title = "RoamScope Wi-Fi Access"
        window.center()
        let stack = NSStackView()
        stack.orientation = .vertical
        stack.spacing = 12
        stack.edgeInsets = NSEdgeInsets(top: 18, left: 18, bottom: 18, right: 18)
        let button = NSButton(title: "Request Location Access", target: self, action: #selector(requestPermission))
        let refresh = NSButton(title: "Read Wi-Fi", target: self, action: #selector(readWiFi))
        output = NSTextView()
        output.isEditable = false
        output.font = NSFont.monospacedSystemFont(ofSize: 13, weight: .regular)
        let scroll = NSScrollView()
        scroll.documentView = output
        scroll.hasVerticalScroller = true
        stack.addArrangedSubview(button)
        stack.addArrangedSubview(refresh)
        stack.addArrangedSubview(scroll)
        scroll.heightAnchor.constraint(greaterThanOrEqualToConstant: 240).isActive = true
        window.contentView = stack
        manager.delegate = self
        window.makeKeyAndOrderFront(nil)
        NSApp.activate(ignoringOtherApps: true)
        append("Initial location authorization: \(manager.authorizationStatus.rawValue) (0=not determined, 1=restricted, 2=denied, 3=authorized on macOS)")
        readWiFi()
        startLocalServer()
        if let pid = parentPID {
            parentTimer = Timer.scheduledTimer(withTimeInterval: 2, repeats: true) { _ in
                if kill(pid, 0) != 0 && errno == ESRCH { NSApp.terminate(nil) }
            }
        }
    }
    private func append(_ s: String) { output.string += s + "\n" }
    @objc private func requestPermission() {
        append("Requesting location authorization...")
        manager.requestWhenInUseAuthorization()
    }
    func locationManagerDidChangeAuthorization(_ manager: CLLocationManager) {
        append("Location authorization: \(manager.authorizationStatus.rawValue)")
        readWiFi()
    }
    private func currentWiFiPayload() -> [String: Any] {
        precondition(Thread.isMainThread)
        let status = manager.authorizationStatus
        let interfaces = CWWiFiClient.shared().interfaces() ?? []
        let associated = interfaces.filter { !($0.bssid() ?? "").isEmpty }
        let authorized = status == .authorizedAlways || status == .authorizedWhenInUse
        let iface = associated.count == 1 ? associated.first : nil
        let ssid = iface?.ssid() ?? ""
        let bssid = iface?.bssid() ?? ""
        let connected = iface != nil && !ssid.isEmpty && !bssid.isEmpty
        let powerUnavailable = !interfaces.isEmpty && interfaces.allSatisfy { !$0.powerOn() }
        // powerOn() also returns false on error; this is not proof of disconnect.
        let channel = iface?.wlanChannel()
        let band = bandName(channel)
        let widths = [1: 20, 2: 40, 3: 80, 4: 160]
        let width = channel.flatMap { widths[Int($0.channelWidth.rawValue)] } ?? 0
        let diagnostic: String = associated.count > 1 ? "Multiple connected Wi-Fi interfaces; use one."
            : !authorized ? "Location access required. Use Request Location Access in the helper."
            : connected ? "CoreWLAN connected" : powerUnavailable ? "Wi-Fi off or unreadable" : "Association unavailable"
        var result: [String: Any] = [
            "bundle_id": Bundle.main.bundleIdentifier ?? "",
            "authorization_status": status.rawValue,
            "authorized": authorized,
            "interface": iface?.interfaceName ?? "",
            "ssid": ssid, "bssid": bssid,
            "association_state": connected && authorized ? "connected" : "unknown",
            "diagnostic": diagnostic,
            "rssi": iface?.rssiValue() ?? 0,
            "noise": iface?.noiseMeasurement() ?? 0,
            "channel": channel?.channelNumber ?? 0,
            "band": band, "width_mhz": width,
            "channel_band": channel.map { String(describing: $0.channelBand) } ?? "",
            "channel_width": channel.map { String(describing: $0.channelWidth) } ?? "",
            "phy": iface.map { String(describing: $0.activePHYMode()) } ?? "",
            "tx_mbps": iface?.transmitRate() ?? 0
        ]
        if !authorized {
            result["bssid"] = ""; result["ssid"] = ""
        } else if iface != nil && (iface?.bssid() != bssid || iface?.ssid() != ssid) {
            result["association_state"] = "unknown"
            result["bssid"] = ""; result["ssid"] = ""
            result["diagnostic"] = "Association changed during sampling; retrying."
        }
        return result
    }

    private func bandName(_ channel: CWChannel?) -> String {
        guard let band = channel?.channelBand else { return "" }
        switch band {
        case .band2GHz: return "2.4"
        case .band5GHz: return "5"
        default:
            if #available(macOS 13.0, *), band == .band6GHz { return "6" }
            return ""
        }
    }

    private func scanPayload() -> [String: Any] {
        let payload = currentWiFiPayload()
        let interfaces = CWWiFiClient.shared().interfaces() ?? []
        guard payload["association_state"] as? String == "connected",
              let name = payload["interface"] as? String,
              let iface = interfaces.first(where: { $0.interfaceName == name }) else {
            return ["bundle_id": Bundle.main.bundleIdentifier ?? "", "neighbors": []]
        }
        let neighbors: [[String: Any]] = (iface.cachedScanResults() ?? []).compactMap { network in
            guard let bssid = network.bssid, !bssid.isEmpty else { return nil }
            return ["ssid": network.ssid ?? "", "bssid": bssid, "rssi": network.rssiValue,
                    "channel": network.wlanChannel?.channelNumber ?? 0, "band": bandName(network.wlanChannel)]
        }
        return ["bundle_id": Bundle.main.bundleIdentifier ?? "", "neighbors": Array(neighbors.prefix(256))]
    }

    // TCP may split HTTP headers; read to the end of headers with a fixed size bound.
    private func receiveHeaders(_ connection: NWConnection, _ buffer: Data = Data(),
                                _ complete: @escaping (String) -> Void) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 4096) { [weak self] bytes, _, finished, error in
            let data = buffer + (bytes ?? Data())
            guard data.count <= 16384, error == nil else { connection.cancel(); return }
            if let request = String(data: data, encoding: .utf8), request.contains("\r\n\r\n") {
                complete(request)
            } else if !finished, let self = self {
                self.receiveHeaders(connection, data, complete)
            } else { connection.cancel() }
        }
    }
    private func startLocalServer() {
        do {
            let params = NWParameters.tcp
            params.requiredLocalEndpoint = .hostPort(host: .ipv4(.loopback), port: NWEndpoint.Port(rawValue: port)!)
            let server = try NWListener(using: params, on: NWEndpoint.Port(rawValue: port)!)
            server.newConnectionHandler = { [weak self] connection in
                connection.start(queue: .main)
                self?.receiveHeaders(connection) { [weak self] request in
                    DispatchQueue.main.async {
                        guard let self = self else { connection.cancel(); return }
                        let lines = request.components(separatedBy: "\r\n")
                        let authorized = self.token.map { token in
                            lines.contains { line in
                                let fields = line.split(separator: ":", maxSplits: 1)
                                return fields.count == 2 && fields[0].lowercased() == "authorization"
                                    && fields[1].trimmingCharacters(in: .whitespaces) == "Bearer " + token
                            }
                        } ?? true
                        guard authorized else {
                            connection.send(content: Data("HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".utf8),
                                            completion: .contentProcessed { _ in connection.cancel() })
                            return
                        }
                        let shutdown = self.token != nil && (lines.first ?? "").hasPrefix("GET /shutdown ")
                        let scanning = self.token != nil && (lines.first ?? "").hasPrefix("GET /scan ")
                        let payload: [String: Any] = shutdown ? ["bundle_id": Bundle.main.bundleIdentifier ?? ""] : scanning ? self.scanPayload() : self.currentWiFiPayload()
                        let data = (try? JSONSerialization.data(withJSONObject: payload)) ?? Data("{}".utf8)
                        let header = "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: \(data.count)\r\nConnection: close\r\n\r\n"
                        connection.send(content: Data(header.utf8) + data, completion: .contentProcessed { _ in
                            connection.cancel()
                            if shutdown { DispatchQueue.main.async { NSApp.terminate(nil) } }
                        })
                    }
                }
            }
            server.stateUpdateHandler = { [weak self] state in
                if case .failed(let error) = state { self?.append("Local service failed: \(error)") }
            }
            server.start(queue: .main)
            listener = server
            append("RoamScope local bridge active. Keep this helper open during surveys.")
        } catch { append("Local bridge unavailable: \(error)") }
    }
    @objc private func readWiFi() {
        let interfaces = CWWiFiClient.shared().interfaces() ?? []
        if interfaces.isEmpty { append("No CoreWLAN interfaces returned") }
        for iface in interfaces {
            append("Interface: \(iface.interfaceName ?? "UNAVAILABLE")")
            append("SSID: \(iface.ssid() ?? "UNAVAILABLE")")
            append("BSSID: \(iface.bssid() ?? "UNAVAILABLE")")
            append("RSSI: \(iface.rssiValue()) dBm; Noise: \(iface.noiseMeasurement()) dBm")
            append("Channel: \(iface.wlanChannel()?.channelNumber ?? 0); Tx: \(iface.transmitRate()) Mbps")
        }
        append("---")
    }
}
let app = NSApplication.shared
app.setActivationPolicy(.regular)
let delegate = AppDelegate()
app.delegate = delegate
app.run()
