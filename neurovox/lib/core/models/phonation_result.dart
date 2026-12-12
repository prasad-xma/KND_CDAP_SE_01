class PhonationResult {
  final String prediction;
  final double probabilityPd;
  final double probabilityHc;
  final Map<String, double> features;

  final bool extractionUsed;
  final double? segmentStartSeconds;
  final double? segmentEndSeconds;
  final double? segmentDurationSeconds;

  final String modelUsed;

  const PhonationResult({
    required this.prediction,
    required this.probabilityPd,
    required this.probabilityHc,
    this.features = const {},
    this.extractionUsed = false,
    this.segmentStartSeconds,
    this.segmentEndSeconds,
    this.segmentDurationSeconds,
    this.modelUsed = 'phone_only_preprocessed',
  });

  factory PhonationResult.fromJson(Map<String, dynamic> json) {
    return PhonationResult(
      prediction: json['prediction'] as String,
      probabilityPd: (json['probability_pd'] as num).toDouble(),
      probabilityHc: (json['probability_hc'] as num).toDouble(),
      features: (json['features'] as Map<String, dynamic>?)
              ?.map((k, v) => MapEntry(k, (v as num).toDouble())) ??
          const {},
      extractionUsed: json['extraction_used'] as bool? ?? false,
      segmentStartSeconds: (json['segment_start_seconds'] as num?)?.toDouble(),
      segmentEndSeconds: (json['segment_end_seconds'] as num?)?.toDouble(),
      segmentDurationSeconds: (json['segment_duration_seconds'] as num?)?.toDouble(),
      modelUsed: json['model_used'] as String? ?? 'phone_only_preprocessed',
    );
  }

  bool get isPd => prediction == 'PD';
}

class PhonationDualResult {
  final String prediction;
  final double probabilityPd;
  final double probabilityHc;
  final PhonationResult vowelTask;
  final PhonationResult? phraseTask;
  final bool noVoiceDetected;

  /// The person tried several times but could not hold "aaa" for the 2 s the
  /// model needs. There is no PD/HC score: the probabilities are placeholders
  /// and must not be shown or fused (see [hasScore]).
  final bool couldNotHoldVowel;

  const PhonationDualResult({
    required this.prediction,
    required this.probabilityPd,
    required this.probabilityHc,
    required this.vowelTask,
    this.phraseTask,
    this.noVoiceDetected = false,
    this.couldNotHoldVowel = false,
  });

  /// False when there is no real model score to show or fuse.
  bool get hasScore => !couldNotHoldVowel && !noVoiceDetected;

  factory PhonationDualResult.fromJson(Map<String, dynamic> json) {
    return PhonationDualResult(
      prediction: json['prediction'] as String,
      probabilityPd: (json['probability_pd'] as num).toDouble(),
      probabilityHc: (json['probability_hc'] as num).toDouble(),
      vowelTask: PhonationResult.fromJson(json['vowel_task'] as Map<String, dynamic>),
      phraseTask: json['phrase_task'] != null
          ? PhonationResult.fromJson(json['phrase_task'] as Map<String, dynamic>)
          : null,
    );
  }

  /// No voice was heard in several tries. Like [couldNotHoldVowel] there is no
  /// score (it used to be reported as 100% PD, which then went into fusion).
  factory PhonationDualResult.noVoiceDetected() {
    const placeholder = PhonationResult(prediction: 'NONE', probabilityPd: 0.0, probabilityHc: 0.0);
    return const PhonationDualResult(
      prediction: 'NONE',
      probabilityPd: 0.0,
      probabilityHc: 0.0,
      vowelTask: placeholder,
      noVoiceDetected: true,
    );
  }

  factory PhonationDualResult.couldNotHoldVowel() {
    const placeholder = PhonationResult(prediction: 'NONE', probabilityPd: 0.0, probabilityHc: 0.0);
    return const PhonationDualResult(
      prediction: 'NONE',
      probabilityPd: 0.0,
      probabilityHc: 0.0,
      vowelTask: placeholder,
      couldNotHoldVowel: true,
    );
  }

  factory PhonationDualResult.vowelOnly(PhonationResult vowelTask) {
    return PhonationDualResult(
      prediction: vowelTask.prediction,
      probabilityPd: vowelTask.probabilityPd,
      probabilityHc: vowelTask.probabilityHc,
      vowelTask: vowelTask,
    );
  }

  bool get isPd => prediction == 'PD';
}

class PhonationMultiResult {
  final String prediction;
  final double probabilityPd;
  final double probabilityHc;
  final List<PhonationResult> recordings;

  const PhonationMultiResult({
    required this.prediction,
    required this.probabilityPd,
    required this.probabilityHc,
    required this.recordings,
  });

  factory PhonationMultiResult.fromJson(Map<String, dynamic> json) {
    return PhonationMultiResult(
      prediction: json['prediction'] as String,
      probabilityPd: (json['probability_pd'] as num).toDouble(),
      probabilityHc: (json['probability_hc'] as num).toDouble(),
      recordings: (json['recordings'] as List)
          .map((r) => PhonationResult.fromJson(r as Map<String, dynamic>))
          .toList(),
    );
  }

  bool get isPd => prediction == 'PD';

  PhonationResult toAveragedResult() {
    final Map<String, double> avgFeatures = {};
    if (recordings.isNotEmpty) {
      for (final key in recordings.first.features.keys) {
        final sum = recordings.fold<double>(0, (acc, r) => acc + (r.features[key] ?? 0));
        avgFeatures[key] = sum / recordings.length;
      }
    }
    return PhonationResult(
      prediction: prediction,
      probabilityPd: probabilityPd,
      probabilityHc: probabilityHc,
      features: avgFeatures,
      extractionUsed: true,
      modelUsed: recordings.isNotEmpty ? recordings.first.modelUsed : 'phone_only_preprocessed',
    );
  }
}
