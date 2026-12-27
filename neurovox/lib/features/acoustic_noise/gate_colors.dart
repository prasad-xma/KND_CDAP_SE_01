// Component 1 - the palette shared by the gate screens
// (live_gate_check_screen.dart, guided_test_screen.dart).

import 'package:flutter/painting.dart';
import '../../core/theme/app_colors.dart';

abstract final class GateColors {
  static Color get bg => AppColors.bg;
  static Color get surface => AppColors.surface;
  static Color get surfaceRaised => AppColors.surfaceRaised;
  static Color get stroke => AppColors.stroke;
  static Color get accent => AppColors.accent;
  static Color get accentDim => AppColors.accentDim;
  static Color get onAccent => AppColors.onAccent;
  static Color get warn => AppColors.warn;
  static Color get danger => AppColors.danger;
  static Color get textPrimary => AppColors.textPrimary;
  static Color get textSecondary => AppColors.textSecondary;
  static Color get textFaint => AppColors.textFaint;
}
