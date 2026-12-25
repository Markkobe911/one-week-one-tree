// 桌面小窗：一个透明、没有边框、浮在最上层的窗口，里面装的就是那棵树的网页。
import Cocoa
import WebKit
let env = ProcessInfo.processInfo.environment
let base = "http://127.0.0.1:\(env["TREE_PORT"] ?? "8807")/?k=\(env["TREE_KEY"] ?? "")"
final class Win: NSWindow { override var canBecomeKey: Bool { true } }
final class Web: WKWebView {
  var from: NSPoint?, origin = NSPoint.zero
  override func acceptsFirstMouse(for e: NSEvent?) -> Bool { true }
  override func mouseDown(with e: NSEvent) { from = NSEvent.mouseLocation; origin = window!.frame.origin; super.mouseDown(with: e) }
  override func mouseDragged(with e: NSEvent) {
    guard let f = from else { return }
    let p = NSEvent.mouseLocation
    if abs(p.x - f.x) + abs(p.y - f.y) > 3 { window!.setFrameOrigin(NSPoint(x: origin.x + p.x - f.x, y: origin.y + p.y - f.y)) }
  }
  override func willOpenMenu(_ m: NSMenu, with e: NSEvent) {
    m.removeAllItems()
    for (t, s) in [("打开大页面（手机扫码也在里面）", #selector(App.big)), ("打开一周工作台", #selector(App.bench)), ("放大一点", #selector(App.up)), ("缩小一点", #selector(App.down)), ("收起桌面上的树", #selector(App.quit))] {
      let i = NSMenuItem(title: t, action: s, keyEquivalent: ""); i.target = app; m.addItem(i)
    }
  }
}
final class App: NSObject, NSApplicationDelegate, WKScriptMessageHandler, WKNavigationDelegate {
  var win: Win!, web: Web!, top: CGFloat = 0.5, side: CGFloat = 0.2
  func applicationDidFinishLaunching(_ n: Notification) {
    let s = NSScreen.main!.visibleFrame, w: CGFloat = 300, h: CGFloat = 400
    win = Win(contentRect: NSRect(x: s.maxX - w - 24, y: s.minY + 8, width: w, height: h), styleMask: .borderless, backing: .buffered, defer: false)
    win.isOpaque = false; win.backgroundColor = .clear; win.hasShadow = false; win.level = .floating
    win.collectionBehavior = [.canJoinAllSpaces, .stationary]; win.title = "桌面上的树"
    let c = WKWebViewConfiguration(); c.userContentController.add(self, name: "desk")
    web = Web(frame: NSRect(x: 0, y: 0, width: w, height: h), configuration: c)
    web.setValue(false, forKey: "drawsBackground"); web.autoresizingMask = [.width, .height]; web.navigationDelegate = self
    win.contentView = web; load(); win.orderFrontRegardless()
    // 鼠标在树外面的空白处时，点击直接穿过去，不挡后面的东西
    let t = Timer(timeInterval: 0.08, repeats: true) { _ in
      if NSEvent.pressedMouseButtons != 0 { return }
      let p = NSEvent.mouseLocation, f = self.win.frame, x = (p.x - f.minX) / f.width, y = (f.maxY - p.y) / f.height
      let tree = x > self.side && x < 1 - self.side && y > self.top && y < 1, buttons = x > 0.03 && x < 0.97 && y > 0.87 && y < 1
      self.win.ignoresMouseEvents = !(tree || buttons)
    }
    RunLoop.main.add(t, forMode: .common)
  }
  func load() { web.load(URLRequest(url: URL(string: base + "&desk=1")!)) }
  func webView(_ w: WKWebView, didFailProvisionalNavigation n: WKNavigation!, withError e: Error) { DispatchQueue.main.asyncAfter(deadline: .now() + 1) { self.load() } }
  func webViewWebContentProcessDidTerminate(_ w: WKWebView) { load() }
  func userContentController(_ u: WKUserContentController, didReceive m: WKScriptMessage) {
    guard let d = m.body as? [String: Any] else { return }
    if let t = d["top"] as? Double { top = t }; if let s = d["side"] as? Double { side = s }
    if d["open"] != nil { NSApp.activate(ignoringOtherApps: true); win.makeKeyAndOrderFront(nil) }  // 打开清单时接上键盘
  }
  @objc func big() { NSWorkspace.shared.open(URL(string: base)!) }
  @objc func bench() { NSWorkspace.shared.open(URL(string: base.replacingOccurrences(of: "/?k=", with: "/bench/?k="))!) }
  func zoom(_ k: CGFloat) { let f = win.frame, w = min(640, max(200, f.width * k)), h = w * 4 / 3; win.setFrame(NSRect(x: f.maxX - w, y: f.minY, width: w, height: h), display: true) }
  @objc func up() { zoom(1.2) }
  @objc func down() { zoom(1 / 1.2) }
  @objc func quit() { NSApp.terminate(nil) }
}
let app = App()
NSApplication.shared.setActivationPolicy(.accessory)
NSApplication.shared.delegate = app
NSApplication.shared.run()
