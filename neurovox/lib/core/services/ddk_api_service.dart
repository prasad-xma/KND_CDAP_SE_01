import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;

import '../models/ddk_result.dart';

class DdkApiService {
  // Port 8002: 8000 is Component 2 (phonation), 8001 is Component 1 (quality gate).
  // Same API_HOST define as the other services, so one flag points the phone
  // at the laptop: flutter run --dart-define=API_HOST=<laptop-wifi-ip>
  static const String _host = String.fromEnvironment('API_HOST', defaultValue: '127.0.0.1');
  static const String _apiBase = String.fromEnvironment('API_BASE');
  static const String baseUrl = String.fromEnvironment(
    'DDK_API_BASE_URL',
    // Hosted server: --dart-define=API_BASE=https://<server-name> (Component 3 under /c3).
    defaultValue: _apiBase == '' ? 'http://$_host:8002' : '$_apiBase/c3',
  );

  static Future<DdkResult> screenDualRecording({
    required String paFilePath,
    required String taFilePath,
  }) async {
    final request =
        http.MultipartRequest('POST', Uri.parse('$baseUrl/ddk/screen_dual'))
          ..files.add(await http.MultipartFile.fromPath('pa_audio', paFilePath))
          ..files.add(
            await http.MultipartFile.fromPath('ta_audio', taFilePath),
          );

    try {
      final streamed = await request.send().timeout(
        const Duration(seconds: 60),
      );
      final response = await http.Response.fromStream(streamed);
      if (response.statusCode != 200) {
        throw Exception(
          'DDK server error (${response.statusCode}): ${response.body}',
        );
      }
      return DdkResult.fromJson(
        jsonDecode(response.body) as Map<String, dynamic>,
      );
    } on SocketException {
      throw Exception(
        'Could not reach the Component 3 server at $baseUrl. '
        'Start uvicorn component3_ddk.api:app on port 8002 and verify that '
        'the phone can reach this address.',
      );
    } on http.ClientException catch (error) {
      throw Exception('Could not reach the Component 3 server: $error');
    }
  }
}
