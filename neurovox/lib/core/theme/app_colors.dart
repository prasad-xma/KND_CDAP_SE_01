import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../i18n/language_controller.dart';

class AppPalette {
  final bool isDark;
  final Color bg;
  final Color surface;
  final Color surfaceRaised;
  final Color stroke;
  final Color accent;
  final Color accentDim;
  final Color onAccent;
  final Color warn;
  final Color danger;
  final Color textPrimary;
  final Color textSecondary;
  final Color textFaint;

  const AppPalette({
    required this.isDark,
    required this.bg,
    required this.surface,
    required this.surfaceRaised,
    required this.stroke,
    required this.accent,
    required this.accentDim,
    required this.onAccent,
    required this.warn,
    required this.danger,
    required this.textPrimary,
    required this.textSecondary,
    required this.textFaint,
  });

  static const AppPalette dark = AppPalette(
    isDark: true,
    bg: Color(0xFF0A0E14),
    surface: Color(0xFF131A24),
    surfaceRaised: Color(0xFF1A2330),
    stroke: Color(0xFF232E3D),
    accent: Color(0xFF22E6C9),
    accentDim: Color(0xFF0C9388),
    onAccent: Color(0xFF071210),
    warn: Color(0xFFFFB24B),
    danger: Color(0xFFFF6B6B),
    textPrimary: Color(0xFFEFF4F8),
    textSecondary: Color(0xFF8C9AAE),
    textFaint: Color(0xFF5B6778),
  );

  static const AppPalette light = AppPalette(
    isDark: false,
    bg: Color(0xFFF3F7F6),
    surface: Color(0xFFFFFFFF),
    surfaceRaised: Color(0xFFFFFFFF),
    stroke: Color(0xFFDCE4E2),
    accent: Color(0xFF0C9388),
    accentDim: Color(0xFF0A7A71),
    onAccent: Color(0xFFFFFFFF),
    warn: Color(0xFFC77700),
    danger: Color(0xFFD64545),
    textPrimary: Color(0xFF13201E),
    textSecondary: Color(0xFF55636F),
    textFaint: Color(0xFF8995A1),
  );
}

class ThemeController extends ChangeNotifier {
  ThemeController._internal();
  static final ThemeController instance = ThemeController._internal();

  static const String _key = 'dark_mode';

  bool _isDark = true;

  bool get isDark => _isDark;
  AppPalette get palette => _isDark ? AppPalette.dark : AppPalette.light;

  Future<void> load() async {
    final prefs = await SharedPreferences.getInstance();
    _isDark = prefs.getBool(_key) ?? true;
  }

  Future<void> setDark(bool value) async {
    if (_isDark == value) return;
    _isDark = value;
    notifyListeners();
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_key, value);
  }
}

abstract final class AppColors {
  static AppPalette get _p => ThemeController.instance.palette;

  static Color get bg => _p.bg;
  static Color get surface => _p.surface;
  static Color get surfaceRaised => _p.surfaceRaised;
  static Color get stroke => _p.stroke;
  static Color get accent => _p.accent;
  static Color get accentDim => _p.accentDim;
  static Color get onAccent => _p.onAccent;
  static Color get warn => _p.warn;
  static Color get danger => _p.danger;
  static Color get textPrimary => _p.textPrimary;
  static Color get textSecondary => _p.textSecondary;
  static Color get textFaint => _p.textFaint;

  static SystemUiOverlayStyle get statusBar => _p.isDark
      ? const SystemUiOverlayStyle(
          statusBarColor: Colors.transparent,
          statusBarIconBrightness: Brightness.light,
          statusBarBrightness: Brightness.dark,
        )
      : const SystemUiOverlayStyle(
          statusBarColor: Colors.transparent,
          statusBarIconBrightness: Brightness.dark,
          statusBarBrightness: Brightness.light,
        );
}

final Listenable appSettings = Listenable.merge([
  LanguageController.instance,
  ThemeController.instance,
]);
