import 'package:flutter/material.dart';
import '../core/i18n/language_controller.dart';
import '../core/theme/app_colors.dart';

class _InfoItem {
  final IconData icon;
  final String titleKey;
  final String bodyKey;
  const _InfoItem(this.icon, this.titleKey, this.bodyKey);
}

class _InfoPage extends StatelessWidget {
  final String titleKey;
  final String introKey;
  final List<_InfoItem> items;

  const _InfoPage({required this.titleKey, required this.introKey, required this.items});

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
          title: Text(tr(titleKey), style: const TextStyle(fontWeight: FontWeight.w800)),
        ),
        body: SafeArea(
          child: ListView(
            physics: const BouncingScrollPhysics(),
            padding: const EdgeInsets.fromLTRB(20, 4, 20, 24),
            children: [
              Text(
                tr(introKey),
                style: TextStyle(color: AppColors.textSecondary, fontSize: 14, height: 1.5),
              ),
              const SizedBox(height: 18),
              for (final item in items)
                Container(
                  margin: const EdgeInsets.only(bottom: 12),
                  padding: const EdgeInsets.all(16),
                  decoration: BoxDecoration(
                    color: AppColors.surfaceRaised,
                    borderRadius: BorderRadius.circular(18),
                    border: Border.all(color: AppColors.stroke),
                  ),
                  child: Row(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Container(
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: AppColors.accent.withValues(alpha: 0.12),
                          shape: BoxShape.circle,
                        ),
                        child: Icon(item.icon, color: AppColors.accent, size: 22),
                      ),
                      const SizedBox(width: 14),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              tr(item.titleKey),
                              style: TextStyle(
                                color: AppColors.textPrimary,
                                fontWeight: FontWeight.w700,
                                fontSize: 15,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              tr(item.bodyKey),
                              style: TextStyle(color: AppColors.textSecondary, fontSize: 13.5, height: 1.45),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

class RecordingTipsScreen extends StatelessWidget {
  const RecordingTipsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const _InfoPage(
      titleKey: 'tipsTitle',
      introKey: 'tipsIntro',
      items: [
        _InfoItem(Icons.volume_off_outlined, 'tipQuietTitle', 'tipQuietBody'),
        _InfoItem(Icons.chair_outlined, 'tipSitTitle', 'tipSitBody'),
        _InfoItem(Icons.smartphone_outlined, 'tipPhoneTitle', 'tipPhoneBody'),
        _InfoItem(Icons.air_rounded, 'tipBreathTitle', 'tipBreathBody'),
        _InfoItem(Icons.record_voice_over_outlined, 'tipVowelTitle', 'tipVowelBody'),
        _InfoItem(Icons.speed_rounded, 'tipDdkTitle', 'tipDdkBody'),
      ],
    );
  }
}

class PrivacyScreen extends StatelessWidget {
  const PrivacyScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const _InfoPage(
      titleKey: 'privacyTitle',
      introKey: 'privacyIntro',
      items: [
        _InfoItem(Icons.person_outline_rounded, 'privAccountTitle', 'privAccountBody'),
        _InfoItem(Icons.mic_none_rounded, 'privAudioTitle', 'privAudioBody'),
        _InfoItem(Icons.analytics_outlined, 'privResultsTitle', 'privResultsBody'),
        _InfoItem(Icons.health_and_safety_outlined, 'privDiagnosisTitle', 'privDiagnosisBody'),
        _InfoItem(Icons.delete_outline_rounded, 'privDeleteTitle', 'privDeleteBody'),
      ],
    );
  }
}
