import 'dart:io';

import 'package:flutter/services.dart';

/// Bridges Flutter UI to the native Android Floating Overlay Service
/// (TYPE_APPLICATION_OVERLAY) and iOS PiP/overlay compatibility channel.
class NativeOverlayService {
  static const MethodChannel _channel =
      MethodChannel('com.tareeblive.tareeb_live/overlay');

  static bool get supportsSystemOverlay => Platform.isAndroid;

  static Future<bool> hasOverlayPermission() async {
    try {
      final res = await _channel.invokeMethod<bool>('hasOverlayPermission');
      return res ?? false;
    } catch (_) {
      return false;
    }
  }

  static Future<void> requestOverlayPermission() async {
    try {
      await _channel.invokeMethod('requestOverlayPermission');
    } catch (_) {}
  }

  static Future<bool> showOverlay({
    required String arabic,
    String original = '',
  }) async {
    try {
      final res = await _channel.invokeMethod<bool>('showOverlay', {
        'arabic': arabic,
        'original': original,
      });
      return res ?? false;
    } catch (_) {
      return false;
    }
  }

  static Future<bool> updateOverlayText({
    required String arabic,
    String original = '',
  }) async {
    try {
      final res = await _channel.invokeMethod<bool>('updateOverlayText', {
        'arabic': arabic,
        'original': original,
      });
      return res ?? false;
    } catch (_) {
      return false;
    }
  }

  static Future<void> hideOverlay() async {
    try {
      await _channel.invokeMethod('hideOverlay');
    } catch (_) {}
  }

  static Future<bool> isOverlayRunning() async {
    try {
      final res = await _channel.invokeMethod<bool>('isOverlayRunning');
      return res ?? false;
    } catch (_) {
      return false;
    }
  }
}
