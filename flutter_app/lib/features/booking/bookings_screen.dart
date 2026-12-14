import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/theme/volt_theme.dart';
import '../../shared/empty_error_view.dart';
import '../../shared/skeletons.dart';
import '../../shared/volt_widgets.dart';
import '../auth/auth_provider.dart';
import '../session/live_session_screen.dart';
import 'booking_model.dart';
import 'booking_provider.dart';
import 'rating_dialog.dart';

class BookingsScreen extends StatefulWidget {
  final VoidCallback onRequireSignIn;

  const BookingsScreen({super.key, required this.onRequireSignIn});

  @override
  State<BookingsScreen> createState() => _BookingsScreenState();
}

class _BookingsScreenState extends State<BookingsScreen> {
  Future<void> _payViaUpi(BookingModel b) async {
    final bp = context.read<BookingProvider>();
    final id = b.sessionId ?? b.bookingId;
    try {
      final info = await bp.getUpiPayInfo(id);
      final upiUrl = (info['upi_link'] ?? info['upi_url'] ?? '').toString();
      final amount = info['amount'] ?? b.amount ?? 0;
      final upiId = info['upi_id'] ?? info['host_upi_id'] ?? '';

      if (upiUrl.isNotEmpty) {
        final uri = Uri.parse(upiUrl);
        if (await canLaunchUrl(uri)) {
          await launchUrl(uri, mode: LaunchMode.externalApplication);
          return;
        }
      }

      if (!mounted) return;
      await showDialog<void>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Text('UPI Payment Details', style: VoltTheme.display(size: 18)),
          content: Text(
            'No UPI app responded automatically on this device.\n\n'
            'Payee UPI: $upiId\nAmount: ₹$amount\nNote: VoltRoute ($id)',
            style: VoltTheme.body(size: 13.5, color: VoltColors.inkSecondary, height: 1.5),
          ),
          actions: [
            FilledButton(onPressed: () => Navigator.pop(ctx), child: const Text('Done')),
          ],
        ),
      );
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.toString())));
    }
  }

  Future<void> _cancel(BookingModel b) async {
    final ok = await showConfirmDialog(
      context,
      title: 'Cancel Booking?',
      message: 'This cancels Bay #${b.slotNumber} at ${b.stationName} and releases the slot.',
      confirmLabel: 'Cancel Booking',
      destructive: true,
    );
    if (!ok || !mounted) return;
    try {
      await context.read<BookingProvider>().cancelBooking(b.bookingId);
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Booking cancelled and slot released.')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.toString())));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthProvider>();
    final bp = context.watch<BookingProvider>();

    if (!auth.isAuthenticated) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: EmptyErrorView(
            icon: Icons.receipt_long_outlined,
            title: 'Sign in to view your bookings',
            subtitle: 'Track live host requests, release bays, pay by UPI, and rate chargers.',
            actionLabel: 'Sign In',
            onAction: widget.onRequireSignIn,
          ),
        ),
      );
    }

    if (bp.loading && bp.bookings.isEmpty) {
      return ListView(
        padding: const EdgeInsets.all(16),
        children: const [StationCardSkeletonList(count: 3)],
      );
    }

    if (bp.error != null && bp.bookings.isEmpty) {
      return Center(
        child: Padding(
          padding: const EdgeInsets.all(20),
          child: EmptyErrorView(
            icon: Icons.error_outline_rounded,
            title: 'Unable to load bookings',
            subtitle: bp.error!,
            actionLabel: 'Retry',
            isError: true,
            onAction: bp.syncBookings,
          ),
        ),
      );
    }

    if (bp.bookings.isEmpty) {
      return RefreshIndicator(
        onRefresh: bp.syncBookings,
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: const [
            SizedBox(height: 60),
            EmptyErrorView(
              icon: Icons.ev_station_outlined,
              title: 'No bookings yet',
              subtitle: 'Pick any charger from Home or Map to book a public bay or request a host slot.',
            ),
          ],
        ),
      );
    }

    return RefreshIndicator(
      onRefresh: bp.syncBookings,
      child: ListView(
        padding: const EdgeInsets.fromLTRB(16, 12, 16, 90),
        children: [
          if (bp.activeBookings.isNotEmpty) ...[
            Row(
              children: [
                Text('Active (${bp.activeBookings.length})', style: VoltTheme.display(size: 16)),
                const Spacer(),
                Text('Auto-refreshing every 10s',
                    style: VoltTheme.body(size: 11.5, color: VoltColors.emeraldBright)),
              ],
            ),
            const SizedBox(height: 10),
            ...bp.activeBookings.map((b) => _BookingTile(
                  booking: b,
                  onCancel: () => _cancel(b),
                  onPayUpi: () => _payViaUpi(b),
                  onRate: () => showRatingDialog(
                    context,
                    stationId: b.stationId,
                    stationName: b.stationName,
                    bookingId: b.bookingId,
                  ),
                )),
            const SizedBox(height: 14),
          ],
          if (bp.pastBookings.isNotEmpty) ...[
            Text('History (${bp.pastBookings.length})', style: VoltTheme.display(size: 16)),
            const SizedBox(height: 10),
            ...bp.pastBookings.map((b) => _BookingTile(
                  booking: b,
                  onCancel: () => _cancel(b),
                  onPayUpi: () => _payViaUpi(b),
                  onRate: () => showRatingDialog(
                    context,
                    stationId: b.stationId,
                    stationName: b.stationName,
                    bookingId: b.bookingId,
                  ),
                )),
          ],
        ],
      ),
    );
  }
}

class _BookingTile extends StatelessWidget {
  final BookingModel booking;
  final VoidCallback onCancel;
  final VoidCallback onPayUpi;
  final VoidCallback onRate;

  const _BookingTile({
    required this.booking,
    required this.onCancel,
    required this.onPayUpi,
    required this.onRate,
  });

  (Color fg, Color bg) _statusStyle(String status) {
    switch (status) {
      case 'PENDING':
        return (VoltColors.amber, VoltColors.amberSoft);
      case 'ACCEPTED':
      case 'CONFIRMED':
      case 'CHARGING':
        return (VoltColors.emeraldBright, VoltColors.emeraldSoft);
      case 'COMPLETED':
        return (VoltColors.publicBlue, VoltColors.publicBlueSoft);
      default:
        return (VoltColors.emergencyRed, VoltColors.emergencySoft);
    }
  }

  @override
  Widget build(BuildContext context) {
    final badge = _statusStyle(booking.status);
    final showHostPhone = booking.hostPhone != null &&
        booking.hostPhone!.isNotEmpty &&
        const {'ACCEPTED', 'CHARGING', 'COMPLETED'}.contains(booking.status);

    return Container(
      margin: const EdgeInsets.only(bottom: 12),
      padding: const EdgeInsets.all(15),
      decoration: BoxDecoration(
        color: VoltColors.surface,
        borderRadius: BorderRadius.circular(18),
        border: Border.all(color: VoltColors.border),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              VoltBadge(label: booking.status, fg: badge.$1, bg: badge.$2),
              const SizedBox(width: 8),
              VoltBadge(
                label: booking.stationType == 'host' ? 'Host' : 'Public',
                fg: booking.stationType == 'host' ? VoltColors.hostOrange : VoltColors.publicBlue,
                bg: VoltColors.surfaceElevated,
              ),
              const Spacer(),
              Text(
                'Bay #${booking.slotNumber}',
                style: VoltTheme.body(size: 12.5, weight: FontWeight.w700, color: VoltColors.inkSecondary),
              ),
            ],
          ),
          const SizedBox(height: 10),
          Text(booking.stationName, style: VoltTheme.display(size: 17)),
          const SizedBox(height: 4),
          Text(
            'Arrival ${booking.expectedArrival} · Ref ${booking.bookingId}',
            style: VoltTheme.body(size: 12.5, color: VoltColors.inkMuted),
          ),
          if (booking.status == 'PENDING' && booking.secondsRemaining != null) ...[
            const SizedBox(height: 6),
            Text(
              'Host reply timeout: ${booking.secondsRemaining}s remaining',
              style: VoltTheme.body(size: 12, weight: FontWeight.w700, color: VoltColors.amber),
            ),
          ],
          if (const {'CONFIRMED', 'ACCEPTED'}.contains(booking.status) && booking.activationCode != null) ...[
            const SizedBox(height: 8),
            Container(
              padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
              decoration: BoxDecoration(
                color: VoltColors.emeraldSoft,
                borderRadius: BorderRadius.circular(10),
                border: Border.all(color: VoltColors.emeraldBorder),
              ),
              child: Text(
                'Activation Code: ${booking.activationCode}',
                style: VoltTheme.display(size: 14, color: VoltColors.emeraldDark),
              ),
            ),
          ],
          if (booking.kwhDelivered != null || booking.amount != null) ...[
            const SizedBox(height: 8),
            Text(
              'Delivered: ${(booking.kwhDelivered ?? 0).toStringAsFixed(1)} kWh · Total: ₹${(booking.amount ?? 0).toStringAsFixed(0)}',
              style: VoltTheme.body(size: 13, weight: FontWeight.w700, color: VoltColors.emeraldBright),
            ),
          ],
          if (showHostPhone) ...[
            const SizedBox(height: 10),
            OutlinedButton.icon(
              onPressed: () => launchUrl(Uri.parse('tel:${booking.hostPhone}')),
              icon: const Icon(Icons.phone_rounded, size: 17),
              label: Text('Call Host (${booking.hostPhone})'),
            ),
          ],
          const SizedBox(height: 10),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              if (const {'CONFIRMED', 'ACCEPTED'}.contains(booking.status) && booking.activationCode != null)
                FilledButton.icon(
                  onPressed: () => Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => LiveSessionScreen(
                        initialBookingId: booking.bookingId,
                        initialCode: booking.activationCode,
                      ),
                    ),
                  ),
                  icon: const Icon(Icons.bolt_rounded, size: 18),
                  label: const Text('Activate'),
                ),
              if (booking.status == 'CHARGING')
                FilledButton.icon(
                  onPressed: () => Navigator.push(
                    context,
                    MaterialPageRoute(
                      builder: (_) => LiveSessionScreen(sessionId: booking.sessionId ?? booking.bookingId),
                    ),
                  ),
                  icon: const Icon(Icons.electric_bolt_rounded, size: 18),
                  label: const Text('Live Session'),
                ),
              if (const {'PENDING', 'CONFIRMED', 'ACCEPTED'}.contains(booking.status))
                OutlinedButton(
                  onPressed: onCancel,
                  style: OutlinedButton.styleFrom(
                    foregroundColor: VoltColors.emergencyRed,
                    side: const BorderSide(color: VoltColors.emergencyBorder),
                  ),
                  child: const Text('Cancel'),
                ),
              if (booking.status == 'COMPLETED') ...[
                if (booking.paymentStatus == 'PAID_WALLET')
                  const VoltBadge(
                    label: 'Paid via Wallet',
                    fg: VoltColors.emeraldDark,
                    bg: VoltColors.emeraldSoft,
                  )
                else
                  FilledButton.icon(
                    onPressed: onPayUpi,
                    icon: const Icon(Icons.qr_code_2_rounded, size: 18),
                    label: const Text('Pay via UPI'),
                  ),
                OutlinedButton.icon(
                  onPressed: onRate,
                  icon: const Icon(Icons.star_outline_rounded, size: 18),
                  label: const Text('Rate'),
                ),
              ],
            ],
          ),
        ],
      ),
    );
  }
}
