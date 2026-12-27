// Dev-only entry point for UI work in Chrome, without Firebase.
// Run with: flutter run -t lib/main_ui_dev.dart -d chrome
// Any email and password logs in. Nothing is saved.

import 'package:flutter/material.dart';

import 'core/services/auth_service.dart';
import 'core/theme/app_colors.dart';
import 'main.dart';

class _OfflineAuthService implements AuthService {
  UserProfile _profile = const UserProfile(email: 'test@test.com', username: 'test', age: 30);

  @override
  Future<String> login({
    required String email,
    required String password,
    required bool rememberMe,
  }) async {
    _profile = UserProfile(email: email, username: email.split('@').first, age: _profile.age);
    return _profile.username;
  }

  @override
  Future<String> register({
    required String email,
    required String password,
    required String username,
    required int age,
  }) async {
    _profile = UserProfile(email: email, username: username, age: age);
    return username;
  }

  @override
  Future<void> sendPasswordReset(String email) async {}

  @override
  Future<UserProfile?> loadProfile() async => _profile;

  @override
  Future<void> updateProfile({required String username, required int age}) async {
    _profile = UserProfile(email: _profile.email, username: username, age: age);
  }

  @override
  Future<void> deleteAccount(String password) async {}

  @override
  Future<void> logout() async {}

  @override
  Future<String?> restoreSession() async => null;
}

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  AuthService.instance = _OfflineAuthService();
  await ThemeController.instance.load();
  runApp(const NeuroVoxApp());
}
