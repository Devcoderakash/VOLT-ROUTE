import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/volt_widgets.dart';
import '../auth/auth_provider.dart';
import '../stations/station_model.dart';
import '../stations/station_provider.dart';
import '../vehicle/vehicle_provider.dart';
import 'booking_model.dart';
import 'booking_provider.dart';

class BookingSheet extends StatefulWidget {
  final StationModel station;
  final VoidCallback onBookedNavigate;

  const BookingSheet({
    super.key,
    required this.station,
    required this.onBookedNavigate,
  });

  @override
  State<BookingSheet> createState() => _BookingSheetState();
}

class _BookingSheetState extends State<BookingSheet> {
  final _formKey = GlobalKey<FormState>();
  late TextEditingController _nameCtrl;
  late TextEditingController _phoneCtrl;

  String _arrivalHhmm = '';
  bool _submitting = false;
  String? _error;

  BookingModel? _pendingHostBooking;
  int _countdownSec = 120;
  Timer? _tickTimer;
  Timer? _pollTimer;

  @override
  void initState() {
    super.initState();
    final user = context.read<AuthProvider>().user;
    _nameCtrl = TextEditingController(text: user?.name ?? '');
    _phoneCtrl = TextEditingController(text: user?.phone ?? '');
    _arrivalHhmm = _offsetHhmm(15);
  }

  @override
  void dispose() {
    _tickTimer?.cancel();
    _pollTimer?.cancel();
    _nameCtrl.dispose();
    _phoneCtrl.dispose();
    super.dispose();
  }

  String _offsetHhmm(int addMinutes) {
    final dt = DateTime.now().add(Duration(minutes: addMinutes));
    return '${dt.hour.toString().padLeft(2, '0')}:${dt.minute.toString().padLeft(2, '0')}';
  }

  Future<void> _submit() async {
    if (!(_formKey.currentState?.validate() ?? false)) return;
    final bp = context.read<BookingProvider>();
    final sp = context.read<StationProvider>();
    final vp = context.read<VehicleProvider>();

    setState(() {
      _submitting = true;
      _error = null;
    });

    try {
      final created = await bp.createBooking(
        stationId: widget.station.stationId,
        name: _nameCtrl.text.trim(),
        phone: _phoneCtrl.text.trim(),
        expectedArrival: _arrivalHhmm,
        requiredCharge: sp.requiredKwh,
        batteryLevel: vp.batterySoc,
        isRescue: widget.station.lastResortRescue,
      );

      if (!mounted) return;
      if (widget.station.isHost && created.status == 'PENDING') {
        setState(() {
          _submitting = false;
          _pendingHostBooking = created;
          _countdownSec = created.secondsRemaining ?? 120;
        });
        _startHostRequestWaitLoop(created.bookingId);
      } else {
        Navigator.pop(context);
        widget.onBookedNavigate();
      }
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _submitting = false;
        _error = e.toString();
      });
    }
  }

  void _startHostRequestWaitLoop(String bookingId) {
    _tickTimer?.cancel();
    _pollTimer?.cancel();

    _tickTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (!mounted) return;
      setState(() {
        if (_countdownSec > 0) _countdownSec--;
      });
    });

    // Poll backend every 10s (Firebase push is not configured)
    _pollTimer = Timer.periodic(const Duration(seconds: 10), (_) async {
      try {
        final fresh = await context.read<BookingProvider>().refreshSingle(bookingId);
        if (!mounted) return;
        setState(() {
          _pendingHostBooking = fresh;
          if (fresh.secondsRemaining != null) {
            _countdownSec = fresh.secondsRemaining!;
          }
        });
        if (fresh.status != 'PENDING') {
          _tickTimer?.cancel();
          _pollTimer?.cancel();
        }
      } catch (_) {}
    });
  }

  @override
  Widget build(BuildContext context) {
    if (_pendingHostBooking != null) {
      final b = _pendingHostBooking!;
      final mins = (_countdownSec ~/ 60).toString().padLeft(2, '0');
      final secs = (_countdownSec % 60).toString().padLeft(2, '0');
      final accepted = b.status == 'ACCEPTED' || b.status == 'CHARGING';
      final rejected = b.status == 'DECLINED' || b.status == 'EXPIRED';

      return Padding(
        padding: const EdgeInsets.fromLTRB(20, 16, 20, 28),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Row(
              children: [
                Icon(
                  accepted
                      ? Icons.check_circle_rounded
                      : (rejected ? Icons.cancel_rounded : Icons.hourglass_top_rounded),
                  color: accepted
                      ? VoltColors.emeraldBright
                      : (rejected ? VoltColors.emergencyRed : VoltColors.hostOrange),
                  size: 28,
                ),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(
                    accepted
                        ? 'Host Accepted!'
                        : (rejected ? 'Request ${b.status}' : 'Waiting for Host Reply'),
                    style: VoltTheme.display(size: 20),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 12),
            Text(
              accepted
                  ? '${b.stationName} confirmed Bay #${b.slotNumber}. Host phone unlocked below.'
                  : (rejected
                      ? 'The host did not confirm in time. Pick another nearby station.'
                      : 'Polling every 10 seconds · Auto-expires in $mins:$secs if unanswered.'),
              style: VoltTheme.body(size: 13.5, color: VoltColors.inkSecondary, height: 1.45),
            ),
            if (accepted && b.activationCode != null) ...[
              const SizedBox(height: 12),
              Container(
                padding: const EdgeInsets.all(10),
                decoration: BoxDecoration(
                  color: VoltColors.emeraldSoft,
                  borderRadius: BorderRadius.circular(12),
                  border: Border.all(color: VoltColors.emeraldBorder),
                ),
                child: Text(
                  '6-Digit Activation Code: ${b.activationCode}',
                  style: VoltTheme.display(size: 15, color: VoltColors.emeraldDark),
                ),
              ),
            ],
            if (accepted && b.hostPhone != null) ...[
              const SizedBox(height: 14),
              OutlinedButton.icon(
                onPressed: () => launchUrl(Uri.parse('tel:${b.hostPhone}')),
                icon: const Icon(Icons.phone_rounded),
                label: Text('Call Host (${b.hostPhone})'),
              ),
            ],
            const SizedBox(height: 18),
            FilledButton(
              onPressed: () {
                Navigator.pop(context);
                widget.onBookedNavigate();
              },
              child: const Text('Go to My Bookings'),
            ),
          ],
        ),
      );
    }

    return Padding(
      padding: EdgeInsets.fromLTRB(
        20,
        16,
        20,
        MediaQuery.viewInsetsOf(context).bottom + 24,
      ),
      child: SingleChildScrollView(
        child: Form(
          key: _formKey,
          child: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text(
                widget.station.isHost ? 'Request Host Slot' : 'Book Charging Bay',
                style: VoltTheme.display(size: 21),
              ),
              const SizedBox(height: 4),
              Text(
                widget.station.name,
                style: VoltTheme.body(size: 13.5, color: VoltColors.inkSecondary),
              ),
              const SizedBox(height: 10),
              if (widget.station.availableSlots > 0)
                VoltBadge(
                  label:
                      'Walk-in ready: ${widget.station.availableSlots}/${widget.station.totalSlots} bay(s) free right now',
                  fg: VoltColors.publicBlue,
                  bg: VoltColors.publicBlueSoft,
                ),
              const SizedBox(height: 14),

              if (_error != null) ...[
                Container(
                  padding: const EdgeInsets.all(10),
                  margin: const EdgeInsets.only(bottom: 12),
                  decoration: BoxDecoration(
                    color: VoltColors.emergencySoft,
                    borderRadius: BorderRadius.circular(12),
                    border: Border.all(color: VoltColors.emergencyBorder),
                  ),
                  child: Text(_error!, style: VoltTheme.body(size: 12.5, color: VoltColors.ink)),
                ),
              ],

              TextFormField(
                controller: _nameCtrl,
                decoration: const InputDecoration(labelText: 'Driver Name'),
                validator: (v) =>
                    (v == null || v.trim().length < 2) ? 'Enter driver name' : null,
              ),
              const SizedBox(height: 12),
              TextFormField(
                controller: _phoneCtrl,
                keyboardType: TextInputType.phone,
                decoration: const InputDecoration(labelText: 'Phone Number (for bay/host updates)'),
                validator: (v) {
                  final digits = (v ?? '').replaceAll(RegExp(r'\D'), '');
                  if (digits.length < 10) return 'Enter 10-digit phone number';
                  return null;
                },
              ),
              const SizedBox(height: 14),
              Text(
                'Expected Arrival (IST)',
                style: VoltTheme.body(size: 12.5, weight: FontWeight.w700, color: VoltColors.inkSecondary),
              ),
              const SizedBox(height: 8),
              Wrap(
                spacing: 8,
                children: [
                  ('Now', 2),
                  ('+15m', 15),
                  ('+30m', 30),
                  ('+60m', 60),
                ].map((opt) {
                  final hhmm = _offsetHhmm(opt.$2);
                  final selected = _arrivalHhmm == hhmm;
                  return ChoiceChip(
                    selected: selected,
                    onSelected: (_) => setState(() => _arrivalHhmm = hhmm),
                    label: Text('${opt.$1} ($hhmm)'),
                  );
                }).toList(),
              ),
              const SizedBox(height: 18),
              FilledButton.icon(
                onPressed: _submitting ? null : _submit,
                icon: _submitting
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : Icon(widget.station.isHost ? Icons.send_rounded : Icons.bolt_rounded),
                label: Text(
                  _submitting
                      ? 'Submitting...'
                      : (widget.station.isHost
                          ? 'Send Request (2-min reply)'
                          : 'Confirm Instant Booking'),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
