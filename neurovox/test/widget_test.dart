import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:neurovox/core/services/auth_service.dart';
import 'package:neurovox/main.dart';
import 'package:neurovox/screens/auth/login_screen.dart';

class FakeAuthService implements AuthService {
  String? lastEmail;
  bool failLogin = false;

  @override
  Future<String> login({
    required String email,
    required String password,
    required bool rememberMe,
  }) async {
    lastEmail = email;
    if (failLogin) throw const AuthError('authInvalidCredentials');
    return 'Alex';
  }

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
  Future<UserProfile?> loadProfile() async =>
      const UserProfile(email: 'alex@example.com', username: 'Alex', age: 30);

  @override
  Future<void> updateProfile({required String username, required int age}) async {}

  @override
  Future<void> deleteAccount(String password) async {}

  @override
  Future<void> logout() async {}

  @override
  Future<String?> restoreSession() async => null;
}

void main() {
  late FakeAuthService fakeAuth;

  setUp(() {
    fakeAuth = FakeAuthService();
    AuthService.instance = fakeAuth;
  });

  testWidgets('NeuroVox splash screen loads smoke test', (WidgetTester tester) async {
    await tester.pumpWidget(const NeuroVoxApp());

    expect(find.text('NeuroVox'), findsOneWidget);
    expect(find.text("AI-Powered Parkinson's Voice Biomarkers"), findsOneWidget);
    expect(find.text('Get Started'), findsOneWidget);
  });

  testWidgets('login opens the home screen with bottom navigation', (WidgetTester tester) async {
    await tester.pumpWidget(const MaterialApp(home: LoginScreen()));

    await tester.enterText(find.byType(TextFormField).at(0), 'alex@example.com');
    await tester.enterText(find.byType(TextFormField).at(1), 'password');
    await tester.ensureVisible(find.widgetWithText(ElevatedButton, 'Sign In'));
    await tester.tap(find.widgetWithText(ElevatedButton, 'Sign In'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    expect(fakeAuth.lastEmail, 'alex@example.com');
    expect(find.textContaining('Hello, Alex'), findsOneWidget);
    expect(find.text('Home'), findsOneWidget);

    await tester.tap(find.byIcon(Icons.record_voice_over_outlined));
    await tester.pump(const Duration(milliseconds: 400));
    expect(find.text('Phonation'), findsOneWidget);

    await tester.tap(find.byIcon(Icons.settings_voice_outlined));
    await tester.pump(const Duration(milliseconds: 400));
    expect(find.text('Motor'), findsOneWidget);

    await tester.tap(find.byIcon(Icons.analytics_outlined));
    await tester.pump(const Duration(milliseconds: 400));
    expect(find.text('Reports'), findsOneWidget);
  });

  testWidgets('login rejects an invalid email before calling Firebase', (WidgetTester tester) async {
    await tester.pumpWidget(const MaterialApp(home: LoginScreen()));

    await tester.enterText(find.byType(TextFormField).at(0), 'not-an-email');
    await tester.enterText(find.byType(TextFormField).at(1), 'password');
    await tester.ensureVisible(find.widgetWithText(ElevatedButton, 'Sign In'));
    await tester.tap(find.widgetWithText(ElevatedButton, 'Sign In'));
    await tester.pump();

    expect(fakeAuth.lastEmail, isNull);
    expect(find.text('Please enter a valid email address'), findsOneWidget);
  });

  testWidgets('wrong password shows an error and stays on login', (WidgetTester tester) async {
    fakeAuth.failLogin = true;
    await tester.pumpWidget(const MaterialApp(home: LoginScreen()));

    await tester.enterText(find.byType(TextFormField).at(0), 'alex@example.com');
    await tester.enterText(find.byType(TextFormField).at(1), 'wrong');
    await tester.ensureVisible(find.widgetWithText(ElevatedButton, 'Sign In'));
    await tester.tap(find.widgetWithText(ElevatedButton, 'Sign In'));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 100));

    expect(find.text('Incorrect email or password'), findsOneWidget);
    expect(find.text('Welcome Back!'), findsOneWidget);
  });
}
