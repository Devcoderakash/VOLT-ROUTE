import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import '../config/app_config.dart';

class ApiException implements Exception {
  final int statusCode;
  final String message;

  const ApiException(this.statusCode, this.message);

  @override
  String toString() => message;
}

class DioClient {
  static const _jwtKey = 'voltroute_user_jwt';

  final Dio dio;
  final FlutterSecureStorage _storage;
  VoidCallback? onUnauthorized;
  String? _cachedJwt;

  DioClient({
    Dio? customDio,
    FlutterSecureStorage? storage,
    this.onUnauthorized,
  })  : _storage = storage ?? const FlutterSecureStorage(),
        dio = customDio ??
            Dio(
              BaseOptions(
                baseUrl: AppConfig.apiBaseUrl,
                connectTimeout: const Duration(seconds: 45),
                receiveTimeout: const Duration(seconds: 45),
                sendTimeout: const Duration(seconds: 25),
                headers: const {'Accept': 'application/json'},
              ),
            ) {
    dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) async {
          final skipAuth = options.extra['skipAuth'] == true;
          if (!skipAuth) {
            final jwt = await readJwt();
            if (jwt != null && jwt.isNotEmpty) {
              options.headers['Authorization'] = 'Bearer $jwt';
            }
          }
          handler.next(options);
        },
        onError: (err, handler) async {
          final skipLogout = err.requestOptions.extra['skipAuth'] == true ||
              err.requestOptions.extra['skipAutoLogout'] == true;
          if (err.response?.statusCode == 401 && !skipLogout) {
            await clearJwt();
            onUnauthorized?.call();
          }
          handler.next(err);
        },
      ),
    );
  }

  Future<String?> readJwt() async {
    if (_cachedJwt != null && _cachedJwt!.isNotEmpty) return _cachedJwt;
    try {
      _cachedJwt = await _storage.read(key: _jwtKey);
    } catch (_) {
      _cachedJwt = null;
    }
    return _cachedJwt;
  }

  Future<void> saveJwt(String token) async {
    _cachedJwt = token;
    try {
      await _storage.write(key: _jwtKey, value: token);
    } catch (_) {}
  }

  Future<void> clearJwt() async {
    _cachedJwt = null;
    try {
      await _storage.delete(key: _jwtKey);
    } catch (_) {}
  }

  static ApiException mapDioError(Object err) {
    if (err is ApiException) return err;
    if (err is DioException) {
      final status = err.response?.statusCode ?? 0;
      final data = err.response?.data;
      if (data is Map && data['detail'] != null) {
        return ApiException(status, data['detail'].toString());
      }
      switch (err.type) {
        case DioExceptionType.connectionTimeout:
        case DioExceptionType.sendTimeout:
        case DioExceptionType.receiveTimeout:
          return const ApiException(0, 'Connection timed out. Check your mobile data or Wi-Fi.');
        case DioExceptionType.connectionError:
          return const ApiException(0, 'No internet connection. Showing offline data if available.');
        default:
          return ApiException(status, err.message ?? 'Network request failed.');
      }
    }
    return ApiException(0, err.toString());
  }
}
