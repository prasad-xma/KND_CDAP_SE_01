import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import '../core/i18n/language_controller.dart';
import '../core/services/auth_service.dart';
import '../core/theme/app_colors.dart';
import 'auth/login_screen.dart';
import 'edit_profile_screen.dart';
import 'info_screens.dart';

class SettingsScreen extends StatefulWidget {
  final String userName;
  final ValueChanged<String>? onNameChanged;

  const SettingsScreen({super.key, required this.userName, this.onNameChanged});

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  UserProfile? _profile;

  @override
  void initState() {
    super.initState();
    _loadProfile();
  }

  Future<void> _loadProfile() async {
    try {
      final profile = await AuthService.instance.loadProfile();
      if (mounted) setState(() => _profile = profile);
    } catch (_) {
      // keep showing the name we already have
    }
  }

  void _showMessage(String text, {bool error = false}) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(text),
        backgroundColor: error ? AppColors.danger : AppColors.accentDim,
        behavior: SnackBarBehavior.floating,
      ),
    );
  }

  void _goToLogin() {
    Navigator.of(context).pushAndRemoveUntil(
      MaterialPageRoute(builder: (_) => const LoginScreen()),
      (route) => false,
    );
  }

  Future<void> _editProfile() async {
    final profile = _profile;
    if (profile == null) return;
    final UserProfile? updated = await Navigator.of(context).push<UserProfile>(
      MaterialPageRoute(builder: (_) => EditProfileScreen(profile: profile)),
    );
    if (updated == null || !mounted) return;
    setState(() => _profile = updated);
    widget.onNameChanged?.call(updated.username);
  }

  Future<void> _changePassword() async {
    final String email = _profile?.email ?? '';
    if (email.isEmpty) return;
    final bool? confirmed = await _confirm(
      title: tr('changePassword'),
      message: '${tr('changePasswordMessage')}\n\n$email',
      action: tr('sendButton'),
    );
    if (confirmed != true) return;
    try {
      await AuthService.instance.sendPasswordReset(email);
      if (mounted) _showMessage(tr('changePasswordSent'));
    } on AuthError catch (e) {
      if (mounted) _showMessage(tr(e.key), error: true);
    } catch (_) {
      if (mounted) _showMessage(tr('authUnknownError'), error: true);
    }
  }

  Future<void> _deleteAccount() async {
    final TextEditingController passwordController = TextEditingController();
    final String? password = await showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        backgroundColor: AppColors.surfaceRaised,
        title: Text(tr('deleteAccount'), style: TextStyle(color: AppColors.danger)),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(tr('deleteAccountMessage'), style: TextStyle(color: AppColors.textSecondary)),
            const SizedBox(height: 14),
            TextField(
              controller: passwordController,
              obscureText: true,
              autofocus: true,
              style: TextStyle(color: AppColors.textPrimary),
              decoration: InputDecoration(
                labelText: tr('passwordLabel'),
                labelStyle: TextStyle(color: AppColors.textSecondary),
              ),
            ),
          ],
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(),
            child: Text(tr('cancelButton'), style: TextStyle(color: AppColors.textSecondary)),
          ),
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(passwordController.text),
            child: Text(tr('deleteButton'), style: TextStyle(color: AppColors.danger)),
          ),
        ],
      ),
    );
    passwordController.dispose();
    if (password == null || password.isEmpty) return;
    try {
      await AuthService.instance.deleteAccount(password);
      if (!mounted) return;
      _showMessage(tr('accountDeleted'));
      _goToLogin();
    } on AuthError catch (e) {
      if (mounted) _showMessage(tr(e.key), error: true);
    } catch (_) {
      if (mounted) _showMessage(tr('authUnknownError'), error: true);
    }
  }

  Future<void> _logout() async {
    final bool? confirmed = await _confirm(
      title: tr('logoutTitle'),
      message: tr('logoutMessage'),
      action: tr('logoutButton'),
    );
    if (confirmed != true) return;
    await AuthService.instance.logout();
    if (mounted) _goToLogin();
  }

  Future<bool?> _confirm({required String title, required String message, required String action}) {
    return showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        backgroundColor: AppColors.surfaceRaised,
        title: Text(title, style: TextStyle(color: AppColors.textPrimary)),
        content: Text(message, style: TextStyle(color: AppColors.textSecondary)),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: Text(tr('cancelButton'), style: TextStyle(color: AppColors.textSecondary)),
          ),
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: Text(action, style: TextStyle(color: AppColors.accent)),
          ),
        ],
      ),
    );
  }

  void _open(Widget page) {
    Navigator.of(context).push(MaterialPageRoute(builder: (_) => page));
  }

  Widget _sectionTitle(String text) {
    return Padding(
      padding: const EdgeInsets.only(left: 4, bottom: 10, top: 22),
      child: Text(
        text.toUpperCase(),
        style: TextStyle(
          fontSize: 12,
          fontWeight: FontWeight.w700,
          color: AppColors.textSecondary,
          letterSpacing: 0.8,
        ),
      ),
    );
  }

  Widget _card(List<Widget> tiles) {
    final List<Widget> children = [];
    for (int i = 0; i < tiles.length; i++) {
      if (i > 0) children.add(Divider(height: 1, color: AppColors.stroke));
      children.add(tiles[i]);
    }
    return Container(
      decoration: BoxDecoration(
        color: AppColors.surfaceRaised,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: AppColors.stroke),
      ),
      child: Column(children: children),
    );
  }

  Widget _linkTile(IconData icon, String label, VoidCallback onTap, {Color? color}) {
    final Color c = color ?? AppColors.textPrimary;
    return ListTile(
      onTap: onTap,
      leading: Icon(icon, color: color ?? AppColors.textSecondary),
      title: Text(label, style: TextStyle(color: c, fontWeight: FontWeight.w600)),
      trailing: Icon(Icons.chevron_right_rounded, color: AppColors.textFaint),
    );
  }

  Widget _choiceTile(String label, bool selected, VoidCallback onTap, {IconData? icon}) {
    return ListTile(
      onTap: onTap,
      leading: icon == null ? null : Icon(icon, color: selected ? AppColors.accent : AppColors.textSecondary),
      title: Text(
        label,
        style: TextStyle(
          color: selected ? AppColors.accent : AppColors.textPrimary,
          fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
        ),
      ),
      trailing: selected
          ? Icon(Icons.check_circle_rounded, color: AppColors.accent)
          : Icon(Icons.circle_outlined, color: AppColors.stroke),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: appSettings,
      builder: (context, _) {
        final AppLanguage lang = LanguageController.instance.language;
        final bool dark = ThemeController.instance.isDark;
        final String name = _profile?.username ?? widget.userName;
        final String email = _profile?.email ?? '';
        return AnnotatedRegion<SystemUiOverlayStyle>(
          value: AppColors.statusBar,
          child: Scaffold(
            backgroundColor: AppColors.bg,
            appBar: AppBar(
              backgroundColor: AppColors.bg,
              elevation: 0,
              foregroundColor: AppColors.textPrimary,
              title: Text(tr('settingsTitle'), style: const TextStyle(fontWeight: FontWeight.w800)),
            ),
            body: SafeArea(
              child: ListView(
                physics: const BouncingScrollPhysics(),
                padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
                children: [
                  _sectionTitle(tr('settingsAccount')),
                  _card([
                    ListTile(
                      leading: Container(
                        width: 42,
                        height: 42,
                        decoration: BoxDecoration(
                          shape: BoxShape.circle,
                          gradient: LinearGradient(
                            colors: [AppColors.accent, AppColors.accentDim],
                            begin: Alignment.topLeft,
                            end: Alignment.bottomRight,
                          ),
                        ),
                        child: Icon(Icons.person_rounded, color: AppColors.onAccent),
                      ),
                      title: Text(name, style: TextStyle(color: AppColors.textPrimary, fontWeight: FontWeight.w700)),
                      subtitle: email.isEmpty
                          ? null
                          : Text(email, style: TextStyle(color: AppColors.textSecondary, fontSize: 13)),
                    ),
                    _linkTile(Icons.edit_outlined, tr('editProfile'), _editProfile),
                    _linkTile(Icons.lock_reset_rounded, tr('changePassword'), _changePassword),
                  ]),

                  _sectionTitle(tr('settingsAppearance')),
                  _card([
                    _choiceTile(tr('settingsDark'), dark, () => ThemeController.instance.setDark(true),
                        icon: Icons.dark_mode_outlined),
                    _choiceTile(tr('settingsLight'), !dark, () => ThemeController.instance.setDark(false),
                        icon: Icons.light_mode_outlined),
                  ]),

                  _sectionTitle(tr('settingsLanguage')),
                  _card([
                    _choiceTile('English', lang == AppLanguage.english,
                        () => LanguageController.instance.setAppLanguage(AppLanguage.english)),
                    _choiceTile('සිංහල', lang == AppLanguage.sinhala,
                        () => LanguageController.instance.setAppLanguage(AppLanguage.sinhala)),
                    _choiceTile('தமிழ்', lang == AppLanguage.tamil,
                        () => LanguageController.instance.setAppLanguage(AppLanguage.tamil)),
                  ]),

                  _sectionTitle(tr('settingsHelp')),
                  _card([
                    _linkTile(Icons.tips_and_updates_outlined, tr('tipsTitle'), () => _open(const RecordingTipsScreen())),
                    _linkTile(Icons.privacy_tip_outlined, tr('privacyTitle'), () => _open(const PrivacyScreen())),
                  ]),

                  _sectionTitle(tr('settingsAbout')),
                  _card([
                    ListTile(
                      leading: Icon(Icons.info_outline_rounded, color: AppColors.textSecondary),
                      title: Text(tr('settingsVersion'), style: TextStyle(color: AppColors.textPrimary)),
                      trailing: Text('1.0.0', style: TextStyle(color: AppColors.textSecondary)),
                    ),
                    ListTile(
                      leading: Icon(Icons.health_and_safety_outlined, color: AppColors.textSecondary),
                      title: Text(
                        tr('settingsDisclaimer'),
                        style: TextStyle(color: AppColors.textSecondary, fontSize: 13),
                      ),
                    ),
                  ]),

                  const SizedBox(height: 28),
                  _card([
                    _linkTile(Icons.logout_rounded, tr('logoutButton'), _logout, color: AppColors.danger),
                    _linkTile(Icons.delete_forever_outlined, tr('deleteAccount'), _deleteAccount,
                        color: AppColors.danger),
                  ]),
                ],
              ),
            ),
          ),
        );
      },
    );
  }
}
