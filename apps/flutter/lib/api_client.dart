import 'dart:convert';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

class ApiException implements Exception {
  const ApiException(this.message, this.statusCode);

  final String message;
  final int statusCode;

  @override
  String toString() => message;
}

class StoryLoomApi {
  StoryLoomApi({http.Client? client, FlutterSecureStorage? storage})
      : _client = client ?? http.Client(),
        storage = storage ?? const FlutterSecureStorage();

  static const String _configuredBaseUrl = String.fromEnvironment(
    'STORYLOOM_API_URL',
    defaultValue: 'http://10.0.2.2:8000/api',
  );

  final http.Client _client;
  final FlutterSecureStorage storage;

  String get baseUrl => _configuredBaseUrl.replaceFirst(RegExp(r'/+$'), '');

  Future<void> register({
    required String username,
    required String email,
    required String password,
  }) async {
    await requestJson('POST', 'auth/register/', body: {
      'username': username,
      'email': email,
      'password': password,
    }, authenticated: false);
  }

  Future<void> login(String username, String password) async {
    final result = await requestJson('POST', 'auth/token/', body: {
      'username': username,
      'password': password,
    }, authenticated: false) as Map<String, dynamic>;
    await storage.write(key: 'storyloom_access', value: result['access'] as String);
    await storage.write(key: 'storyloom_refresh', value: result['refresh'] as String);
  }

  Future<void> logout() async {
    final refresh = await storage.read(key: 'storyloom_refresh');
    if (refresh != null) {
      try {
        await requestJson('POST', 'auth/token/blacklist/', body: {'refresh': refresh});
      } catch (_) {
        // Local credentials are still cleared if the server is unreachable.
      }
    }
    await storage.delete(key: 'storyloom_access');
    await storage.delete(key: 'storyloom_refresh');
  }

  Future<dynamic> requestJson(
    String method,
    String path, {
    Object? body,
    bool authenticated = true,
    bool retry = true,
  }) async {
    final response = await _send(
      method,
      path,
      body: body,
      authenticated: authenticated,
    );

    if (response.statusCode == 401 && authenticated && retry) {
      final refreshed = await _refreshSession();
      if (refreshed) {
        return requestJson(
          method,
          path,
          body: body,
          authenticated: authenticated,
          retry: false,
        );
      }
    }

    if (response.statusCode < 200 || response.statusCode >= 300) {
      throw ApiException(_errorMessage(response), response.statusCode);
    }
    if (response.bodyBytes.isEmpty) return null;
    return jsonDecode(utf8.decode(response.bodyBytes));
  }

  Future<http.Response> _send(
    String method,
    String path, {
    Object? body,
    required bool authenticated,
  }) async {
    final normalizedPath = path.replaceFirst(RegExp(r'^/+'), '');
    final uri = Uri.parse('$baseUrl/$normalizedPath');
    final headers = <String, String>{'Accept': 'application/json'};
    if (body != null) headers['Content-Type'] = 'application/json';
    if (authenticated) {
      final access = await storage.read(key: 'storyloom_access');
      if (access != null) headers['Authorization'] = 'Bearer $access';
    }
    final encoded = body == null ? null : jsonEncode(body);
    switch (method) {
      case 'GET':
        return _client.get(uri, headers: headers);
      case 'POST':
        return _client.post(uri, headers: headers, body: encoded);
      case 'PATCH':
        return _client.patch(uri, headers: headers, body: encoded);
      case 'DELETE':
        return _client.delete(uri, headers: headers);
      default:
        throw ArgumentError.value(method, 'method', 'Unsupported HTTP method');
    }
  }

  Future<bool> _refreshSession() async {
    final refresh = await storage.read(key: 'storyloom_refresh');
    if (refresh == null) return false;
    try {
      final response = await _send(
        'POST',
        'auth/token/refresh/',
        body: {'refresh': refresh},
        authenticated: false,
      );
      if (response.statusCode < 200 || response.statusCode >= 300) {
        await storage.delete(key: 'storyloom_access');
        await storage.delete(key: 'storyloom_refresh');
        return false;
      }
      final result = jsonDecode(response.body) as Map<String, dynamic>;
      await storage.write(key: 'storyloom_access', value: result['access'] as String);
      if (result['refresh'] is String) {
        await storage.write(key: 'storyloom_refresh', value: result['refresh'] as String);
      }
      return true;
    } catch (_) {
      return false;
    }
  }

  String _errorMessage(http.Response response) {
    try {
      final decoded = jsonDecode(utf8.decode(response.bodyBytes));
      if (decoded is Map<String, dynamic>) {
        final detail = decoded['detail'] ?? decoded['non_field_errors'];
        if (detail != null) return detail.toString();
      }
    } catch (_) {
      // Return the status if the server did not send JSON.
    }
    return 'Request failed (${response.statusCode}).';
  }
}
