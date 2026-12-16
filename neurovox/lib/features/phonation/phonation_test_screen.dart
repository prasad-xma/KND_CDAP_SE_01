import 'dart:async';
import 'dart:io';
import 'dart:math' as math;

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:record/record.dart';

import '../../core/i18n/language_controller.dart';
import '../../core/models/phonation_result.dart';
import '../../core/services/phonation_api_service.dart';
import '../acoustic_noise/quality_gate.dart';
import '../acoustic_noise/take_recorder.dart' show takeSeconds, takeStopAtMs;

const Color _bg = Color(0xFF0A0E14);
const Color _surface = Color(0xFF131A24);
const Color _surfaceRaised = Color(0xFF1A2330);
const Color _stroke = Color(0xFF232E3D);
const Color _accent = Color(0xFF22E6C9);
const Color _accentDim = Color(0xFF0C9388);
const Color _warn = Color(0xFFFFB24B);
const Color _danger = Color(0xFFFF6B6B);
const Color _textPrimary = Color(0xFFEFF4F8);
const Color _textSecondary = Color(0xFF8C9AAE);
const Color _textFaint = Color(0xFF5B6778);

class PhonationTestScreen extends StatefulWidget {
  final VoidCallback? onClose;
  final ValueChanged<PhonationDualResult>? onResult;

  const PhonationTestScreen({super.key, this.onClose, this.onResult});

  @override
  State<PhonationTestScreen> createState() => _PhonationTestScreenState();
}

class _PhonationTestScreenState extends State<PhonationTestScreen> with SingleTickerProviderStateMixin {
  final AudioRecorder _recorder = AudioRecorder();
  late final AnimationController _pulseController;

  bool _isRecording = false;
  bool _isProcessing = false;
  String? _recordError;
  PhonationDualResult? _lastResult;

  int _currentStep = 1;

  String? _vowelFilePath;
  List<int>? _vowelFileBytes;

  // Step 1 records the vowel task _vowelRepeatCount times and averages the
  // predictions - reduces take-to-take measurement noise vs a single
  // recording (see PhonationMultiResult.toAveragedResult).
  static const int _vowelRepeatCount = 1;
  int _vowelRepeatIndex = 0;
  final List<String> _vowelMultiFilePaths = [];
  final List<List<int>> _vowelMultiByteLists = [];

  // Every vowel take has the same length (auto-stop), so all recordings are
  // comparable. The server analyses the centred 2 s of the held "aaa"
  // (component2_phonation/preprocessing.py, ANALYSIS_WINDOW_SECONDS); the
  // countdown shows 5 s, but recording stops at takeStopAtMs (4.8 s), the
  // same as Component 1's take_recorder: the gate rejects anything over 5 s,
  // and the mic stops a little after it is told to.
  static const int _vowelRecordSeconds = takeSeconds;

  int _vowelElapsedSeconds = 0;
  Timer? _vowelCountdownTimer;

  // Takes in a row where "aaa" was too short (server 422 vowel_too_short).
  // Kept across closing/reopening the record sheet; reset on a real result.
  int _shortVowelAttempts = 0;
  // Same, for takes with no voice at all (Component 1 gate reason 'no_voice'
  // or this component's no_voice error).
  int _noVoiceAttempts = 0;

  String _attemptText(int n, int max) =>
      _s('shortVowelAttempt').replaceAll('{n}', '$n').replaceAll('{max}', '$max');

  /// Counts one no-voice take. Below the limit it shows [message] and lets the
  /// user record again; at the limit it reports "no voice detected" (no score)
  /// and closes the record sheet.
  Future<void> _countNoVoiceTake(BuildContext modalContext, String message) async {
    _noVoiceAttempts++;
    if (_noVoiceAttempts >= PhonationApiService.maxNoVoiceAttempts) {
      final noVoice = PhonationDualResult.noVoiceDetected();
      await _resetStepState();
      if (!mounted) return;
      setState(() {
        _isProcessing = false;
        _recordError = null;
        _lastResult = noVoice;
        _noVoiceAttempts = 0;
        _shortVowelAttempts = 0;
      });
      widget.onResult?.call(noVoice);
      if (modalContext.mounted) Navigator.pop(modalContext);
      return;
    }
    setState(() {
      _isProcessing = false;
      _recordError = '$message\n${_attemptText(_noVoiceAttempts, PhonationApiService.maxNoVoiceAttempts)}';
    });
  }

  /// Counts one take where "aaa" was too short. Below the limit it shows
  /// [message] and lets the user record again; at the limit it reports "could
  /// not hold the vowel" (no score) and closes the record sheet.
  Future<void> _countShortVowelTake(BuildContext modalContext, String message) async {
    _shortVowelAttempts++;
    if (_shortVowelAttempts >= PhonationApiService.maxShortVowelAttempts) {
      final notHeld = PhonationDualResult.couldNotHoldVowel();
      await _resetStepState();
      if (!mounted) return;
      setState(() {
        _isProcessing = false;
        _recordError = null;
        _lastResult = notHeld;
        _shortVowelAttempts = 0;
        _noVoiceAttempts = 0;
      });
      widget.onResult?.call(notHeld);
      if (modalContext.mounted) Navigator.pop(modalContext);
      return;
    }
    setState(() {
      _isProcessing = false;
      _recordError =
          '$message\n${_attemptText(_shortVowelAttempts, PhonationApiService.maxShortVowelAttempts)}';
    });
  }

  /// Component 1 says 'no_voice' both for real silence and for a voice that
  /// was there but too short (under half the take). Its voice check passing
  /// means a voice WAS heard - so that is a too-short "aaa", not "no voice".
  static bool _gateHeardShortVoice(QualityGateRejected e) =>
      e.report.reason == PhonationApiService.noVoiceReason && (e.report.voiceCheck?.passed ?? false);

  void _cancelVowelCountdown() {
    _vowelCountdownTimer?.cancel();
    _vowelCountdownTimer = null;
  }

  void _startVowelCountdown(
    BuildContext modalContext,
    void Function(void Function()) setModalState,
  ) {
    _vowelElapsedSeconds = 0;
    final DateTime startedAt = DateTime.now();
    // Timed from the real elapsed time, not by counting ticks, so a delayed
    // tick cannot make the take run long.
    _vowelCountdownTimer = Timer.periodic(const Duration(milliseconds: 200), (timer) async {
      final int elapsedMs = DateTime.now().difference(startedAt).inMilliseconds;
      final int elapsedSeconds = elapsedMs ~/ 1000;
      final bool secondChanged = elapsedSeconds != _vowelElapsedSeconds;
      _vowelElapsedSeconds = elapsedSeconds;
      if (elapsedMs >= takeStopAtMs) {
        _cancelVowelCountdown();
        if (_isRecording && modalContext.mounted) {
          await _stopStepAndAdvance(modalContext, setModalState);
        }
        if (modalContext.mounted) setModalState(() {});
        return;
      }
      if (secondChanged && modalContext.mounted) setModalState(() {});
    });
  }

  bool _extractVowelSegment = false;

  static const bool _showAdvancedToggles = false;

  static const bool _includePhraseTask = false;

  bool _showMoreVowelParams = false;
  bool _showMorePhraseParams = false;

  String _s(String key) => tr(key);

  @override
  void initState() {
    super.initState();
    _pulseController = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1400),
    )..repeat(reverse: true);
  }

  @override
  void dispose() {
    _cancelVowelCountdown();
    _pulseController.dispose();
    _recorder.dispose();
    super.dispose();
  }

  Future<String> _newRecordingPath() async {
    if (kIsWeb) return 'phonation_recording.wav';
    final dir = await getTemporaryDirectory();
    final ts = DateTime.now().millisecondsSinceEpoch;
    return '${dir.path}/phonation_recording_$ts.wav';
  }

  Future<void> _startRecording() async {
    if (!kIsWeb) {
      final status = await Permission.microphone.request();
      if (!status.isGranted) {
        setState(() => _recordError = _s('micPermission'));
        return;
      }
    }
    if (!await _recorder.hasPermission()) {
      setState(() => _recordError = _s('micPermission'));
      return;
    }

    final path = await _newRecordingPath();
    await _recorder.start(
      const RecordConfig(encoder: AudioEncoder.wav, sampleRate: 44100, numChannels: 1),
      path: path,
    );
    setState(() {
      _isRecording = true;
      _recordError = null;
    });
  }

  /// Component 1 quality gate for one vowel take. Throws QualityGateRejected
  /// (toString() = message for the user) when the take should be re-recorded.
  Future<void> _gateVowelTake(
    VoidCallback refreshModal, {
    String? filePath,
    List<int>? bytes,
  }) async {
    if (!QualityGate.enabled) return;
    setState(() => _isProcessing = true);
    refreshModal();
    try {
      await QualityGate.check(
        task: QualityTask.vowel,
        filePath: filePath,
        bytes: bytes,
        filename: 'vowel_take.wav',
      );
    } finally {
      if (mounted) setState(() => _isProcessing = false);
    }
  }

  Future<void> _resetStepState() async {
    _cancelVowelCountdown();
    if (!kIsWeb && _vowelFilePath != null) {
      final f = File(_vowelFilePath!);
      if (await f.exists()) await f.delete();
    }
    _vowelFilePath = null;
    _vowelFileBytes = null;
    if (!kIsWeb) {
      for (final p in _vowelMultiFilePaths) {
        final f = File(p);
        if (await f.exists()) await f.delete();
      }
    }
    _vowelMultiFilePaths.clear();
    _vowelMultiByteLists.clear();
    _vowelRepeatIndex = 0;
    _currentStep = 1;
    _vowelElapsedSeconds = 0;
  }

  Future<void> _stopStepAndAdvance(
    BuildContext modalContext,
    void Function(void Function()) setModalState,
  ) async {
    // Created before any await, so the gate can redraw the modal safely later.
    void refreshModal() {
      if (modalContext.mounted) setModalState(() {});
    }

    _cancelVowelCountdown();
    final path = await _recorder.stop();
    setState(() {
      _isRecording = false;
      _isProcessing = true;
    });

    if (path == null) {
      setState(() {
        _recordError = _s('recordingFailed');
        _isProcessing = false;
      });
      return;
    }

    if (_currentStep == 1 && !_includePhraseTask) {
      // Stash this repeat's recording.
      try {
        if (kIsWeb) {
          final blobResponse = await http.get(Uri.parse(path));
          final bytes = blobResponse.bodyBytes;
          if (bytes.length < 1000) {
            throw Exception(
              'Recording looks too short/empty (${bytes.length} bytes) - the mic may not '
              'have actually captured audio. Try recording again, speaking clearly for the '
              'full duration.',
            );
          }
          // Component 1: gate this take before keeping it.
          await _gateVowelTake(refreshModal, bytes: bytes);
          _vowelMultiByteLists.add(bytes);
        } else {
          await _gateVowelTake(refreshModal, filePath: path);
          _vowelMultiFilePaths.add(path);
        }
      } catch (e) {
        // A rejected take is discarded; the user re-records the same take.
        if (!kIsWeb && e is QualityGateRejected) {
          final f = File(path);
          if (await f.exists()) await f.delete();
        }
        if (e is QualityGateRejected && e.report.reason == PhonationApiService.noVoiceReason) {
          if (!modalContext.mounted) return;
          if (_gateHeardShortVoice(e)) {
            await _countShortVowelTake(modalContext, _s('shortVowelMsg'));
          } else {
            await _countNoVoiceTake(modalContext, e.toString());
          }
          refreshModal();
          return;
        }
        setState(() {
          _recordError = e.toString();
          _isProcessing = false;
        });
        refreshModal();
        return;
      }

      final bool hasMoreRepeats = (kIsWeb ? _vowelMultiByteLists.length : _vowelMultiFilePaths.length) <
          _vowelRepeatCount;
      if (hasMoreRepeats) {
        setState(() {
          _vowelRepeatIndex++;
          _recordError = null;
          _isProcessing = false;
        });
        setModalState(() {});
        return;
      }

      // All repeats captured - score them together and average.
      try {
        final PhonationMultiResult multiResult = kIsWeb
            ? await PhonationApiService.screenVowelMultiBytes(_vowelMultiByteLists)
            : await PhonationApiService.screenVowelMulti(_vowelMultiFilePaths);
        if (!mounted) return;
        final dualResult = PhonationDualResult.vowelOnly(multiResult.toAveragedResult());
        setState(() {
          _isProcessing = false;
          _lastResult = dualResult;
          _shortVowelAttempts = 0;
          _noVoiceAttempts = 0;
        });
        widget.onResult?.call(dualResult);
        if (modalContext.mounted) Navigator.pop(modalContext);
      } on VowelTooShortException catch (e) {
        if (!mounted || !modalContext.mounted) return;
        await _countShortVowelTake(modalContext, e.message);
      } on NoVoiceException catch (e) {
        if (!mounted || !modalContext.mounted) return;
        await _countNoVoiceTake(modalContext, e.message);
      } catch (e) {
        if (!mounted) return;
        setState(() {
          _isProcessing = false;
          _recordError = e.toString();
        });
      } finally {
        await _resetStepState();
      }
      return;
    }

    if (_currentStep == 1) {
      try {
        if (kIsWeb) {
          final blobResponse = await http.get(Uri.parse(path));
          final bytes = blobResponse.bodyBytes;
          if (bytes.length < 1000) {
            throw Exception(
              'Recording looks too short/empty (${bytes.length} bytes) - the mic may not '
              'have actually captured audio. Try recording again, speaking clearly for the '
              'full duration.',
            );
          }
          _vowelFileBytes = bytes;
        } else {
          _vowelFilePath = path;
        }
      } catch (e) {
        setState(() => _recordError = e.toString());
        return;
      }
      setState(() {
        _currentStep = 2;
        _recordError = null;
      });
      setModalState(() {});
      return;
    }

    setState(() => _isProcessing = true);
    try {
      final PhonationDualResult result;
      if (kIsWeb) {
        final blobResponse = await http.get(Uri.parse(path));
        final phraseBytes = blobResponse.bodyBytes;
        if (phraseBytes.length < 1000) {
          throw Exception(
            'Recording looks too short/empty (${phraseBytes.length} bytes) - the mic may not '
            'have actually captured audio. Try recording again, speaking clearly for the '
            'full duration.',
          );
        }
        result = await PhonationApiService.screenDualRecordingBytes(
          vowelBytes: _vowelFileBytes!,
          phraseBytes: phraseBytes,
        );
      } else {
        result = await PhonationApiService.screenDualRecording(
          vowelFilePath: _vowelFilePath!,
          phraseFilePath: path,
        );
      }
      if (!mounted) return;
      setState(() {
        _isProcessing = false;
        _lastResult = result;
      });
      widget.onResult?.call(result);
      if (modalContext.mounted) Navigator.pop(modalContext);
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isProcessing = false;
        _recordError = e.toString();
      });
    } finally {
      if (!kIsWeb) {
        final f = File(path);
        if (await f.exists()) await f.delete();
      }
      await _resetStepState();
    }
  }

  void _showRecordVoiceModal() {
    setState(() {
      _recordError = null;
      _currentStep = 1;
    });

    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (modalContext) {
        return StatefulBuilder(
          builder: (context, setModalState) {
            final bool isStep1 = _currentStep == 1;
            return Container(
              height: MediaQuery.of(context).size.height * 0.72,
              decoration: const BoxDecoration(
                color: _surface,
                borderRadius: BorderRadius.vertical(top: Radius.circular(28)),
                border: Border(top: BorderSide(color: _stroke)),
              ),
              padding: const EdgeInsets.symmetric(horizontal: 24, vertical: 20),
              child: Column(
                children: [
                  Container(
                    width: 40,
                    height: 4,
                    decoration: BoxDecoration(
                      color: _stroke,
                      borderRadius: BorderRadius.circular(10),
                    ),
                  ),
                  const SizedBox(height: 20),
                  Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      if (_includePhraseTask)
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                          decoration: BoxDecoration(
                            color: _accent.withValues(alpha: 0.15),
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: Text(
                            isStep1 ? _s('step1Badge') : _s('step2Badge'),
                            style: const TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w800,
                              color: _accent,
                              letterSpacing: 0.4,
                            ),
                          ),
                        )
                      else if (isStep1 && _vowelRepeatCount > 1)
                        Container(
                          padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                          decoration: BoxDecoration(
                            color: _accent.withValues(alpha: 0.15),
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: Text(
                            '${_s('recordingBadgePrefix')} ${_vowelRepeatIndex + 1}/$_vowelRepeatCount',
                            style: const TextStyle(
                              fontSize: 11,
                              fontWeight: FontWeight.w800,
                              color: _accent,
                              letterSpacing: 0.4,
                            ),
                          ),
                        )
                      else
                        const SizedBox.shrink(),
                      IconButton(
                        onPressed: () async {
                          await _resetStepState();
                          if (modalContext.mounted) Navigator.pop(modalContext);
                        },
                        icon: const Icon(Icons.close_rounded, color: _textSecondary),
                      ),
                    ],
                  ),
                  const SizedBox(height: 6),
                  Text(
                    isStep1 ? _s('step1Title') : _s('modalTitle'),
                    style: const TextStyle(
                      fontSize: 19,
                      fontWeight: FontWeight.w700,
                      color: _textPrimary,
                    ),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    isStep1 ? _s('step1Instruction') : _s('modalInstruction'),
                    textAlign: TextAlign.center,
                    style: const TextStyle(
                      fontSize: 13.5,
                      color: _textSecondary,
                      height: 1.4,
                    ),
                  ),
                  const Spacer(),
                  SizedBox(
                    height: 90,
                    child: Row(
                      mainAxisAlignment: MainAxisAlignment.center,
                      crossAxisAlignment: CrossAxisAlignment.center,
                      children: List.generate(24, (index) {
                        final double barHeight = _isRecording
                            ? 14.0 + 60.0 * math.sin((index * 0.3) + (_pulseController.value * math.pi * 2)).abs()
                            : 6.0 + (index % 4) * 3.0;

                        return Container(
                          margin: const EdgeInsets.symmetric(horizontal: 2.5),
                          width: 4,
                          height: barHeight,
                          decoration: BoxDecoration(
                            color: _isRecording ? _accent : _stroke,
                            borderRadius: BorderRadius.circular(4),
                          ),
                        );
                      }),
                    ),
                  ),
                  const SizedBox(height: 18),
                  if (isStep1 && _isRecording) ...[
                    Text(
                      '${(_vowelRecordSeconds - _vowelElapsedSeconds).clamp(0, _vowelRecordSeconds)}',
                      style: const TextStyle(
                        fontSize: 40,
                        fontWeight: FontWeight.w800,
                        color: _accent,
                        fontFeatures: [FontFeature.tabularFigures()],
                      ),
                    ),
                    const SizedBox(height: 4),
                  ],
                  Text(
                    _isProcessing
                        ? _s('analyzing')
                        : _isRecording
                            ? _s('listening')
                            : (isStep1 && !_includePhraseTask && _vowelRepeatIndex > 0)
                                ? _s('recordingCapturedNext')
                                : _s('readyToRecord'),
                    style: TextStyle(
                      fontSize: 14,
                      fontWeight: FontWeight.w600,
                      color: _isRecording ? _accent : _textSecondary,
                    ),
                  ),
                  if (_recordError != null) ...[
                    const SizedBox(height: 10),
                    Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 8),
                      child: Text(
                        _recordError!,
                        textAlign: TextAlign.center,
                        style: const TextStyle(fontSize: 12, color: _danger),
                      ),
                    ),
                  ],
                  const Spacer(),
                  GestureDetector(
                    // The vowel take has a fixed length: no early stop.
                    onTap: _isProcessing || (isStep1 && _isRecording)
                        ? null
                        : () async {
                            if (!_isRecording) {
                              await _startRecording();
                              if (!modalContext.mounted) return;
                              if (isStep1 && _isRecording) {
                                _startVowelCountdown(modalContext, setModalState);
                              }
                            } else {
                              await _stopStepAndAdvance(modalContext, setModalState);
                            }
                            if (modalContext.mounted) setModalState(() {});
                          },
                    child: Container(
                      width: 92,
                      height: 92,
                      decoration: BoxDecoration(
                        shape: BoxShape.circle,
                        gradient: _isProcessing
                            ? const LinearGradient(colors: [_stroke, _stroke])
                            : _isRecording
                                ? const LinearGradient(colors: [Color(0xFFFF8A65), _danger])
                                : const LinearGradient(colors: [_accent, _accentDim]),
                        boxShadow: [
                          BoxShadow(
                            color: (_isRecording ? _danger : _accent).withValues(alpha: 0.35),
                            blurRadius: 28,
                            spreadRadius: 2,
                          ),
                        ],
                      ),
                      child: _isProcessing
                          ? const Padding(
                              padding: EdgeInsets.all(26),
                              child: CircularProgressIndicator(color: _textPrimary, strokeWidth: 3),
                            )
                          : Icon(
                              _isRecording ? Icons.stop_rounded : Icons.mic_rounded,
                              color: const Color(0xFF071210),
                              size: 40,
                            ),
                    ),
                  ),
                  const SizedBox(height: 16),
                  Text(
                    _isProcessing
                        ? _s('pleaseWait')
                        : _isRecording
                            ? (isStep1 ? _s('autoStopHint') : _s('tapToStop'))
                            : _s('tapToStart'),
                    style: const TextStyle(fontSize: 12.5, color: _textFaint),
                  ),
                  const SizedBox(height: 12),
                ],
              ),
            );
          },
        );
      },
    );
  }

  Widget _buildConfidenceGauge(double probabilityHc, double probabilityPd, Color verdictColor) {
    const double gaugeWidth = 168;
    return Column(
      children: [
        SizedBox(
          width: gaugeWidth,
          height: gaugeWidth / 2 + 38,
          child: Stack(
            alignment: Alignment.topCenter,
            children: [
              SizedBox(
                width: gaugeWidth,
                height: gaugeWidth / 2,
                child: CustomPaint(
                  painter: _GaugePainter(
                    hcValue: probabilityHc,
                    pdValue: probabilityPd,
                    hcColor: _accent,
                    pdColor: _warn,
                  ),
                ),
              ),
              Positioned(
                top: gaugeWidth / 2 - 14,
                child: Text(
                  '${(probabilityHc * 100).toStringAsFixed(1)}%',
                  style: TextStyle(fontSize: 26, fontWeight: FontWeight.w800, color: verdictColor),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 6),
        Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            _gaugeLegendDot(_accent),
            const SizedBox(width: 6),
            Text(
              '${_s('hcRange')} ${(probabilityHc * 100).toStringAsFixed(1)}%',
              style: const TextStyle(fontSize: 12, color: _textSecondary, fontWeight: FontWeight.w600),
            ),
            const SizedBox(width: 14),
            _gaugeLegendDot(_warn),
            const SizedBox(width: 6),
            Text(
              '${_s('pdIndicators')} ${(probabilityPd * 100).toStringAsFixed(1)}%',
              style: const TextStyle(fontSize: 12, color: _textSecondary, fontWeight: FontWeight.w600),
            ),
          ],
        ),
      ],
    );
  }

  Widget _gaugeLegendDot(Color color) {
    return Container(
      width: 8,
      height: 8,
      decoration: BoxDecoration(color: color, shape: BoxShape.circle),
    );
  }

  Widget _subScoreBadge({required String label, required PhonationResult result}) {
    final bool flagged = result.isPd;
    final double confidence = flagged ? result.probabilityPd : result.probabilityHc;
    final Color accent = flagged ? _warn : _accent;

    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
        decoration: BoxDecoration(
          color: _surfaceRaised,
          borderRadius: BorderRadius.circular(14),
          border: Border.all(color: _stroke),
        ),
        child: Column(
          children: [
            Text(
              label,
              style: const TextStyle(fontSize: 11, color: _textSecondary, fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 4),
            Text(
              '${(confidence * 100).toStringAsFixed(1)}%',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: accent),
            ),
            Text(
              flagged ? _s('pdIndicators') : _s('hcRange'),
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 10, color: accent, fontWeight: FontWeight.w600),
            ),
          ],
        ),
      ),
    );
  }

  /// Shown instead of a score when the vowel test could not be completed.
  Widget _buildIncompleteTestCard({required String titleKey, required String descKey}) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: _surfaceRaised,
        borderRadius: BorderRadius.circular(20),
        border: Border.all(color: _warn.withValues(alpha: 0.5)),
      ),
      child: Column(
        children: [
          const Icon(Icons.warning_amber_rounded, color: _warn, size: 40),
          const SizedBox(height: 12),
          Text(
            _s(titleKey),
            textAlign: TextAlign.center,
            style: const TextStyle(fontWeight: FontWeight.w800, color: _warn, fontSize: 16),
          ),
          const SizedBox(height: 10),
          Text(
            _s(descKey),
            textAlign: TextAlign.center,
            style: const TextStyle(color: _textSecondary, fontSize: 12.5, height: 1.45),
          ),
          const SizedBox(height: 10),
          Text(
            _s('disclaimer'),
            textAlign: TextAlign.center,
            style: const TextStyle(color: _textFaint, fontSize: 11, fontStyle: FontStyle.italic),
          ),
        ],
      ),
    );
  }

  Widget _buildResultCenterpiece(PhonationDualResult result) {
    if (result.couldNotHoldVowel) {
      return _buildIncompleteTestCard(titleKey: 'vowelNotHeldTitle', descKey: 'vowelNotHeldDesc');
    }
    if (result.noVoiceDetected) {
      return _buildIncompleteTestCard(titleKey: 'noVoiceGiveUpTitle', descKey: 'noVoiceGiveUpDesc');
    }
    final bool flagged = result.isPd;
    final Color accent = flagged ? _warn : _accent;

    return Column(
      children: [
        _buildConfidenceGauge(result.probabilityHc, result.probabilityPd, accent),
        const SizedBox(height: 4),
        Text(
          flagged ? _s('pdIndicators') : _s('hcRange'),
          textAlign: TextAlign.center,
          style: TextStyle(fontWeight: FontWeight.w800, color: accent, fontSize: 16),
        ),
        const SizedBox(height: 10),
        Padding(
          padding: const EdgeInsets.symmetric(horizontal: 12),
          child: Text(
            result.phraseTask != null ? _s('resultIntroDual') : _s('resultIntro'),
            textAlign: TextAlign.center,
            style: const TextStyle(color: _textSecondary, fontSize: 12, height: 1.4),
          ),
        ),
        if (result.phraseTask != null) ...[
          const SizedBox(height: 14),
          Row(
            children: [
              _subScoreBadge(label: _s('vowelTaskLabel'), result: result.vowelTask),
              const SizedBox(width: 10),
              _subScoreBadge(label: _s('phraseTaskLabel'), result: result.phraseTask!),
            ],
          ),
        ],
        const SizedBox(height: 10),
        Text(
          _s('disclaimer'),
          textAlign: TextAlign.center,
          style: const TextStyle(color: _textFaint, fontSize: 11, fontStyle: FontStyle.italic),
        ),
      ],
    );
  }

  Widget _statTile({
    required IconData icon,
    required String label,
    required String value,
    required String unit,
  }) {
    return Container(
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: _surfaceRaised,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: _stroke),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Icon(icon, size: 15, color: _accent),
              const SizedBox(width: 6),
              Expanded(
                child: Text(
                  label,
                  style: const TextStyle(fontSize: 11.5, color: _textSecondary, fontWeight: FontWeight.w600),
                  overflow: TextOverflow.ellipsis,
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Row(
            crossAxisAlignment: CrossAxisAlignment.baseline,
            textBaseline: TextBaseline.alphabetic,
            children: [
              Text(
                value,
                style: const TextStyle(
                  fontSize: 24,
                  fontWeight: FontWeight.w800,
                  color: _textPrimary,
                  fontFeatures: [FontFeature.tabularFigures()],
                ),
              ),
              const SizedBox(width: 4),
              Text(unit, style: const TextStyle(fontSize: 12, color: _textFaint, fontWeight: FontWeight.w600)),
            ],
          ),
        ],
      ),
    );
  }

  Widget _reasonPoint({required bool isNormal, required String text}) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(
            isNormal ? Icons.check_circle_rounded : Icons.warning_rounded,
            size: 16,
            color: isNormal ? _accent : _warn,
          ),
          const SizedBox(width: 8),
          Expanded(
            child: Text(text, style: const TextStyle(fontSize: 12.5, color: _textSecondary, height: 1.4)),
          ),
        ],
      ),
    );
  }

  Widget _buildReasoningSection(Map<String, double> features) {
    final double jitterPct = features['jitter']! * 100;
    final double shimmerPct = features['shimmer']! * 100;
    final double hnr = features['hnr']!;

    final bool jitterNormal = jitterPct < 1.04;
    final bool shimmerNormal = shimmerPct < 3.81;
    final bool hnrNormal = hnr > 20.0;

    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: _surfaceRaised,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: _stroke),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(
            _s('reasonTitle'),
            style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: _textPrimary),
          ),
          const SizedBox(height: 12),
          _reasonPoint(
            isNormal: jitterNormal,
            text: '${_s('jitter')} ${jitterPct.toStringAsFixed(2)}% '
                '${jitterNormal ? _s('jitterNormalMsg') : _s('jitterHighMsg')}',
          ),
          _reasonPoint(
            isNormal: shimmerNormal,
            text: '${_s('shimmer')} ${shimmerPct.toStringAsFixed(2)}% '
                '${shimmerNormal ? _s('shimmerNormalMsg') : _s('shimmerHighMsg')}',
          ),
          _reasonPoint(
            isNormal: hnrNormal,
            text: '${_s('hnr')} ${hnr.toStringAsFixed(1)}dB '
                '${hnrNormal ? _s('hnrNormalMsg') : _s('hnrLowMsg')}',
          ),
          Text(
            _s('reasonDisclaimer'),
            style: const TextStyle(fontSize: 10.5, color: _textFaint, fontStyle: FontStyle.italic),
          ),
        ],
      ),
    );
  }

  Widget _buildTaskDetailSection({
    required String taskLabel,
    required PhonationResult result,
    required bool showMore,
    required VoidCallback onToggleShowMore,
  }) {
    final features = result.features;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Row(
          children: [
            Flexible(
              child: Text(
                '$taskLabel — ${_s("metricsTitle")}',
                style: const TextStyle(fontSize: 14, fontWeight: FontWeight.w700, color: _textPrimary),
                overflow: TextOverflow.ellipsis,
              ),
            ),
            const SizedBox(width: 10),
            Flexible(
              child: Text(
                result.extractionUsed
                    ? '${_s("fromSegment")} (${result.segmentDurationSeconds?.toStringAsFixed(2)}s)'
                    : _s('fromWhole'),
                style: const TextStyle(fontSize: 10.5, color: _textFaint, fontStyle: FontStyle.italic),
                textAlign: TextAlign.right,
                overflow: TextOverflow.ellipsis,
              ),
            ),
          ],
        ),
        const SizedBox(height: 12),
        GridView.count(
          crossAxisCount: 2,
          shrinkWrap: true,
          physics: const NeverScrollableScrollPhysics(),
          crossAxisSpacing: 12,
          mainAxisSpacing: 12,
          childAspectRatio: 1.45,
          children: [
            _statTile(
              icon: Icons.graphic_eq_rounded,
              label: _s('f0'),
              value: features['mean_f0']!.toStringAsFixed(1),
              unit: 'Hz',
            ),
            _statTile(
              icon: Icons.show_chart_rounded,
              label: _s('jitter'),
              value: (features['jitter']! * 100).toStringAsFixed(2),
              unit: '%',
            ),
            _statTile(
              icon: Icons.waves_rounded,
              label: _s('shimmer'),
              value: (features['shimmer']! * 100).toStringAsFixed(2),
              unit: '%',
            ),
            _statTile(
              icon: Icons.volume_up_rounded,
              label: _s('hnr'),
              value: features['hnr']!.toStringAsFixed(1),
              unit: 'dB',
            ),
          ],
        ),
        const SizedBox(height: 12),
        Center(
          child: TextButton.icon(
            onPressed: onToggleShowMore,
            style: TextButton.styleFrom(foregroundColor: _accent),
            icon: Icon(showMore ? Icons.expand_less_rounded : Icons.expand_more_rounded),
            label: Text(showMore ? _s('viewLessParams') : _s('viewMoreParams')),
          ),
        ),
        if (showMore) ...[
          const SizedBox(height: 4),
          GridView.count(
            crossAxisCount: 2,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            crossAxisSpacing: 12,
            mainAxisSpacing: 12,
            childAspectRatio: 1.45,
            children: [
              _statTile(
                icon: Icons.show_chart_rounded,
                label: _s('stdF0'),
                value: features['std_f0']!.toStringAsFixed(1),
                unit: 'Hz',
              ),
              _statTile(
                icon: Icons.trending_up_rounded,
                label: _s('maxF0'),
                value: features['max_f0']!.toStringAsFixed(1),
                unit: 'Hz',
              ),
              _statTile(
                icon: Icons.graphic_eq_rounded,
                label: _s('meanRms'),
                value: features['mean_rms']!.toStringAsFixed(4),
                unit: '',
              ),
              _statTile(
                icon: Icons.graphic_eq_rounded,
                label: _s('stdRms'),
                value: features['std_rms']!.toStringAsFixed(4),
                unit: '',
              ),
              _statTile(
                icon: Icons.waves_rounded,
                label: _s('meanZcr'),
                value: features['mean_zcr']!.toStringAsFixed(4),
                unit: '',
              ),
              _statTile(
                icon: Icons.waves_rounded,
                label: _s('stdZcr'),
                value: features['std_zcr']!.toStringAsFixed(4),
                unit: '',
              ),
            ],
          ),
        ],
        const SizedBox(height: 20),
        _buildReasoningSection(features),
      ],
    );
  }

  @override
  Widget build(BuildContext context) {
    final features = _lastResult?.vowelTask.features;

    return ListenableBuilder(
      listenable: LanguageController.instance,
      builder: (context, _) => SizedBox.expand(
      child: Container(
      color: _bg,
      child: SafeArea(
        child: SingleChildScrollView(
          physics: const BouncingScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(20, 12, 20, 24),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          _s('title'),
                          style: const TextStyle(
                            fontSize: 24,
                            fontWeight: FontWeight.w800,
                            color: _textPrimary,
                            letterSpacing: -0.4,
                          ),
                        ),
                        const SizedBox(height: 3),
                        Text(
                          _s('subtitle'),
                          style: const TextStyle(fontSize: 13, color: _textSecondary, fontWeight: FontWeight.w500),
                        ),
                      ],
                    ),
                  ),
                  if (_lastResult != null)
                    IconButton(
                      onPressed: () {
                        setState(() {
                          _lastResult = null;
                          _shortVowelAttempts = 0;
                          _noVoiceAttempts = 0;
                          _showMoreVowelParams = false;
                          _showMorePhraseParams = false;
                        });
                        widget.onClose?.call();
                      },
                      icon: const Icon(Icons.close_rounded, color: _textSecondary),
                    ),
                ],
              ),
              const SizedBox(height: 16),

              Center(
                child: _lastResult == null
                    ? Column(
                        children: [
                          GestureDetector(
                            onTap: _showRecordVoiceModal,
                            child: Container(
                              width: 148,
                              height: 148,
                              decoration: BoxDecoration(
                                shape: BoxShape.circle,
                                gradient: const RadialGradient(
                                  colors: [_surfaceRaised, _surface],
                                ),
                                border: Border.all(color: _accent.withValues(alpha: 0.4), width: 1.5),
                                boxShadow: [
                                  BoxShadow(
                                    color: _accent.withValues(alpha: 0.18),
                                    blurRadius: 36,
                                    spreadRadius: 4,
                                  ),
                                ],
                              ),
                              child: Center(
                                child: Container(
                                  width: 108,
                                  height: 108,
                                  decoration: const BoxDecoration(
                                    shape: BoxShape.circle,
                                    gradient: LinearGradient(
                                      begin: Alignment.topLeft,
                                      end: Alignment.bottomRight,
                                      colors: [_accent, _accentDim],
                                    ),
                                  ),
                                  child: const Icon(Icons.mic_rounded, color: Color(0xFF071210), size: 40),
                                ),
                              ),
                            ),
                          ),
                          const SizedBox(height: 16),
                          Text(
                            _includePhraseTask ? _s('taskTitle') : _s('step1Title'),
                            textAlign: TextAlign.center,
                            style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700, color: _textPrimary),
                          ),
                          const SizedBox(height: 6),
                          Padding(
                            padding: const EdgeInsets.symmetric(horizontal: 12),
                            child: Text(
                              _includePhraseTask ? _s('taskDesc') : _s('step1Instruction'),
                              textAlign: TextAlign.center,
                              style: const TextStyle(fontSize: 12.5, color: _textSecondary, height: 1.5),
                            ),
                          ),
                        ],
                      )
                    : _buildResultCenterpiece(_lastResult!),
              ),

              if (_showAdvancedToggles) ...[
                const SizedBox(height: 20),
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
                  decoration: BoxDecoration(
                    color: _surfaceRaised,
                    borderRadius: BorderRadius.circular(14),
                    border: Border.all(color: _stroke),
                  ),
                  child: Row(
                    children: [
                      Expanded(
                        child: Text(
                          _extractVowelSegment ? _s('toggleExtractOn') : _s('toggleExtractOff'),
                          style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: _textPrimary),
                        ),
                      ),
                      Switch(
                        value: _extractVowelSegment,
                        activeTrackColor: _accentDim,
                        onChanged: (value) => setState(() => _extractVowelSegment = value),
                      ),
                    ],
                  ),
                ),
              ],

              if (features != null && features.isNotEmpty && (_lastResult?.hasScore ?? false)) ...[
                const SizedBox(height: 30),
                _buildTaskDetailSection(
                  taskLabel: _s('vowelTaskLabel'),
                  result: _lastResult!.vowelTask,
                  showMore: _showMoreVowelParams,
                  onToggleShowMore: () => setState(() => _showMoreVowelParams = !_showMoreVowelParams),
                ),
                if (_lastResult!.phraseTask != null) ...[
                  const SizedBox(height: 28),
                  _buildTaskDetailSection(
                    taskLabel: _s('phraseTaskLabel'),
                    result: _lastResult!.phraseTask!,
                    showMore: _showMorePhraseParams,
                    onToggleShowMore: () => setState(() => _showMorePhraseParams = !_showMorePhraseParams),
                  ),
                ],
              ],
            ],
          ),
        ),
      ),
      ),
      ),
    );
  }
}

class _GaugePainter extends CustomPainter {
  final double hcValue; // 0.0 - 1.0, probability healthy
  final double pdValue; // 0.0 - 1.0, probability PD
  final Color hcColor;
  final Color pdColor;

  const _GaugePainter({
    required this.hcValue,
    required this.pdValue,
    required this.hcColor,
    required this.pdColor,
  });

  static const double _strokeWidth = 14;
  static const double _startAngle = math.pi; // 9 o'clock
  static const double _sweep = math.pi; // half circle, through 12 to 3 o'clock

  @override
  void paint(Canvas canvas, Size size) {
    final rect = Rect.fromLTWH(
      _strokeWidth / 2,
      _strokeWidth / 2,
      size.width - _strokeWidth,
      size.width - _strokeWidth,
    );

    final track = Paint()
      ..color = _stroke
      ..strokeWidth = _strokeWidth
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.round;
    canvas.drawArc(rect, _startAngle, _sweep, false, track);

    final hcFraction = hcValue.clamp(0.0, 1.0);
    final pdFraction = pdValue.clamp(0.0, 1.0);

    final hcPaint = Paint()
      ..color = hcColor
      ..strokeWidth = _strokeWidth
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.butt;
    canvas.drawArc(rect, _startAngle, _sweep * hcFraction, false, hcPaint);

    final pdPaint = Paint()
      ..color = pdColor
      ..strokeWidth = _strokeWidth
      ..style = PaintingStyle.stroke
      ..strokeCap = StrokeCap.butt;
    canvas.drawArc(rect, _startAngle + _sweep * hcFraction, _sweep * pdFraction, false, pdPaint);
  }

  @override
  bool shouldRepaint(covariant _GaugePainter oldDelegate) =>
      oldDelegate.hcValue != hcValue ||
      oldDelegate.pdValue != pdValue ||
      oldDelegate.hcColor != hcColor ||
      oldDelegate.pdColor != pdColor;
}
