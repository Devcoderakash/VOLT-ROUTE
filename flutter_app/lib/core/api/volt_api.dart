import 'package:dio/dio.dart';

import '../../features/auth/auth_models.dart';
import '../../features/booking/booking_model.dart';
import '../../features/stations/station_model.dart';
import '../../features/vehicle/vehicle_model.dart';
import 'dio_client.dart';

class VoltApi {
  final DioClient client;

  VoltApi(this.client);

  Dio get _dio => client.dio;

  // ---------------------------------------------------------------------------
  // Auth
  // ---------------------------------------------------------------------------

  Future<Map<String, dynamic>> signInWithGoogle(
    String idToken, {
    bool? ageConfirmed18Plus,
    bool? consentAccepted,
  }) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/auth/google',
        data: {
          'id_token': idToken,
          'age_confirmed_18_plus': ?ageConfirmed18Plus,
          'consent_accepted': ?consentAccepted,
        },
        options: Options(extra: const {'skipAuth': true}),
      );
      final data = res.data ?? {};
      final token = data['access_token'] as String?;
      if (token != null && token.isNotEmpty) {
        await client.saveJwt(token);
      }
      return data;
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> registerWithEmail({
    required String name,
    required String email,
    required String password,
    String? phone,
    bool ageConfirmed18Plus = true,
    bool consentAccepted = true,
  }) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/auth/register',
        data: {
          'name': name,
          'email': email,
          'password': password,
          'age_confirmed_18_plus': ageConfirmed18Plus,
          'consent_accepted': consentAccepted,
          if (phone != null && phone.trim().isNotEmpty) 'phone': phone.trim(),
        },
        options: Options(extra: const {'skipAuth': true}),
      );
      final data = res.data ?? {};
      final token = data['access_token'] as String?;
      if (token != null && token.isNotEmpty) {
        await client.saveJwt(token);
      }
      return data;
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> loginWithEmail({
    required String email,
    required String password,
  }) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/auth/login',
        data: {'email': email, 'password': password},
        options: Options(extra: const {'skipAuth': true}),
      );
      final data = res.data ?? {};
      final token = data['access_token'] as String?;
      if (token != null && token.isNotEmpty) {
        await client.saveJwt(token);
      }
      return data;
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<String> forgotPassword(String email) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/auth/forgot-password',
        data: {'email': email},
        options: Options(extra: const {'skipAuth': true}),
      );
      return (res.data?['message'] as String?) ??
          'Password reset email is not configured yet (TODO).';
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<UserProfile> fetchAuthMe({Duration? timeout}) async {
    try {
      final call = _dio.get<Map<String, dynamic>>(
        '/auth/me',
        options: timeout != null ? Options(receiveTimeout: timeout, sendTimeout: timeout) : null,
      );
      final res = timeout != null ? await call.timeout(timeout) : await call;
      return UserProfile.fromJson(res.data ?? {});
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<void> logout() async {
    try {
      await _dio.post('/auth/logout', options: Options(extra: const {'skipAutoLogout': true}));
    } catch (_) {
    } finally {
      await client.clearJwt();
    }
  }

  // ---------------------------------------------------------------------------
  // Profile & Vehicles
  // ---------------------------------------------------------------------------

  Future<UserProfile> fetchProfile() async {
    try {
      final res = await _dio.get<Map<String, dynamic>>('/profile');
      return UserProfile.fromJson(res.data ?? {});
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<UserProfile> updateProfile(Map<String, dynamic> patch) async {
    try {
      final res = await _dio.patch<Map<String, dynamic>>('/profile', data: patch);
      return UserProfile.fromJson(res.data ?? {});
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<void> deleteProfileAccount() async {
    try {
      await _dio.delete(
        '/profile',
        options: Options(extra: const {'skipAutoLogout': true}),
      );
      await client.clearJwt();
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> exportProfileData() async {
    try {
      final res = await _dio.get<Map<String, dynamic>>('/profile/export');
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> fetchConsents() async {
    try {
      final res = await _dio.get<Map<String, dynamic>>('/profile/consents');
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<void> updateConsent({required String purpose, required bool granted}) async {
    try {
      await _dio.post(
        '/profile/consents',
        data: {'purpose': purpose, 'granted': granted},
      );
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> fetchGrievanceInfo() async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/privacy/grievance-info',
        options: Options(extra: const {'skipAuth': true}),
      );
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> submitGrievance({
    required String name,
    required String email,
    required String category,
    required String subject,
    required String message,
  }) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/privacy/grievance',
        data: {
          'name': name,
          'email': email,
          'category': category,
          'subject': subject,
          'message': message,
        },
      );
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<List<UserVehicle>> fetchVehicles() async {
    try {
      final res = await _dio.get<List<dynamic>>('/profile/vehicles');
      final list = res.data ?? const [];
      return list.map((e) => UserVehicle.fromJson(e as Map<String, dynamic>)).toList();
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<UserVehicle> createVehicle(Map<String, dynamic> payload) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>('/profile/vehicles', data: payload);
      return UserVehicle.fromJson(res.data ?? {});
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<UserVehicle> updateVehicle(String id, Map<String, dynamic> patch) async {
    try {
      final res = await _dio.patch<Map<String, dynamic>>('/profile/vehicles/$id', data: patch);
      return UserVehicle.fromJson(res.data ?? {});
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<void> deleteVehicle(String id) async {
    try {
      await _dio.delete('/profile/vehicles/$id');
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<ProfileStats> fetchProfileStats() async {
    try {
      final res = await _dio.get<Map<String, dynamic>>('/profile/stats');
      return ProfileStats.fromJson(res.data ?? {});
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<List<Map<String, dynamic>>> fetchProfileSessions() async {
    try {
      final res = await _dio.get<List<dynamic>>('/profile/sessions');
      return (res.data ?? const []).cast<Map<String, dynamic>>();
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  // ---------------------------------------------------------------------------
  // Station Discovery & Geocoding (Guest + Signed-in)
  // ---------------------------------------------------------------------------

  Future<List<Map<String, dynamic>>> geocode(String query) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/geocode',
        queryParameters: {'q': query.trim(), 'limit': 6},
        options: Options(extra: const {'skipAuth': true}),
      );
      final list = res.data?['results'] as List<dynamic>? ?? const [];
      return list.whereType<Map<String, dynamic>>().toList();
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> recommendRaw({
    required double batteryLevel,
    required double requiredCharge,
    required double userLat,
    required double userLng,
    required double vehicleRangeKm,
    String? vehicleConnectorType,
    bool includeHost = true,
  }) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/recommend',
        data: {
          'battery_level': batteryLevel,
          'required_charge': requiredCharge,
          'user_lat': userLat,
          'user_lng': userLng,
          'vehicle_range_km': vehicleRangeKm,
          if (vehicleConnectorType != null && vehicleConnectorType.isNotEmpty)
            'vehicle_connector_type': vehicleConnectorType,
          'include_host': includeHost,
        },
        options: Options(extra: const {'skipAuth': true}),
      );
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<ExplainResult> explain({
    required StationModel station,
    required double batteryLevel,
    required double requiredCharge,
    required bool emergencyMode,
  }) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/explain',
        data: {
          'station': station.toJson(),
          'battery_level': batteryLevel,
          'required_charge': requiredCharge,
          'emergency_mode': emergencyMode,
        },
        options: Options(extra: const {'skipAuth': true}),
      );
      return ExplainResult.fromJson(res.data ?? {});
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  // ---------------------------------------------------------------------------
  // Driver Bookings, Sessions, UPI & Ratings
  // ---------------------------------------------------------------------------

  Future<BookingModel> bookSlot({
    required String stationId,
    required String name,
    required String phone,
    required String expectedArrival,
    required double requiredCharge,
    required double batteryLevel,
    bool isRescue = false,
  }) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/book-slot',
        data: {
          'station_id': stationId,
          'name': name,
          'phone': phone,
          'expected_arrival': expectedArrival,
          'required_charge': requiredCharge,
          'battery_level': batteryLevel,
          'is_rescue': isRescue,
        },
      );
      return BookingModel.fromJson(res.data ?? {});
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<List<BookingModel>> fetchBookings() async {
    try {
      final res = await _dio.get<List<dynamic>>('/bookings');
      final list = res.data ?? const [];
      return list.map((e) => BookingModel.fromJson(e as Map<String, dynamic>)).toList();
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<BookingModel> fetchBookingById(String bookingId) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>('/bookings/$bookingId');
      return BookingModel.fromJson(res.data ?? {});
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<void> cancelBooking(String bookingId) async {
    try {
      await _dio.delete('/bookings/$bookingId');
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> getSessionPayLink(String sessionOrBookingId) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>('/sessions/$sessionOrBookingId/pay');
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> rateStation({
    required String stationId,
    required int rating,
    String? comment,
    String? bookingId,
  }) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/stations/$stationId/rate',
        data: {
          'rating': rating,
          if (comment != null && comment.trim().isNotEmpty) 'comment': comment.trim(),
          if (bookingId != null && bookingId.isNotEmpty) 'booking_id': bookingId,
        },
      );
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  // ---------------------------------------------------------------------------
  // Wallet, Activation & Live Charging Billing
  // ---------------------------------------------------------------------------

  Future<Map<String, dynamic>> fetchWallet() async {
    try {
      final res = await _dio.get<Map<String, dynamic>>('/wallet');
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> topupWallet(int amountPaise, {String? note}) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/wallet/topup',
        data: {
          'amount_paise': amountPaise,
          if (note != null && note.isNotEmpty) 'note': note,
        },
      );
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> fetchWalletTransactions({int limit = 50}) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>(
        '/wallet/transactions',
        queryParameters: {'limit': limit},
      );
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> activateSession({
    required String bookingId,
    required String activationCode,
  }) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>(
        '/sessions/activate',
        data: {
          'booking_id': bookingId.trim(),
          'activation_code': activationCode.trim(),
        },
      );
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> fetchActiveSession() async {
    try {
      final res = await _dio.get<Map<String, dynamic>>('/sessions/active');
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> fetchLiveSession(String sessionOrBookingId) async {
    try {
      final res = await _dio.get<Map<String, dynamic>>('/sessions/$sessionOrBookingId/live');
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }

  Future<Map<String, dynamic>> stopSession(String sessionOrBookingId) async {
    try {
      final res = await _dio.post<Map<String, dynamic>>('/sessions/$sessionOrBookingId/stop');
      return res.data ?? {};
    } catch (e) {
      throw DioClient.mapDioError(e);
    }
  }
}
