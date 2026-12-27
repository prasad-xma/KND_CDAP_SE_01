import 'package:flutter/material.dart';
import '../core/i18n/language_controller.dart';
import '../core/services/auth_service.dart';
import '../core/theme/app_colors.dart';

class EditProfileScreen extends StatefulWidget {
  final UserProfile profile;

  const EditProfileScreen({super.key, required this.profile});

  @override
  State<EditProfileScreen> createState() => _EditProfileScreenState();
}

class _EditProfileScreenState extends State<EditProfileScreen> {
  final _formKey = GlobalKey<FormState>();
  late final TextEditingController _usernameController =
      TextEditingController(text: widget.profile.username);
  late final TextEditingController _ageController =
      TextEditingController(text: widget.profile.age?.toString() ?? '');
  bool _saving = false;

  @override
  void dispose() {
    _usernameController.dispose();
    _ageController.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    FocusScope.of(context).unfocus();
    if (_saving || !(_formKey.currentState?.validate() ?? false)) return;
    setState(() => _saving = true);
    final String username = _usernameController.text.trim();
    final int age = int.parse(_ageController.text.trim());
    try {
      await AuthService.instance.updateProfile(username: username, age: age);
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(tr('profileSaved')), behavior: SnackBarBehavior.floating),
      );
      Navigator.of(context).pop(
        UserProfile(email: widget.profile.email, username: username, age: age),
      );
    } on AuthError catch (e) {
      if (mounted) _showError(tr(e.key));
    } catch (_) {
      if (mounted) _showError(tr('authUnknownError'));
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  void _showError(String text) {
    ScaffoldMessenger.of(context).showSnackBar(
      SnackBar(
        content: Text(text),
        backgroundColor: AppColors.danger,
        behavior: SnackBarBehavior.floating,
      ),
    );
  }

  InputDecoration _decoration(String label, IconData icon) {
    return InputDecoration(
      labelText: label,
      labelStyle: TextStyle(color: AppColors.textSecondary),
      prefixIcon: Icon(icon, color: AppColors.accent),
      filled: true,
      fillColor: AppColors.surfaceRaised,
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(16),
        borderSide: BorderSide(color: AppColors.stroke),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(16),
        borderSide: BorderSide(color: AppColors.stroke),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(16),
        borderSide: BorderSide(color: AppColors.accent),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: appSettings,
      builder: (context, _) => Scaffold(
        backgroundColor: AppColors.bg,
        appBar: AppBar(
          backgroundColor: AppColors.bg,
          foregroundColor: AppColors.textPrimary,
          elevation: 0,
          title: Text(tr('editProfile'), style: const TextStyle(fontWeight: FontWeight.w800)),
        ),
        body: SafeArea(
          child: Form(
            key: _formKey,
            child: ListView(
              padding: const EdgeInsets.all(20),
              children: [
                TextFormField(
                  initialValue: widget.profile.email,
                  enabled: false,
                  style: TextStyle(color: AppColors.textSecondary),
                  decoration: _decoration(tr('emailLabel'), Icons.email_outlined),
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _usernameController,
                  style: TextStyle(color: AppColors.textPrimary),
                  decoration: _decoration(tr('usernameLabel'), Icons.person_outline_rounded),
                  validator: (value) {
                    final String v = value?.trim() ?? '';
                    if (v.isEmpty) return tr('usernameRequired');
                    if (v.length < 3) return tr('usernameMinLength');
                    return null;
                  },
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _ageController,
                  keyboardType: TextInputType.number,
                  style: TextStyle(color: AppColors.textPrimary),
                  decoration: _decoration(tr('ageLabel'), Icons.calendar_today_outlined),
                  validator: (value) {
                    final int? age = int.tryParse(value?.trim() ?? '');
                    if (age == null || age <= 0 || age > 125) return tr('ageInvalid');
                    return null;
                  },
                ),
                const SizedBox(height: 28),
                SizedBox(
                  height: 54,
                  child: ElevatedButton(
                    onPressed: _saving ? null : _save,
                    style: ElevatedButton.styleFrom(
                      backgroundColor: AppColors.accent,
                      foregroundColor: AppColors.onAccent,
                      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
                    ),
                    child: _saving
                        ? SizedBox(
                            height: 22,
                            width: 22,
                            child: CircularProgressIndicator(color: AppColors.onAccent, strokeWidth: 2.5),
                          )
                        : Text(tr('saveButton'), style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
