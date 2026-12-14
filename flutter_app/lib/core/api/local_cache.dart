import 'dart:convert';

import 'package:shared_preferences/shared_preferences.dart';

class CachedRecommendSnapshot {
  final Map<String, dynamic> payload;
  final DateTime cachedAt;

  const CachedRecommendSnapshot({required this.payload, required this.cachedAt});
}

class CachedObdReading {
  final double socPercent;
  final DateTime recordedAt;

  const CachedObdReading({required this.socPercent, required this.recordedAt});
}

class LocalCache {
  static const _kOnboardingSeen = 'volt_onboarding_seen_v2';
  static const _kUserJson = 'volt_cached_user_json';
  static const _kRecommendJson = 'volt_cached_recommend_json';
  static const _kRecommendAt = 'volt_cached_recommend_at';
  static const _kDefaultVehicle = 'volt_cached_vehicle_json';
  static const _kBatterySoc = 'volt_cached_battery_soc';
  static const _kObdDemoMode = 'volt_obd_demo_mode';
  static const _kObdLastSoc = 'volt_obd_last_soc';
  static const _kObdLastAt = 'volt_obd_last_at';

  Future<bool> isOnboardingSeen() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getBool(_kOnboardingSeen) ?? false;
  }

  Future<void> setOnboardingSeen([bool seen = true]) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_kOnboardingSeen, seen);
  }

  Future<void> saveRecommendRaw(Map<String, dynamic> rawJson) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_kRecommendJson, jsonEncode(rawJson));
    await prefs.setString(_kRecommendAt, DateTime.now().toIso8601String());
  }

  Future<CachedRecommendSnapshot?> loadRecommendRaw() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_kRecommendJson);
    final atRaw = prefs.getString(_kRecommendAt);
    if (raw == null || raw.isEmpty) return null;
    try {
      final decoded = jsonDecode(raw) as Map<String, dynamic>;
      final dt = atRaw != null ? DateTime.tryParse(atRaw) ?? DateTime.now() : DateTime.now();
      return CachedRecommendSnapshot(payload: decoded, cachedAt: dt);
    } catch (_) {
      return null;
    }
  }

  Future<void> saveVehicleJson(Map<String, dynamic>? vehicle) async {
    final prefs = await SharedPreferences.getInstance();
    if (vehicle == null) {
      await prefs.remove(_kDefaultVehicle);
    } else {
      await prefs.setString(_kDefaultVehicle, jsonEncode(vehicle));
    }
  }

  Future<Map<String, dynamic>?> loadVehicleJson() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_kDefaultVehicle);
    if (raw == null || raw.isEmpty) return null;
    try {
      return jsonDecode(raw) as Map<String, dynamic>;
    } catch (_) {
      return null;
    }
  }

  Future<void> saveBatterySoc(double soc) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setDouble(_kBatterySoc, soc.clamp(1.0, 100.0));
  }

  Future<double?> loadBatterySoc() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getDouble(_kBatterySoc);
  }

  Future<bool> loadObdDemoMode() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getBool(_kObdDemoMode) ?? false;
  }

  Future<void> saveObdDemoMode(bool enabled) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_kObdDemoMode, enabled);
  }

  Future<void> saveObdReading(double soc) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setDouble(_kObdLastSoc, soc.clamp(0.0, 100.0));
    await prefs.setString(_kObdLastAt, DateTime.now().toIso8601String());
  }

  Future<CachedObdReading?> loadObdReading() async {
    final prefs = await SharedPreferences.getInstance();
    final val = prefs.getDouble(_kObdLastSoc);
    final atRaw = prefs.getString(_kObdLastAt);
    if (val == null || atRaw == null) return null;
    final dt = DateTime.tryParse(atRaw);
    if (dt == null) return null;
    return CachedObdReading(socPercent: val, recordedAt: dt);
  }

  Future<void> saveUserJson(Map<String, dynamic>? user) async {
    final prefs = await SharedPreferences.getInstance();
    if (user == null) {
      await prefs.remove(_kUserJson);
    } else {
      await prefs.setString(_kUserJson, jsonEncode(user));
    }
  }

  Future<Map<String, dynamic>?> loadUserJson() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_kUserJson);
    if (raw == null || raw.isEmpty) return null;
    try {
      return jsonDecode(raw) as Map<String, dynamic>;
    } catch (_) {
      return null;
    }
  }

  Future<void> clearAuthScoped() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove(_kDefaultVehicle);
    await prefs.remove(_kUserJson);
  }
}
