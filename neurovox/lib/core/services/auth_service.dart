import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:shared_preferences/shared_preferences.dart';

class AuthError implements Exception {
  final String key;
  const AuthError(this.key);

  @override
  String toString() => 'AuthError($key)';
}

class UserProfile {
  final String email;
  final String username;
  final int? age;

  const UserProfile({required this.email, required this.username, this.age});
}

abstract class AuthService {
  static AuthService instance = FirebaseAuthService();

  Future<String> register({
    required String email,
    required String password,
    required String username,
    required int age,
  });

  Future<String> login({
    required String email,
    required String password,
    required bool rememberMe,
  });

  Future<void> sendPasswordReset(String email);

  Future<UserProfile?> loadProfile();

  Future<void> updateProfile({required String username, required int age});

  Future<void> deleteAccount(String password);

  Future<void> logout();

  Future<String?> restoreSession();
}

class FirebaseAuthService implements AuthService {
  static const String _rememberMeKey = 'remember_me';

  FirebaseAuth get _auth => FirebaseAuth.instance;
  FirebaseFirestore get _db => FirebaseFirestore.instance;

  @override
  Future<String> register({
    required String email,
    required String password,
    required String username,
    required int age,
  }) async {
    try {
      final cred = await _auth.createUserWithEmailAndPassword(
        email: email,
        password: password,
      );
      final user = cred.user!;
      await user.updateDisplayName(username);
      await _db.collection('users').doc(user.uid).set({
        'username': username,
        'age': age,
        'createdAt': FieldValue.serverTimestamp(),
      });
      await _setRememberMe(true);
      return username;
    } on FirebaseAuthException catch (e) {
      throw AuthError(_keyFor(e.code));
    } on FirebaseException {
      throw const AuthError('authUnknownError');
    }
  }

  @override
  Future<String> login({
    required String email,
    required String password,
    required bool rememberMe,
  }) async {
    try {
      final cred = await _auth.signInWithEmailAndPassword(
        email: email,
        password: password,
      );
      await _setRememberMe(rememberMe);
      return _usernameOf(cred.user!);
    } on FirebaseAuthException catch (e) {
      throw AuthError(_keyFor(e.code));
    }
  }

  @override
  Future<void> sendPasswordReset(String email) async {
    try {
      await _auth.sendPasswordResetEmail(email: email);
    } on FirebaseAuthException catch (e) {
      if (e.code == 'user-not-found') return;
      throw AuthError(_keyFor(e.code));
    }
  }

  @override
  Future<UserProfile?> loadProfile() async {
    final user = _auth.currentUser;
    if (user == null) return null;
    int? age;
    String username = _usernameOf(user);
    try {
      final doc = await _db.collection('users').doc(user.uid).get();
      final data = doc.data();
      if (data != null) {
        username = (data['username'] as String?) ?? username;
        age = (data['age'] as num?)?.toInt();
      }
    } on FirebaseException {
      // offline: fall back to what Firebase Auth has
    }
    return UserProfile(email: user.email ?? '', username: username, age: age);
  }

  @override
  Future<void> updateProfile({required String username, required int age}) async {
    final user = _auth.currentUser;
    if (user == null) throw const AuthError('authUnknownError');
    try {
      await user.updateDisplayName(username);
      await _db.collection('users').doc(user.uid).set(
        {'username': username, 'age': age},
        SetOptions(merge: true),
      );
    } on FirebaseAuthException catch (e) {
      throw AuthError(_keyFor(e.code));
    } on FirebaseException {
      throw const AuthError('authUnknownError');
    }
  }

  @override
  Future<void> deleteAccount(String password) async {
    final user = _auth.currentUser;
    if (user == null || user.email == null) throw const AuthError('authUnknownError');
    try {
      await user.reauthenticateWithCredential(
        EmailAuthProvider.credential(email: user.email!, password: password),
      );
      await _db.collection('users').doc(user.uid).delete();
      await user.delete();
      await _setRememberMe(false);
    } on FirebaseAuthException catch (e) {
      if (e.code == 'wrong-password' || e.code == 'invalid-credential') {
        throw const AuthError('authWrongPassword');
      }
      throw AuthError(_keyFor(e.code));
    } on FirebaseException {
      throw const AuthError('authUnknownError');
    }
  }

  @override
  Future<void> logout() async {
    await _auth.signOut();
    await _setRememberMe(false);
  }

  @override
  Future<String?> restoreSession() async {
    final user = _auth.currentUser;
    if (user == null) return null;
    final prefs = await SharedPreferences.getInstance();
    if (!(prefs.getBool(_rememberMeKey) ?? false)) {
      await _auth.signOut();
      return null;
    }
    return _usernameOf(user);
  }

  Future<void> _setRememberMe(bool value) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_rememberMeKey, value);
  }

  String _usernameOf(User user) {
    final name = user.displayName;
    if (name != null && name.trim().isNotEmpty) return name;
    return user.email?.split('@').first ?? '';
  }

  static String _keyFor(String code) {
    switch (code) {
      case 'invalid-credential':
      case 'wrong-password':
      case 'user-not-found':
      case 'invalid-email':
        return 'authInvalidCredentials';
      case 'email-already-in-use':
        return 'authEmailInUse';
      case 'weak-password':
        return 'authWeakPassword';
      case 'user-disabled':
        return 'authUserDisabled';
      case 'too-many-requests':
        return 'authTooManyRequests';
      case 'network-request-failed':
        return 'authNetworkError';
      default:
        return 'authUnknownError';
    }
  }
}
