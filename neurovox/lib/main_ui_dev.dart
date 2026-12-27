// Dev-only entry point for UI work in Chrome, without Firebase.
// Run with: flutter run -t lib/main_ui_dev.dart -d chrome
// Any email and password logs in. Nothing is saved.

import 'package:flutter/material.dart';

import 'core/services/auth_service.dart';
import 'main.dart';

class _OfflineAuthService implements AuthService {
  @override
  Future<String> login({
    required String email,
    required String password,
    required bool rememberMe,
  }) async =>
      email.split('@').first;

  @override
  Future<String> register({
    required String email,
    required String password,
    required String username,
    required int age,
  }) async =>
      username;

  @override
  Future<void> sendPasswordReset(String email) async {}

  @override
  Future<void> logout() async {}

  @override
  Future<String?> restoreSession() async => null;
}

void main() {
  AuthService.instance = _OfflineAuthService();
  runApp(const NeuroVoxApp());
}
