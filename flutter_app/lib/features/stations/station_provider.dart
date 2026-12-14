import 'package:flutter/foundation.dart';
import 'package:geolocator/geolocator.dart';

import '../../core/api/local_cache.dart';
import '../../core/api/volt_api.dart';
import '../vehicle/vehicle_presets.dart';
import '../vehicle/vehicle_provider.dart';
import 'station_model.dart';

class StationProvider extends ChangeNotifier {
  final VoltApi api;
  final LocalCache cache;

  double _userLat = 28.6139;
  double _userLng = 77.2090;
  bool _hasLocation = false;
  bool _gpsAttempted = false;
  String _locationLabel = 'Detecting GPS location...';
  String? _locationPrompt;
  double _requiredKwh = 25.0;

  bool _fastOnly = false;
  bool _includeHost = true;
  bool _openNowOnly = false;
  bool _hideIncompatible = false;

  RecommendResult? _result;
  ExplainResult? _explanation;
  bool _loading = false;
  bool _loadingExplain = false;
  bool _locating = false;
  String? _error;
  bool _showingCachedOffline = false;
  DateTime? _cachedAt;

  StationProvider({required this.api, required this.cache});

  double get userLat => _userLat;
  double get userLng => _userLng;
  bool get hasLocation => _hasLocation;
  String get locationLabel => _locationLabel;
  String? get locationPrompt => _locationPrompt;
  double get requiredKwh => _requiredKwh;

  bool get fastOnly => _fastOnly;
  bool get includeHost => _includeHost;
  bool get openNowOnly => _openNowOnly;
  bool get hideIncompatible => _hideIncompatible;

  RecommendResult? get result => _result;
  ExplainResult? get explanation => _explanation;
  bool get loading => _loading;
  bool get loadingExplain => _loadingExplain;
  bool get locating => _locating;
  String? get error => _error;
  bool get showingCachedOffline => _showingCachedOffline;
  DateTime? get cachedAt => _cachedAt;

  List<StationModel> get filteredStations {
    final base = _result?.ranked ?? const <StationModel>[];
    return base.where((s) {
      if (_fastOnly && !s.isFastDc) return false;
      if (_openNowOnly && !s.isOpenNow) return false;
      if (_hideIncompatible && !s.compatible) return false;
      return true;
    }).toList();
  }

  StationModel? get topMatch {
    final list = filteredStations;
    if (list.isNotEmpty) return list.first;
    return null;
  }

  void setRequiredKwh(double kwh) {
    _requiredKwh = kwh.clamp(1.0, 100.0);
    notifyListeners();
  }

  void setManualLocation(PresetLocation loc) {
    _userLat = loc.lat;
    _userLng = loc.lng;
    _locationLabel = loc.label;
    _hasLocation = true;
    _locationPrompt = null;
    notifyListeners();
  }

  Future<void> selectCoordinates({
    required double lat,
    required double lng,
    required String label,
    required VehicleProvider vp,
  }) async {
    _userLat = lat;
    _userLng = lng;
    _locationLabel = label;
    _hasLocation = true;
    _locationPrompt = null;
    notifyListeners();
    await refresh(vp);
  }

  Future<List<Map<String, dynamic>>> searchLocation(String query) async {
    if (query.trim().length < 2) return const [];
    return api.geocode(query);
  }

  Future<void> ensureInitialLocationAndRefresh(VehicleProvider vp) async {
    if (_hasLocation) {
      await refresh(vp);
      return;
    }
    if (_gpsAttempted) return;
    _gpsAttempted = true;
    await useCurrentGps(vp);
  }

  void toggleFastOnly(bool v) {
    _fastOnly = v;
    notifyListeners();
  }

  void toggleIncludeHost(bool v, VehicleProvider vp) {
    _includeHost = v;
    notifyListeners();
    refresh(vp);
  }

  void toggleOpenNowOnly(bool v) {
    _openNowOnly = v;
    notifyListeners();
  }

  void toggleHideIncompatible(bool v) {
    _hideIncompatible = v;
    notifyListeners();
  }

  Future<String?> useCurrentGps(VehicleProvider vp) async {
    _locating = true;
    notifyListeners();
    try {
      final enabled = await Geolocator.isLocationServiceEnabled();
      if (!enabled) {
        _locationPrompt = 'GPS is off. Search your city below or enable GPS to fetch real stations.';
        if (!_hasLocation) _locationLabel = 'Select Location';
        return _locationPrompt;
      }
      var perm = await Geolocator.checkPermission();
      if (perm == LocationPermission.denied) {
        perm = await Geolocator.requestPermission();
      }
      if (perm == LocationPermission.denied || perm == LocationPermission.deniedForever) {
        _locationPrompt = 'Location permission denied. Search your city or area below.';
        if (!_hasLocation) _locationLabel = 'Select Location';
        return _locationPrompt;
      }
      final pos = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.medium,
          timeLimit: Duration(seconds: 10),
        ),
      );
      _userLat = pos.latitude;
      _userLng = pos.longitude;
      _hasLocation = true;
      _locationPrompt = null;
      _locationLabel = 'Live GPS (${pos.latitude.toStringAsFixed(3)}, ${pos.longitude.toStringAsFixed(3)})';
      await refresh(vp);
      return null;
    } catch (e) {
      _locationPrompt = 'Could not get GPS fix. Search your city or area to load real chargers.';
      if (!_hasLocation) _locationLabel = 'Select Location';
      return _locationPrompt;
    } finally {
      _locating = false;
      notifyListeners();
    }
  }

  Future<void> refresh(VehicleProvider vp) async {
    _loading = true;
    _error = null;
    notifyListeners();

    try {
      final raw = await api.recommendRaw(
        batteryLevel: vp.batterySoc,
        requiredCharge: _requiredKwh,
        userLat: _userLat,
        userLng: _userLng,
        vehicleRangeKm: vp.activeVehicle.rangeKm,
        vehicleConnectorType: vp.activeVehicle.connectorType,
        includeHost: _includeHost,
      );
      await cache.saveRecommendRaw(raw);
      _result = RecommendResult.fromJson(raw);
      _showingCachedOffline = false;
      _cachedAt = DateTime.now();
      _loading = false;
      notifyListeners();

      final best = topMatch ?? _result?.best;
      if (best != null) {
        _loadExplanation(best, vp);
      } else {
        _explanation = null;
        notifyListeners();
      }
    } catch (e) {
      final cached = await cache.loadRecommendRaw();
      if (cached != null) {
        _result = RecommendResult.fromJson(cached.payload);
        _showingCachedOffline = true;
        _cachedAt = cached.cachedAt;
        _error = null;
      } else {
        _error = e.toString();
      }
      _loading = false;
      notifyListeners();
    }
  }

  Future<void> _loadExplanation(StationModel best, VehicleProvider vp) async {
    _loadingExplain = true;
    notifyListeners();
    try {
      _explanation = await api.explain(
        station: best,
        batteryLevel: vp.batterySoc,
        requiredCharge: _requiredKwh,
        emergencyMode: _result?.emergencyMode ?? false,
      );
    } catch (_) {
      _explanation = null;
    } finally {
      _loadingExplain = false;
      notifyListeners();
    }
  }
}
