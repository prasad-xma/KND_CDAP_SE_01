
library;

enum RiskTier { low, moderate, high }

class FusionResult {
  final double fusedProbabilityPd;
  final RiskTier tier;
  final bool concordant;

  const FusionResult({
    required this.fusedProbabilityPd,
    required this.tier,
    required this.concordant,
  });
}

class RiskFusion {
  // Equal weights: the speech-motor score now comes from Component 3's real
  // DDK model (it used to be a 0.5 placeholder, which is why it had 0.3).
  // A plain average matches the backend's screening/predict_screening.py,
  // so the app and the backend give the same fused score.
  static const double phonationWeight = 0.5;
  static const double motorWeight = 0.5;

  static const double lowRiskCutoff = 0.35;
  static const double highRiskCutoff = 0.65;

  static FusionResult compute({
    required double phonationProbabilityPd,
    required double motorProbabilityPd,
  }) {
    final double weightSum = phonationWeight + motorWeight;
    final double fused =
        (phonationWeight * phonationProbabilityPd + motorWeight * motorProbabilityPd) / weightSum;

    final RiskTier tier = fused < lowRiskCutoff
        ? RiskTier.low
        : (fused > highRiskCutoff ? RiskTier.high : RiskTier.moderate);

    final bool concordant = (phonationProbabilityPd >= 0.5) == (motorProbabilityPd >= 0.5);

    return FusionResult(fusedProbabilityPd: fused, tier: tier, concordant: concordant);
  }
}
