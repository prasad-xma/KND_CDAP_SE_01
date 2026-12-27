import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';
import 'core/services/auth_service.dart';
import 'core/theme/app_colors.dart';
import 'screens/home_screen.dart';
import 'screens/splash_screen.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Firebase.initializeApp();
  await ThemeController.instance.load();
  final String? userName = await AuthService.instance.restoreSession();
  runApp(NeuroVoxApp(
    home: userName == null ? const SplashScreen() : HomeScreen(userName: userName),
  ));
}

class NeuroVoxApp extends StatelessWidget {
  final Widget home;

  const NeuroVoxApp({super.key, this.home = const SplashScreen()});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'NeuroVox',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(
          seedColor: const Color(0xFF0C9388),
          primary: const Color(0xFF0C9388),
          surface: const Color(0xFFD6ECE6),
        ),
        useMaterial3: true,
      ),
      home: home,
    );
  }
}
