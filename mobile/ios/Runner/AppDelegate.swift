import Flutter
import UIKit

@main
@objc class AppDelegate: FlutterAppDelegate, FlutterImplicitEngineDelegate {
  override func application(
    _ application: UIApplication,
    didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?
  ) -> Bool {
    return super.application(application, didFinishLaunchingWithOptions: launchOptions)
  }

  func didInitializeImplicitFlutterEngine(_ engineBridge: FlutterImplicitEngineBridge) {
    GeneratedPluginRegistrant.register(with: engineBridge.pluginRegistry)

    let channel = FlutterMethodChannel(
      name: "com.tareeblive.tareeb_live/overlay",
      binaryMessenger: engineBridge.applicationRegistrar.messenger()
    )
    channel.setMethodCallHandler { call, result in
      switch call.method {
      case "hasOverlayPermission":
        // iOS uses in-app PiP / ReplayKit Broadcast rather than Android SYSTEM_ALERT_WINDOW
        result(true)
      case "requestOverlayPermission", "showOverlay", "updateOverlayText", "hideOverlay":
        result(true)
      case "isOverlayRunning":
        result(false)
      default:
        result(FlutterMethodNotImplemented)
      }
    }
  }
}
