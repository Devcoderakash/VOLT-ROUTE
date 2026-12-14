import 'dart:async';

import 'package:flutter/foundation.dart';

import '../../core/api/volt_api.dart';
import 'booking_model.dart';

class BookingProvider extends ChangeNotifier {
  final VoltApi api;

  List<BookingModel> _bookings = [];
  bool _loading = false;
  String? _error;
  Timer? _pollTimer;

  BookingProvider({required this.api});

  List<BookingModel> get bookings => _bookings;
  List<BookingModel> get activeBookings => _bookings.where((b) => b.isActive).toList();
  List<BookingModel> get pastBookings => _bookings.where((b) => !b.isActive).toList();
  bool get loading => _loading;
  String? get error => _error;

  void _syncPollingSchedule() {
    if (activeBookings.isEmpty) {
      _pollTimer?.cancel();
      _pollTimer = null;
      return;
    }
    _pollTimer ??= Timer.periodic(const Duration(seconds: 10), (_) {
      syncBookings(silent: true);
    });
  }

  void clearSession() {
    _pollTimer?.cancel();
    _pollTimer = null;
    _bookings = [];
    _error = null;
    notifyListeners();
  }

  Future<void> syncBookings({bool silent = false}) async {
    if (!silent) {
      _loading = true;
      _error = null;
      notifyListeners();
    }
    try {
      _bookings = await api.fetchBookings();
      _error = null;
      _syncPollingSchedule();
    } catch (e) {
      if (!silent) _error = e.toString();
    } finally {
      _loading = false;
      notifyListeners();
    }
  }

  Future<BookingModel> createBooking({
    required String stationId,
    required String name,
    required String phone,
    required String expectedArrival,
    required double requiredCharge,
    required double batteryLevel,
    bool isRescue = false,
  }) async {
    final created = await api.bookSlot(
      stationId: stationId,
      name: name,
      phone: phone,
      expectedArrival: expectedArrival,
      requiredCharge: requiredCharge,
      batteryLevel: batteryLevel,
      isRescue: isRescue,
    );
    await syncBookings(silent: true);
    return created;
  }

  Future<BookingModel> refreshSingle(String bookingId) async {
    final fresh = await api.fetchBookingById(bookingId);
    final idx = _bookings.indexWhere((b) => b.bookingId == bookingId);
    if (idx >= 0) {
      _bookings[idx] = fresh;
    } else {
      _bookings.insert(0, fresh);
    }
    _syncPollingSchedule();
    notifyListeners();
    return fresh;
  }

  Future<void> cancelBooking(String bookingId) async {
    await api.cancelBooking(bookingId);
    await syncBookings(silent: true);
  }

  Future<Map<String, dynamic>> getUpiPayInfo(String sessionOrBookingId) async {
    return api.getSessionPayLink(sessionOrBookingId);
  }

  Future<void> rateStation({
    required String stationId,
    required int rating,
    String? comment,
    String? bookingId,
  }) async {
    await api.rateStation(
      stationId: stationId,
      rating: rating,
      comment: comment,
      bookingId: bookingId,
    );
  }

  @override
  void dispose() {
    _pollTimer?.cancel();
    super.dispose();
  }
}
