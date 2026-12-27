import 'dart:async';
import 'dart:io';

import 'package:flutter/material.dart';
import '../core/theme/app_colors.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:record/record.dart';

import '../core/i18n/language_controller.dart';
import '../core/models/ddk_result.dart';
import '../core/services/ddk_api_service.dart';
import '../core/widgets/language_toggle_button.dart';
import '../features/acoustic_noise/quality_gate.dart';

Color get _background => AppColors.bg;
Color get _surface => AppColors.surfaceRaised;
Color get _border => AppColors.stroke;
Color get _accent => AppColors.accent;
Color get _text => AppColors.textPrimary;
Color get _muted => AppColors.textSecondary;

class SpeechMotorTestScreen extends StatefulWidget {
  final VoidCallback? onClose;
  final ValueChanged<DdkResult>? onResult;
  final VoidCallback? onViewReport;

  const SpeechMotorTestScreen({super.key, this.onClose, this.onResult, this.onViewReport});

  @override
  State<SpeechMotorTestScreen> createState() => _SpeechMotorTestScreenState();
}

class _SpeechMotorTestScreenState extends State<SpeechMotorTestScreen> {
  final AudioRecorder _recorder = AudioRecorder();
  Timer? _timer;
  bool _isRecording = false;
  bool _isProcessing = false;
  bool _isInstructionCountdown = false;
  int _secondsRemaining = 6;
  int _instructionSecondsRemaining = 5;
  String _task = 'pa';
  String? _paPath;
  String? _error;
  DdkResult? _result;

  @override
  void dispose() {
    _timer?.cancel();
    _recorder.dispose();
    super.dispose();
  }

  Future<String> _recordingPath(String task) async {
    final directory = Directory.systemTemp;
    return '${directory.path}${Platform.pathSeparator}ddk_${task}_${DateTime.now().millisecondsSinceEpoch}.wav';
  }

  Future<void> _startRecording() async {
    final permission = await Permission.microphone.request();
    if (!permission.isGranted || !await _recorder.hasPermission()) {
      setState(() => _error = 'Microphone permission is required.');
      return;
    }

    final path = await _recordingPath(_task);
    await _recorder.start(
      const RecordConfig(
        encoder: AudioEncoder.wav,
        sampleRate: 44100,
        numChannels: 1,
      ),
      path: path,
    );
    setState(() {
      _isRecording = true;
      _secondsRemaining = 6;
      _error = null;
    });
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (_secondsRemaining <= 1) {
        timer.cancel();
        _stopRecording();
      } else {
        setState(() => _secondsRemaining--);
      }
    });
  }

  void _beginTask() {
    if (_isInstructionCountdown || _isRecording || _isProcessing) return;
    setState(() {
      _isInstructionCountdown = true;
      _instructionSecondsRemaining = 5;
      _error = null;
    });
    _timer?.cancel();
    _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
      if (_instructionSecondsRemaining <= 1) {
        timer.cancel();
        _timer = null;
        if (!mounted) return;
        setState(() => _isInstructionCountdown = false);
        _startRecording();
      } else if (mounted) {
        setState(() => _instructionSecondsRemaining--);
      }
    });
  }

  Future<void> _stopRecording() async {
    _timer?.cancel();
    _timer = null;
    final path = await _recorder.stop();
    if (!mounted) return;
    setState(() => _isRecording = false);
    if (path == null) {
      setState(() => _error = 'Recording failed. Please try again.');
      return;
    }
    if (_task == 'pa') {
      setState(() {
        _paPath = path;
        _task = 'ta';
        _error = null;
      });
      _beginTask();
    } else {
      await _submit(path);
    }
  }

  Future<void> _submit(String taPath) async {
    final paPath = _paPath;
    if (paPath == null) {
      setState(
        () => _error = 'The pa recording is missing. Please restart the test.',
      );
      return;
    }
    setState(() {
      _isProcessing = true;
      _error = null;
    });
    try {
      // Component 1: both takes must pass the quality gate before Component 3
      // scores them. A rejection throws QualityGateRejected, whose message
      // tells the user how to re-record.
      await QualityGate.check(
        task: QualityTask.ddk,
        filePath: paPath,
        filename: 'ddk_pa.wav',
      );
      await QualityGate.check(
        task: QualityTask.ddk,
        filePath: taPath,
        filename: 'ddk_ta.wav',
      );

      final result = await DdkApiService.screenDualRecording(
        paFilePath: paPath,
        taFilePath: taPath,
      );
      if (!mounted) return;
      setState(() {
        _result = result;
        _isProcessing = false;
      });
      widget.onResult?.call(result);
      await _deleteTemporaryFiles(paPath, taPath);
    } catch (error) {
      if (!mounted) return;
      // Both recordings are deleted below, so start again from "pa".
      setState(() {
        _isProcessing = false;
        _error = error.toString();
        _task = 'pa';
        _paPath = null;
      });
      await _deleteTemporaryFiles(paPath, taPath);
    }
  }

  Future<void> _deleteTemporaryFiles(String paPath, String taPath) async {
    for (final path in [paPath, taPath]) {
      final file = File(path);
      if (await file.exists()) await file.delete();
    }
  }

  void _restart() {
    setState(() {
      _task = 'pa';
      _paPath = null;
      _result = null;
      _error = null;
      _isInstructionCountdown = false;
    });
  }

  @override
  Widget build(BuildContext context) {
    final result = _result;
    return ListenableBuilder(
      listenable: appSettings,
      builder: (context, _) => ColoredBox(
        color: _background,
        child: SingleChildScrollView(
          physics: const BouncingScrollPhysics(),
          padding: const EdgeInsets.fromLTRB(20, 18, 20, 28),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              _header(),
              const SizedBox(height: 24),
              if (result == null) ...[
                _intro(),
                const SizedBox(height: 16),
                _taskCard(
                  'pa',
                  '01',
                  tr('ddkPaTaskTitle'),
                  tr('ddkPaTaskInstruction'),
                ),
                const SizedBox(height: 10),
                _taskCard(
                  'ta',
                  '02',
                  tr('ddkTaTaskTitle'),
                  tr('ddkTaTaskInstruction'),
                ),
                const SizedBox(height: 18),
                if (_isRecording || _isInstructionCountdown || _isProcessing)
                  _activePanel(),
              ] else
                _results(result),
              if (_error != null) ...[
                const SizedBox(height: 14),
                _errorPanel(_error!),
              ],
              const SizedBox(height: 16),
              if (!_isRecording && !_isInstructionCountdown && !_isProcessing)
                _actionButton(),
            ],
          ),
        ),
      ),
    );
  }

  Widget _header() => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      Row(
        mainAxisAlignment: MainAxisAlignment.end,
        children: [
          LanguageToggleButton(
            activeColor: Color(0xFF0C9388),
            inactiveColor: _muted,
            backgroundColor: _surface,
          ),
          if (widget.onClose != null) ...[
            const SizedBox(width: 8),
            IconButton(
              onPressed: widget.onClose,
              icon: Icon(Icons.close_rounded, color: _muted),
              tooltip: MaterialLocalizations.of(context).closeButtonTooltip,
            ),
          ],
        ],
      ),
      const SizedBox(height: 20),
      Text(
        tr('motorTitle'),
        style: TextStyle(
          color: _text,
          fontSize: 26,
          fontWeight: FontWeight.w800,
          height: 1.15,
        ),
      ),
      const SizedBox(height: 6),
      Text(
        tr('motorSubtitle'),
        style: TextStyle(color: _muted, fontSize: 14, height: 1.4),
      ),
    ],
  );

  Widget _intro() => Row(
    children: [
      Icon(Icons.graphic_eq_rounded, color: _accent, size: 22),
      const SizedBox(width: 9),
      Expanded(
        child: Text(
          tr('ddkTwoRecordings'),
          style: TextStyle(
            color: _text,
            fontSize: 15,
            fontWeight: FontWeight.w700,
          ),
        ),
      ),
    ],
  );

  Widget _taskCard(
    String task,
    String number,
    String title,
    String description,
  ) {
    final done = task == 'pa' && _paPath != null;
    final active = _task == task && !done;
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(16),
      decoration: BoxDecoration(
        color: _surface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: active ? _accent : _border),
      ),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Container(
            width: 38,
            height: 38,
            alignment: Alignment.center,
            decoration: BoxDecoration(
              color: active || done
                  ? _accent.withValues(alpha: 0.14)
                  : _background,
              borderRadius: BorderRadius.circular(12),
            ),
            child: done
                ? Icon(Icons.check_rounded, color: _accent, size: 21)
                : Text(
                    number,
                    style: TextStyle(
                      color: active ? _accent : _muted,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
          ),
          const SizedBox(width: 12),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: TextStyle(
                    color: _text,
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                const SizedBox(height: 4),
                Text(
                  description,
                  style: TextStyle(color: _muted, height: 1.4),
                ),
                if (done) ...[
                  const SizedBox(height: 8),
                  Text(
                    tr('ddkCaptured'),
                    style: TextStyle(
                      color: _accent,
                      fontSize: 12,
                      fontWeight: FontWeight.w700,
                    ),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _activePanel() {
    final countdown = _isInstructionCountdown;
    final seconds = countdown
        ? _instructionSecondsRemaining
        : _secondsRemaining;
    final title = _isProcessing
        ? tr('ddkAnalyzing')
        : countdown
        ? tr('ddkGetReady')
        : '${tr('ddkRecordingPrefix')} ${_task.toUpperCase()}';
    return _panel(
      color: _accent.withValues(alpha: 0.09),
      borderColor: _accent.withValues(alpha: 0.35),
      child: Row(
        children: [
          if (_isProcessing)
            SizedBox(
              width: 44,
              height: 44,
              child: CircularProgressIndicator(color: _accent, strokeWidth: 3),
            )
          else
            SizedBox(
              width: 48,
              height: 48,
              child: Stack(
                alignment: Alignment.center,
                children: [
                  CircularProgressIndicator(
                    value: seconds / (countdown ? 5 : 6),
                    color: _accent,
                    backgroundColor: _border,
                    strokeWidth: 3,
                  ),
                  Text(
                    '$seconds',
                    style: TextStyle(
                      color: _text,
                      fontSize: 20,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                ],
              ),
            ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  title,
                  style: TextStyle(
                    color: _text,
                    fontSize: 16,
                    fontWeight: FontWeight.w700,
                  ),
                ),
                if (!_isProcessing) ...[
                  const SizedBox(height: 3),
                  Text(
                    countdown
                        ? tr('ddkStartsAutomatically')
                        : tr('ddkKeepRepeating'),
                    style: TextStyle(color: _muted, fontSize: 13),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _results(DdkResult result) => Column(
    crossAxisAlignment: CrossAxisAlignment.start,
    children: [
      _panel(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              tr('ddkResultTitle'),
              style: TextStyle(
                color: _text,
                fontSize: 18,
                fontWeight: FontWeight.w800,
              ),
            ),
            const SizedBox(height: 5),
            Text(
              tr('ddkChartSubtitle'),
              style: TextStyle(color: _muted, fontSize: 13),
            ),
            const SizedBox(height: 24),
            _probabilityBar(tr('ddkPaTaskTitle'), result.paResult),
            const SizedBox(height: 20),
            _probabilityBar(tr('ddkTaTaskTitle'), result.taResult),
            const SizedBox(height: 10),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text('0%', style: TextStyle(color: _muted, fontSize: 11)),
                Text('50%', style: TextStyle(color: _muted, fontSize: 11)),
                Text('100%', style: TextStyle(color: _muted, fontSize: 11)),
              ],
            ),
          ],
        ),
      ),
      const SizedBox(height: 12),
      _panel(
        color: _accent.withValues(alpha: 0.11),
        borderColor: _accent.withValues(alpha: 0.35),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              tr('meanPdProbability'),
              style: TextStyle(
                color: _muted,
                fontSize: 13,
                fontWeight: FontWeight.w600,
              ),
            ),
            const SizedBox(height: 5),
            Text(
              '${_percent(result.meanPdProbability)}%',
              style: TextStyle(
                color: _accent,
                fontSize: 34,
                fontWeight: FontWeight.w800,
              ),
            ),
            const SizedBox(height: 6),
            Text(
              tr('ddkDescriptiveNote'),
              style: TextStyle(color: _muted, height: 1.4),
            ),
          ],
        ),
      ),
      const SizedBox(height: 14),
      Text(
        result.interpretationNote,
        style: TextStyle(color: _muted, fontSize: 13, height: 1.45),
      ),
      if (widget.onViewReport != null) ...[
        const SizedBox(height: 16),
        SizedBox(
          width: double.infinity,
          child: OutlinedButton.icon(
            onPressed: widget.onViewReport,
            icon: const Icon(Icons.analytics_outlined),
            label: Text(tr('closeButton')),
            style: OutlinedButton.styleFrom(foregroundColor: _accent),
          ),
        ),
      ],
    ],
  );

  Widget _probabilityBar(String label, DdkRecordingResult result) {
    final value = result.pdProbability.clamp(0.0, 1.0);
    return Semantics(
      label:
          '$label: ${_percent(result.pdProbability)}% ${tr('ddkPdProbability')}',
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  label,
                  style: TextStyle(
                    color: _text,
                    fontSize: 14,
                    fontWeight: FontWeight.w700,
                  ),
                ),
              ),
              Text(
                '${_percent(result.pdProbability)}%',
                style: TextStyle(
                  color: _accent,
                  fontSize: 16,
                  fontWeight: FontWeight.w800,
                ),
              ),
            ],
          ),
          const SizedBox(height: 8),
          SizedBox(
            height: 14,
            child: LayoutBuilder(
              builder: (context, constraints) => Stack(
                children: [
                  Container(
                    decoration: BoxDecoration(
                      color: _border,
                      borderRadius: BorderRadius.circular(20),
                    ),
                  ),
                  Container(
                    width: constraints.maxWidth * value,
                    decoration: BoxDecoration(
                      color: _accent,
                      borderRadius: BorderRadius.circular(20),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _panel({
    required Widget child,
    Color? color,
    Color? borderColor,
  }) => Container(
    width: double.infinity,
    padding: const EdgeInsets.all(20),
    decoration: BoxDecoration(
      color: color ?? _surface,
      borderRadius: BorderRadius.circular(20),
      border: Border.all(color: borderColor ?? _border),
    ),
    child: child,
  );

  Widget _errorPanel(String message) => Container(
    width: double.infinity,
    padding: const EdgeInsets.all(14),
    decoration: BoxDecoration(
      color: AppColors.danger.withValues(alpha: 0.12),
      borderRadius: BorderRadius.circular(14),
      border: Border.all(color: AppColors.danger.withValues(alpha: 0.45)),
    ),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(
          Icons.error_outline_rounded,
          color: AppColors.danger,
          size: 20,
        ),
        const SizedBox(width: 10),
        Expanded(
          child: Text(
            message,
            style: TextStyle(color: AppColors.textPrimary, height: 1.4),
          ),
        ),
      ],
    ),
  );

  Widget _actionButton() {
    final hasResult = _result != null;
    return SizedBox(
      width: double.infinity,
      height: 52,
      child: FilledButton.icon(
        onPressed: hasResult ? _restart : _beginTask,
        icon: Icon(hasResult ? Icons.refresh_rounded : Icons.mic_rounded),
        label: Text(
          hasResult
              ? tr('recordAgain')
              : _task == 'pa'
              ? tr('startPaTask')
              : tr('startTaTask'),
        ),
        style: FilledButton.styleFrom(
          backgroundColor: _accent,
          foregroundColor: _background,
          shape: RoundedRectangleBorder(
            borderRadius: BorderRadius.circular(15),
          ),
          textStyle: const TextStyle(fontSize: 15, fontWeight: FontWeight.w800),
        ),
      ),
    );
  }

  String _percent(double value) => (value * 100).toStringAsFixed(1);
}
