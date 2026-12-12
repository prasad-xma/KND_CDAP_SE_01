import 'ddk_result.dart';

class SpeechMotorResult {
  final String prediction;
  final double probabilityPd;
  final double probabilityHc;
  final bool isPlaceholder;

  const SpeechMotorResult({
    required this.prediction,
    required this.probabilityPd,
    required this.probabilityHc,
    this.isPlaceholder = false,
  });

  factory SpeechMotorResult.placeholder() {
    return const SpeechMotorResult(
      prediction: 'PD',
      probabilityPd: 0.5,
      probabilityHc: 0.5,
      isPlaceholder: true,
    );
  }

  /// Component 3's real output (mean of the "pa" and "ta" takes) as the
  /// speech-motor score that Reports and RiskFusion read.
  factory SpeechMotorResult.fromDdk(DdkResult ddk) {
    return SpeechMotorResult(
      prediction: ddk.combinedPrediction,
      probabilityPd: ddk.meanPdProbability,
      probabilityHc: 1 - ddk.meanPdProbability,
    );
  }

  bool get isPd => prediction == 'PD';
}
