import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import '../models/phonation_result.dart';

/// The server could not find 2 s of steady "aaa" in the take
/// (422 with X-Phonation-Error: vowel_too_short). [message] is user-facing.
class VowelTooShortException implements Exception {
  final String message;
  const VowelTooShortException(this.message);

  @override
  String toString() => message;
}

/// The server found no voice at all in the take
/// (422 with X-Phonation-Error: no_voice). [message] is user-facing.
class NoVoiceException implements Exception {
  final String message;
  const NoVoiceException(this.message);

  @override
  String toString() => message;
}

class PhonationApiService {
  /// After this many takes in a row where "aaa" could not be held long enough
  /// (or no voice was heard at all), the screens stop asking for retries and
  /// report it instead: being unable to sustain a vowel is itself something a
  /// clinician should look at, and silently withholding a result would hide
  /// exactly the people who most need one.
  static const int maxShortVowelAttempts = 3;
  static const int maxNoVoiceAttempts = 3;

  /// Component 1's gate reason code for a take with no voice in it; counted
  /// the same as this server's no_voice error.
  static const String noVoiceReason = 'no_voice';

  // Laptop address. Default works for Chrome/desktop on the same machine.
  // On a phone: flutter run --dart-define=API_HOST=<laptop-wifi-ip>
  static const String _host = String.fromEnvironment('API_HOST', defaultValue: '127.0.0.1');
  // Hosted server: flutter run --dart-define=API_BASE=https://<server-name>
  // (the reverse proxy serves Component 2 under /c2). Empty = laptop ports.
  static const String _apiBase = String.fromEnvironment('API_BASE');
  static const String baseUrl = _apiBase == '' ? 'http://$_host:8000' : '$_apiBase/c2';

  static Future<PhonationResult> screenVowelRecording(
    String filePath, {
    bool extractVowelSegment = false,
  }) async {
    final request = http.MultipartRequest('POST', Uri.parse('$baseUrl/phonation/screen'))
      ..fields['extract_vowel_segment'] = extractVowelSegment.toString()
      ..files.add(await http.MultipartFile.fromPath('audio', filePath));
    return _sendAndParse(request);
  }

  static Future<PhonationResult> screenVowelRecordingBytes(
    List<int> bytes, {
    String filename = 'recording.wav',
    bool extractVowelSegment = false,
  }) async {
    final request = http.MultipartRequest('POST', Uri.parse('$baseUrl/phonation/screen'))
      ..fields['extract_vowel_segment'] = extractVowelSegment.toString()
      ..files.add(http.MultipartFile.fromBytes('audio', bytes, filename: filename));
    return _sendAndParse(request);
  }

  static Future<PhonationDualResult> screenDualRecording({
    required String vowelFilePath,
    required String phraseFilePath,
  }) async {
    final request = http.MultipartRequest('POST', Uri.parse('$baseUrl/phonation/screen_dual'))
      ..files.add(await http.MultipartFile.fromPath('vowel_audio', vowelFilePath))
      ..files.add(await http.MultipartFile.fromPath('phrase_audio', phraseFilePath));
    return _sendAndParseDual(request);
  }

  static Future<PhonationDualResult> screenDualRecordingBytes({
    required List<int> vowelBytes,
    required List<int> phraseBytes,
    String vowelFilename = 'vowel_recording.wav',
    String phraseFilename = 'phrase_recording.wav',
  }) async {
    final request = http.MultipartRequest('POST', Uri.parse('$baseUrl/phonation/screen_dual'))
      ..files.add(http.MultipartFile.fromBytes('vowel_audio', vowelBytes, filename: vowelFilename))
      ..files.add(http.MultipartFile.fromBytes('phrase_audio', phraseBytes, filename: phraseFilename));
    return _sendAndParseDual(request);
  }

  static Future<PhonationMultiResult> screenVowelMulti(List<String> filePaths) async {
    final request = http.MultipartRequest('POST', Uri.parse('$baseUrl/phonation/screen_vowel_multi'));
    for (final path in filePaths) {
      request.files.add(await http.MultipartFile.fromPath('audio_files', path));
    }
    return _sendAndParseMulti(request);
  }

  static Future<PhonationMultiResult> screenVowelMultiBytes(List<List<int>> byteLists) async {
    final request = http.MultipartRequest('POST', Uri.parse('$baseUrl/phonation/screen_vowel_multi'));
    for (var i = 0; i < byteLists.length; i++) {
      request.files.add(http.MultipartFile.fromBytes('audio_files', byteLists[i], filename: 'vowel_$i.wav'));
    }
    return _sendAndParseMulti(request);
  }

  static Future<PhonationResult> _sendAndParse(http.MultipartRequest request) async {
    final json = await _send(request);
    return PhonationResult.fromJson(json);
  }

  static Future<PhonationDualResult> _sendAndParseDual(http.MultipartRequest request) async {
    final json = await _send(request);
    return PhonationDualResult.fromJson(json);
  }

  static Future<PhonationMultiResult> _sendAndParseMulti(http.MultipartRequest request) async {
    final json = await _send(request);
    return PhonationMultiResult.fromJson(json);
  }

  static Future<Map<String, dynamic>> _send(http.MultipartRequest request) async {
    final http.StreamedResponse streamed;
    try {
      streamed = await request.send().timeout(const Duration(seconds: 60));
    } on SocketException {
      throw Exception(
        'Could not reach the server at $baseUrl. Is the FastAPI server running '
        '(uvicorn component2_phonation.api:app --host 0.0.0.0 --port 8000), and is '
        'baseUrl in phonation_api_service.dart set correctly for how you\'re running the app?',
      );
    } on http.ClientException catch (e) {
      throw Exception(
        'Could not reach the server at $baseUrl ($e). If running in Chrome, check the '
        'server is up and that baseUrl matches (http://127.0.0.1:8000 for a local server).',
      );
    }

    final response = await http.Response.fromStream(streamed);

    // 422 = the recording itself was unusable (e.g. "aaa" held < 2 s, no voice).
    // Its "detail" is written for the user, so show just that.
    if (response.statusCode == 422) {
      String? detail;
      try {
        final body = jsonDecode(response.body);
        if (body is Map && body['detail'] is String) detail = body['detail'] as String;
      } on FormatException {
        detail = null;
      }
      if (response.headers['x-phonation-error'] == 'no_voice') {
        throw NoVoiceException(detail ?? 'No voice was detected in the recording.');
      }
      if (response.headers['x-phonation-error'] == 'vowel_too_short') {
        throw VowelTooShortException(
          detail ?? 'The "aaa" sound was too short. Please hold it steadily until the recording stops.',
        );
      }
      throw Exception(detail ?? 'The recording could not be analysed. Please record again.');
    }
    if (response.statusCode != 200) {
      throw Exception('Server error (${response.statusCode}): ${response.body}');
    }

    return jsonDecode(response.body) as Map<String, dynamic>;
  }
}
