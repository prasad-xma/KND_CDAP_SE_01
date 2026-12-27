import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:neurovox/core/i18n/language_controller.dart';
import 'package:neurovox/core/models/ddk_result.dart';
import 'package:neurovox/features/phonation/phonation_test_screen.dart';
import 'package:neurovox/screens/home_screen.dart';
import 'package:neurovox/screens/reports_screen.dart';
import 'package:neurovox/screens/speech_motor_test_screen.dart';

const ddkResult = DdkResult(
  paResult: DdkRecordingResult(
    filename: 'pa.wav', task: 'D1/pa', predictedClass: 'HC', pdProbability: 0.2,
  ),
  taResult: DdkRecordingResult(
    filename: 'ta.wav', task: 'D2/ta', predictedClass: 'HC', pdProbability: 0.4,
  ),
  meanPdProbability: 0.3,
  combinedPrediction: 'HC',
  interpretationNote: 'Experimental screening output',
);

Finder motorStep() => find.ancestor(
  of: find.text(tr('stepMotorTitle')),
  matching: find.byType(IntrinsicHeight),
);

void main() {
  setUp(() => LanguageController.instance.setAppLanguage(AppLanguage.english));

  testWidgets('Guided motor step opens PA/TA and successful output unlocks Analysis', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: HomeScreen()));
    await tester.ensureVisible(find.text(tr('stepStartTaskTitle')));
    await tester.tap(find.text(tr('stepStartTaskTitle')));
    await tester.pump();
    await tester.ensureVisible(find.text(tr('stepPhonationTitle')).first);
    await tester.tap(find.text(tr('stepPhonationTitle')).first);
    await tester.pump();
    tester.widget<PhonationTestScreen>(find.byType(PhonationTestScreen)).onClose!();
    await tester.pump();
    await tester.ensureVisible(find.text(tr('stepMotorTitle')));
    expect(find.descendant(of: motorStep(), matching: find.byIcon(Icons.check_rounded)), findsNothing);
    await tester.tap(find.text(tr('stepMotorTitle')));
    await tester.pump();
    final screen = tester.widget<SpeechMotorTestScreen>(find.byType(SpeechMotorTestScreen));
    final screenState = tester.state(find.byType(SpeechMotorTestScreen));
    expect(find.text(tr('startPaTask')), findsOneWidget);
    expect(find.text(tr('closeButton')), findsNothing);

    // Exercise the public completion callback with a successful API-shaped result.
    screen.onResult!(ddkResult);
    await tester.pump();
    expect(tester.state(find.byType(SpeechMotorTestScreen)), same(screenState));
    await tester.tap(find.byIcon(Icons.home_outlined));
    await tester.pump();
    await tester.ensureVisible(find.text(tr('stepMotorTitle')));
    expect(find.descendant(of: motorStep(), matching: find.byIcon(Icons.check_rounded)), findsOneWidget);
    await tester.ensureVisible(find.text(tr('stepAnalysisTitle')));
    await tester.tap(find.text(tr('stepAnalysisTitle')));
    await tester.pump();
    final reports = tester.widget<ReportsScreen>(find.byType(ReportsScreen));
    expect(reports.speechMotorResult!.prediction, 'HC');
    expect(reports.speechMotorResult!.probabilityPd, 0.3);
  });

  testWidgets('Motor tab completion supplies Reports and marks only the motor task complete', (tester) async {
    await tester.pumpWidget(const MaterialApp(home: HomeScreen()));
    await tester.tap(find.byIcon(Icons.settings_voice_outlined));
    await tester.pump();
    final screen = tester.widget<SpeechMotorTestScreen>(find.byType(SpeechMotorTestScreen));
    screen.onResult!(ddkResult);
    await tester.pump();
    screen.onViewReport!();
    await tester.pump();
    final reports = tester.widget<ReportsScreen>(find.byType(ReportsScreen));
    expect(reports.phonationResult, isNull);
    expect(reports.speechMotorResult!.probabilityPd, 0.3);
    await tester.tap(find.byIcon(Icons.home_outlined));
    await tester.pump();
    await tester.ensureVisible(find.text(tr('stepMotorTitle')));
    expect(find.descendant(of: motorStep(), matching: find.byIcon(Icons.check_rounded)), findsOneWidget);
  });
}
